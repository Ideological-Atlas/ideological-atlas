import { readFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { performance } from 'node:perf_hooks';

const base = process.env.E2E_API_BASE_URL ?? 'http://localhost:3141';
if (!['localhost', '127.0.0.1'].includes(new URL(base).hostname)) {
  throw new Error('This benchmark creates one local answer snapshot. Use a local API.');
}
const legacyBase = process.env.BENCHMARK_LEGACY_API_BASE_URL ?? base;
if (!['localhost', '127.0.0.1'].includes(new URL(legacyBase).hostname)) throw new Error('Use a local baseline API.');
const delayMs = Number(process.env.BENCHMARK_LATENCY_MS ?? 150);
const runs = Number(process.env.BENCHMARK_RUNS ?? 5);
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
const ticksPerSecond = Number(execFileSync('getconf', ['CLK_TCK'], { encoding: 'utf8' }));
function serverCpu(pid) {
  if (!pid) return undefined;
  const stat = readFileSync(`/proc/${pid}/stat`, 'utf8');
  const fields = stat.slice(stat.lastIndexOf(')') + 2).trim().split(/\s+/);
  return (Number(fields[11]) + Number(fields[12])) * 1000 / ticksPerSecond;
}
let counts;
async function request(path, body, legacy = false) {
  await pause(delayMs);
  const response = await fetch(`${legacy ? legacyBase : base}${path}`, {
    method: body ? 'POST' : 'GET',
    headers: { 'Accept-Language': 'es', 'Accept-Encoding': 'gzip', ...(body ? { 'Content-Type': 'application/json' } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  const data = await response.json();
  if (counts) { counts.requests++; counts.bytes += Number(response.headers.get('content-length') ?? 0); }
  return data;
}
async function legacyStructure() {
  const levels = await request('/api/structure/complexities/?limit=100', undefined, true);
  await Promise.all(levels.results.map(async level => {
    const [, sections] = await Promise.all([
      request(`/api/structure/conditioners/${level.uuid}/aggregated/?limit=100`, undefined, true),
      request(`/api/structure/sections/${level.uuid}/?limit=100`, undefined, true),
    ]);
    await Promise.all(sections.results.map(section => request(`/api/structure/sections/${section.uuid}/axes/?limit=100`, undefined, true)));
  }));
}
const catalog = await request('/api/ideologies/?limit=100');
const structure = await request('/api/structure/bootstrap/');
const axis = Object.values(structure.axes).flat().slice(0, 20).map(item => ({ uuid: item.uuid, value: 40, margin_left: 10, margin_right: 10 }));
const snapshot = await request('/api/answers/completed/generate/', { axis, conditioners: [] });
const ids = catalog.results.map(item => item.uuid);
async function legacyAffinities() {
  await Promise.all(ids.map(id => request(`/api/ideologies/${id}/affinity/?source_answer_uuid=${snapshot.uuid}`, undefined, true)));
}
async function batchAffinities() {
  let next = 0;
  async function worker() {
    while (next < ids.length) {
      const batch = ids.slice(next, next + 25); next += 25;
      await request('/api/ideologies/affinities/', { ideology_uuids: batch, source_answer_uuid: snapshot.uuid });
    }
  }
  await Promise.all([worker(), worker()]);
}
const measurements = {};
for (const [name, run] of Object.entries({ legacyStructure, bootstrap: () => request('/api/structure/bootstrap/'), legacyAffinities, batchAffinities })) {
  const samples = [];
  for (let i = 0; i < runs; i++) {
    counts = { requests: 0, bytes: 0 };
    const pid = name.startsWith('legacy') ? process.env.BENCHMARK_LEGACY_API_PID : process.env.BENCHMARK_API_PID;
    const cpuStarted = serverCpu(pid);
    const started = performance.now(); await run();
    samples.push({ ms: Math.round(performance.now() - started), ...counts,
      ...(cpuStarted === undefined ? {} : { serverCpuMs: serverCpu(pid) - cpuStarted }) });
  }
  samples.sort((a, b) => a.ms - b.ms);
  measurements[name] = { median: samples[Math.floor(samples.length / 2)], samples };
}
console.log(JSON.stringify({ api: base, legacyApi: legacyBase, delayMs, runs, ideologies: ids.length,
  note: 'Local HTTP comparison on the same data. Latency is simulated per request. Set BENCHMARK_LEGACY_API_BASE_URL to compare the baseline backend; no AWS billing is measured.', measurements }, null, 2));

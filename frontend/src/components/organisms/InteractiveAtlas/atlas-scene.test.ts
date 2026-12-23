import { afterEach, expect, it, vi } from 'vitest';
import * as THREE from 'three';
import { createAtlasScene } from './atlas-scene';

vi.mock('./page-texture', () => ({ createPageTexture: () => new THREE.Texture() }));
vi.mock('three', async importOriginal => {
  const actual = await importOriginal<typeof THREE>();
  return {
    ...actual,
    WebGLRenderer: vi.fn(function () {
      return {
        shadowMap: { enabled: false, autoUpdate: true, needsUpdate: false },
        setPixelRatio: vi.fn(),
        setSize: vi.fn(),
        render: vi.fn(),
        compileAsync: vi.fn(async () => undefined),
        dispose: vi.fn(),
      };
    }),
  };
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

it('gates ambient frames, preserves spread clocks and cleans up scheduling', async () => {
  let time = 0;
  let nextId = 0;
  const frames = new Map<number, FrameRequestCallback>();
  vi.spyOn(performance, 'now').mockImplementation(() => time);
  vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) => {
    frames.set(++nextId, callback);
    return nextId;
  });
  vi.stubGlobal('cancelAnimationFrame', (id: number) => frames.delete(id));
  const document = Object.assign(new EventTarget(), { hidden: false });
  const media = Object.assign(new EventTarget(), { matches: false });
  vi.stubGlobal('document', document);
  vi.stubGlobal('window', { devicePixelRatio: 1, matchMedia: () => media });
  let intersect: (entries: { isIntersecting: boolean }[]) => void = () => {};
  vi.stubGlobal(
    'IntersectionObserver',
    class {
      constructor(callback: typeof intersect) {
        intersect = callback;
      }
      observe() {}
      disconnect() {}
    },
  );
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      disconnect() {}
    },
  );
  const canvas = Object.assign(new EventTarget(), { getBoundingClientRect: () => ({ width: 600, height: 450 }) });
  const onMotionPreference = vi.fn();
  const api = await createAtlasScene(
    canvas as unknown as HTMLCanvasElement,
    {
      ambientEnabled: true,
      onMotionPreference,
      onChange: vi.fn(),
      onError: vi.fn(),
    },
    new AbortController().signal,
  );
  const renderer = vi.mocked(THREE.WebGLRenderer).mock.results[0].value as THREE.WebGLRenderer;
  const render = vi.mocked(renderer.render);
  function advance(milliseconds: number) {
    for (let elapsed = 0; elapsed < milliseconds; elapsed += 16) {
      time += 16;
      const pending = [...frames.values()];
      frames.clear();
      pending.forEach(callback => callback(time));
    }
  }
  try {
    advance(2000);
    const world = render.mock.calls.at(-1)![0];
    const traveller = world.getObjectByName('traveller')!;
    const boat = world.getObjectByName('sailboat')!;
    const inactive = boat.position.clone();
    render.mockClear();
    advance(1000);
    expect(render.mock.calls.length).toBeGreaterThanOrEqual(29);
    expect(render.mock.calls.length).toBeLessThanOrEqual(31);
    expect(boat.position.equals(inactive)).toBe(true);

    api.setAmbientMotion(false);
    advance(500);
    const paused = traveller.position.clone();
    render.mockClear();
    advance(1000);
    expect(render).not.toHaveBeenCalled();
    api.reset();
    advance(1000);
    expect(traveller.position.equals(paused)).toBe(true);
    api.setAmbientMotion(true);
    api.turn(1);
    advance(600);
    expect(traveller.position.equals(paused)).toBe(true);
    expect(boat.position.equals(inactive)).toBe(true);
    advance(1800);
    expect(boat.position.equals(inactive)).toBe(false);
    expect(traveller.position.equals(paused)).toBe(true);

    intersect([{ isIntersecting: false }]);
    const hiddenBoat = boat.position.clone();
    render.mockClear();
    advance(30000);
    expect(render).not.toHaveBeenCalled();
    intersect([{ isIntersecting: true }]);
    advance(16);
    expect(boat.position.equals(hiddenBoat)).toBe(true);
    advance(1000);
    expect(boat.position.equals(hiddenBoat)).toBe(false);

    document.hidden = true;
    document.dispatchEvent(new Event('visibilitychange'));
    render.mockClear();
    advance(10000);
    expect(render).not.toHaveBeenCalled();
    document.hidden = false;
    document.dispatchEvent(new Event('visibilitychange'));
    media.matches = true;
    media.dispatchEvent(new Event('change'));
    advance(1000);
    expect(onMotionPreference).toHaveBeenLastCalledWith(true);
    render.mockClear();
    advance(1000);
    expect(render).not.toHaveBeenCalled();
    api.turn(-1);
    advance(16);
    expect(traveller.position.equals(paused)).toBe(true);
    media.matches = false;
    media.dispatchEvent(new Event('change'));
    advance(1000);
    expect(traveller.position.equals(paused)).toBe(false);
  } finally {
    api.dispose();
  }
  expect(frames.size).toBe(0);
  expect(renderer.dispose).toHaveBeenCalledOnce();
});

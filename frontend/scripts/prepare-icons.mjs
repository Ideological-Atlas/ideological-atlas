import sharp from 'sharp';
import { stat } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

const publicDirectory = new URL('../public/', import.meta.url);
const source = fileURLToPath(new URL('logo.svg', publicDirectory));

for (const [name, size] of [
  ['logo.png', 512],
  ['logo-64.png', 64],
  ['favicon-32.png', 32],
]) {
  const output = fileURLToPath(new URL(name, publicDirectory));
  await sharp(source, { density: 1152 }).resize(size, size).png({ compressionLevel: 9 }).toFile(output);
  console.log(`${name}: ${(await stat(output)).size} bytes`);
}

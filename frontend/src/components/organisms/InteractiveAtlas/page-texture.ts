import * as THREE from 'three';
import { palette, type Chapter } from './palette';

/** The folded page keeps a printed version of the landscape while its relief folds away. */
export function createPageTexture(chapter: Chapter) {
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 704;
  const context = canvas.getContext('2d');
  if (!context) throw new Error('Atlas page illustration is unavailable');
  context.fillStyle = palette.paper;
  context.fillRect(0, 0, 512, 704);
  context.strokeStyle = palette.paperEdge;
  context.lineWidth = 1;
  context.strokeRect(28, 28, 456, 648);
  context.fillStyle = chapter === 'connections' ? palette.water : palette.land;
  context.fillRect(38, 38, 436, 618);

  for (let shape = 0; shape < 4; shape++) {
    const x = 130 + (shape % 2) * 200;
    const y = 145 + Math.floor(shape / 2) * 305;
    for (let level = 0; level < 8; level++) {
      const radius = 85 - level * 9;
      context.beginPath();
      for (let step = 0; step <= 64; step++) {
        const angle = (step / 64) * Math.PI * 2;
        const ripple = 1 + 0.12 * Math.sin(angle * 3 + shape) + 0.06 * Math.cos(angle * 7);
        const px = x + Math.cos(angle) * radius * ripple;
        const py = y + Math.sin(angle) * radius * ripple;
        if (step === 0) context.moveTo(px, py);
        else context.lineTo(px, py);
      }
      context.closePath();
      context.fillStyle = palette.terraces[level];
      context.fill();
      context.strokeStyle = palette.paperEdge;
      context.stroke();
    }
  }
  context.beginPath();
  context.moveTo(55, 350);
  context.bezierCurveTo(130, 210, 320, 480, 455, 270);
  context.strokeStyle = palette.goldLight;
  context.lineWidth = 5;
  context.stroke();
  if (chapter === 'society') {
    for (let i = 0; i < 15; i++) {
      const x = 82 + (i % 5) * 72;
      const y = 235 + Math.floor(i / 5) * 67;
      context.fillStyle = palette.stone;
      context.fillRect(x, y, 36, 34);
      context.fillStyle = palette.roof;
      context.fillRect(x - 3, y - 5, 42, 12);
    }
  }
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

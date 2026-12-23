import * as THREE from 'three';
import { paperHeight } from './book-geometry';

export type MapPoint = readonly [number, number];

export const TRAVELLER_ROUTES: readonly (readonly MapPoint[])[] = [
  [
    [-2.2, -0.08],
    [-1.86, -0.17],
    [-1.28, -0.09],
    [-0.7, -0.34],
    [-0.28, -0.52],
  ],
  [
    [-0.21, 0.13],
    [-0.44, 0.3],
    [-0.65, 0.62],
    [-0.84, 0.9],
    [-1.4, 1.2],
  ],
  [
    [0.22, -0.53],
    [0.59, -0.64],
    [1.03, -0.89],
    [1.32, -1.0],
    [1.39, -1.34],
  ],
  [
    [0.29, 0.9],
    [0.7, 0.82],
    [1.0, 0.54],
    [1.25, 0.2],
    [1.85, 0.32],
    [2.25, 0.6],
  ],
];

/** Return beside the outbound lane, making a continuous loop around an open path. */
export function walkingLoop(points: readonly MapPoint[], halfWidth = 0.035) {
  const center = new THREE.CatmullRomCurve3(points.map(([x, z]) => new THREE.Vector3(x, 0, z)));
  const outward: THREE.Vector3[] = [];
  const returning: THREE.Vector3[] = [];
  for (let index = 0; index <= 40; index++) {
    const point = center.getPointAt(index / 40);
    const tangent = center.getTangentAt(index / 40);
    const offset = new THREE.Vector3(tangent.z, 0, -tangent.x).multiplyScalar(halfWidth);
    outward.push(point.clone().add(offset));
    returning.unshift(point.clone().sub(offset));
  }
  return new THREE.CatmullRomCurve3([...outward, ...returning], true, 'centripetal');
}

export function ellipseRoute(x: number, z: number, radiusX: number, radiusZ: number) {
  return new THREE.CatmullRomCurve3(
    Array.from({ length: 24 }, (_, index) => {
      const angle = (index / 24) * Math.PI * 2;
      return new THREE.Vector3(x + Math.cos(angle) * radiusX, 0, z + Math.sin(angle) * radiusZ);
    }),
    true,
    'centripetal',
  );
}

const CELL = 0.05;
const cell = (value: number) => Math.floor(value / CELL);

/**
 * Height of the highest face under each point, as a ray cast from above would find it. A ray tests
 * every triangle of the relief for every point; here each triangle only meets the points under it.
 */
export function surfaceHeights(points: readonly THREE.Vector3[], surface: THREE.Group) {
  const heights = points.map(() => -Infinity);
  const nearby = new Map<string, number[]>();
  const area = new THREE.Box2();
  points.forEach((point, index) => {
    const key = `${cell(point.x)}:${cell(point.z)}`;
    nearby.set(key, [...(nearby.get(key) ?? []), index]);
    area.expandByPoint(new THREE.Vector2(point.x, point.z));
  });
  for (const object of surface.children) {
    if (!(object instanceof THREE.Mesh)) continue;
    const doubleSided = (object.material as THREE.Material).side === THREE.DoubleSide;
    // The relief is already merged: three consecutive vertices per triangle, in its own coordinates.
    const vertices = object.geometry.attributes.position.array;
    for (let i = 0; i < vertices.length; i += 9) {
      const [ax, ay, az] = [vertices[i], vertices[i + 1], vertices[i + 2]];
      const [bx, by, bz] = [vertices[i + 3], vertices[i + 4], vertices[i + 5]];
      const [cx, cy, cz] = [vertices[i + 6], vertices[i + 7], vertices[i + 8]];
      const left = Math.max(Math.min(ax, bx, cx), area.min.x);
      const right = Math.min(Math.max(ax, bx, cx), area.max.x);
      const top = Math.max(Math.min(az, bz, cz), area.min.y);
      const bottom = Math.min(Math.max(az, bz, cz), area.max.y);
      if (left > right || top > bottom) continue;
      const facing = (bz - az) * (cx - ax) - (bx - ax) * (cz - az);
      if (facing === 0 || (facing < 0 && !doubleSided)) continue;
      for (let column = cell(left); column <= cell(right); column++) {
        for (let row = cell(top); row <= cell(bottom); row++) {
          for (const index of nearby.get(`${column}:${row}`) ?? []) {
            const { x, z } = points[index];
            const b = ((z - az) * (cx - ax) - (x - ax) * (cz - az)) / facing;
            const c = ((bz - az) * (x - ax) - (bx - ax) * (z - az)) / facing;
            if (b < 0 || c < 0 || b + c > 1) continue;
            heights[index] = Math.max(heights[index], ay + b * (by - ay) + c * (cy - ay));
          }
        }
      }
    }
  }
  return heights;
}

/** Sample the completed landscape once; moving actors do not look for the ground every frame. */
export function groundRoute(curve: THREE.CatmullRomCurve3, surface: THREE.Group) {
  const samples = curve.getSpacedPoints(240).slice(0, -1);
  surfaceHeights(samples, surface).forEach((height, index) => {
    const point = samples[index];
    point.y = (height === -Infinity ? paperHeight(point.x) : height) + 0.008;
  });
  return new THREE.CatmullRomCurve3(samples, true, 'centripetal');
}

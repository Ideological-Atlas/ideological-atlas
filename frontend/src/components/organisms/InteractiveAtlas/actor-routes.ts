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

/** Sample the completed landscape once; moving actors do not raycast every frame. */
export function groundRoute(curve: THREE.CatmullRomCurve3, surface: THREE.Group) {
  surface.updateMatrixWorld(true);
  const ray = new THREE.Raycaster();
  const down = new THREE.Vector3(0, -1, 0);
  const samples = curve
    .getSpacedPoints(240)
    .slice(0, -1)
    .map(point => {
      ray.set(new THREE.Vector3(point.x, 3, point.z), down);
      const hit = ray.intersectObject(surface, true)[0];
      point.y = (hit?.point.y ?? paperHeight(point.x)) + 0.008;
      return point;
    });
  return new THREE.CatmullRomCurve3(samples, true, 'centripetal');
}

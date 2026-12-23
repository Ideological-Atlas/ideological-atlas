import { describe, expect, it } from 'vitest';
import * as THREE from 'three';
import { buildSpread as buildSpreadInSteps } from './landscapes';
import type { Steps } from './in-slices';
import { disposeObject, paperHeight } from './book-geometry';
import { CHAPTERS, type Chapter } from './palette';
import { ellipseRoute, surfaceHeights, TRAVELLER_ROUTES, walkingLoop } from './actor-routes';

function complete<T>(steps: Steps<T>): T {
  for (;;) {
    const step = steps.next();
    if (step.done) return step.value;
  }
}

const buildSpread = (chapter: Chapter) => complete(buildSpreadInSteps(chapter));

function actors(group: THREE.Group) {
  return group.children.flatMap(half => half.children.filter(child => child instanceof THREE.Group));
}

describe('living atlas spreads', () => {
  it.each(CHAPTERS)('%s preserves page ownership and independent actor movement', chapter => {
    const spread = buildSpread(chapter);
    try {
      expect(spread.group.children).toHaveLength(2);
      const inhabitants = actors(spread.group);
      expect(inhabitants).toHaveLength(chapter === 'landscapes' ? 4 : chapter === 'connections' ? 3 : 6);
      const positions = inhabitants.map(actor => actor.position.clone());
      spread.update(1);
      inhabitants.forEach((actor, index) => {
        expect(actor.position.distanceTo(positions[index])).toBeGreaterThan(0.01);
        expect(actor.parent?.parent).toBe(spread.group);
        actor.traverse(part => expect(part.castShadow).toBe(false));
      });
      const paused = inhabitants.map(actor => actor.position.clone());
      spread.update(0);
      inhabitants.forEach((actor, index) => expect(actor.position.equals(paused[index])).toBe(true));
    } finally {
      disposeObject(spread.group);
    }
  });

  it.each(CHAPTERS)(
    '%s gives the height that a ray from above would find',
    chapter => {
      const spread = buildSpread(chapter);
      const ray = new THREE.Raycaster();
      const down = new THREE.Vector3(0, -1, 0);
      try {
        spread.group.updateMatrixWorld(true);
        spread.group.children.forEach((half, side) => {
          const points = Array.from({ length: 60 }, (_, index) => {
            const x = 0.2 + ((index * 0.6180339) % 1) * 2.1;
            return new THREE.Vector3(side ? x : -x, 0, -1.4 + ((index * 0.7548776) % 1) * 2.8);
          });
          const surface = half.children.filter(child => child instanceof THREE.Mesh);
          surfaceHeights(points, half as THREE.Group).forEach((height, index) => {
            ray.set(new THREE.Vector3(points[index].x, 3, points[index].z), down);
            expect(height).toBeCloseTo(ray.intersectObjects(surface)[0].point.y, 4);
          });
        });
      } finally {
        disposeObject(spread.group);
      }
    },
    30_000,
  );

  it('does not advance the other spread clock', () => {
    const first = buildSpread('society');
    const second = buildSpread('society');
    try {
      const start = actors(second.group).map(actor => actor.position.clone());
      first.update(9);
      actors(second.group).forEach((actor, index) => expect(actor.position.equals(start[index])).toBe(true));
      second.update(9);
      actors(second.group).forEach((actor, index) =>
        expect(actor.position.equals(actors(first.group)[index].position)).toBe(true),
      );
    } finally {
      disposeObject(first.group);
      disposeObject(second.group);
    }
  });

  it('keeps pedestrians in the streets for a full cycle', () => {
    const spread = buildSpread('society');
    try {
      for (let frame = 0; frame < 800; frame++) {
        spread.update(0.05);
        for (const actor of actors(spread.group)) {
          expect(Math.abs(actor.position.x)).toBeGreaterThan(0.4);
          expect(Math.abs(actor.position.x)).toBeLessThan(2.05);
          // Roofs and treetops must never become part of a pedestrian's path.
          expect(actor.position.y - paperHeight(actor.position.x), JSON.stringify(actor.position)).toBeLessThan(0.065);
        }
      }
    } finally {
      disposeObject(spread.group);
    }
  });

  it('keeps boat hulls inside the sea and clear of islands for a full cycle', () => {
    const spread = buildSpread('connections');
    const ray = new THREE.Raycaster();
    const down = new THREE.Vector3(0, -1, 0);
    try {
      const ships = actors(spread.group);
      for (let frame = 0; frame < 200; frame++) {
        spread.update(0.2);
        spread.group.updateMatrixWorld(true);
        for (const ship of ships) {
          const bounds = new THREE.Box3().setFromObject(ship.children[0]);
          expect(Math.min(Math.abs(bounds.min.x), Math.abs(bounds.max.x))).toBeGreaterThan(0.165);
          expect(Math.max(Math.abs(bounds.min.x), Math.abs(bounds.max.x))).toBeLessThan(2.415);
          expect(bounds.min.z).toBeGreaterThan(-1.56);
          expect(bounds.max.z).toBeLessThan(1.56);
          const surface = ship.parent!.children.filter(child => child instanceof THREE.Mesh);
          for (const x of [bounds.min.x, ship.position.x, bounds.max.x]) {
            for (const z of [bounds.min.z, ship.position.z, bounds.max.z]) {
              ray.set(new THREE.Vector3(x, 3, z), down);
              const hit = ray.intersectObjects(surface)[0];
              expect(hit, `${ship.name} at ${x}, ${z}`).toBeDefined();
              expect(hit.point.y - paperHeight(x), `${ship.name} at ${x}, ${z}`).toBeLessThan(0.065);
            }
          }
        }
      }
    } finally {
      disposeObject(spread.group);
    }
  }, 60_000);

  it('closes routes smoothly without teleporting at the seam', () => {
    for (const curve of [...TRAVELLER_ROUTES.map(points => walkingLoop(points)), ellipseRoute(1.7, 1.3, 0.23, 0.065)]) {
      expect(curve.getPointAt(0).distanceTo(curve.getPointAt(1))).toBeLessThan(0.00001);
      expect(curve.getTangentAt(0).dot(curve.getTangentAt(1))).toBeGreaterThan(0.999);
    }
  });
});

import * as THREE from 'three';
import { createActorModels } from './actor-models';
import { ellipseRoute, groundRoute, TRAVELLER_ROUTES, walkingLoop } from './actor-routes';
import { paperHeight } from './book-geometry';
import type { Steps } from './in-slices';
import { palette, type Chapter } from './palette';

export interface AmbientActor {
  group: THREE.Group;
  update: (time: number) => void;
}

function followRoute(
  model: { group: THREE.Group; animate: (time: number) => void },
  curve: THREE.CatmullRomCurve3,
  duration: number,
  phase: number,
  water = false,
): AmbientActor {
  const position = new THREE.Vector3();
  const tangent = new THREE.Vector3();
  const actor = {
    group: model.group,
    update(time: number) {
      const progress = (phase + time / duration) % 1;
      curve.getPointAt(progress, position);
      curve.getTangentAt(progress, tangent);
      if (water) position.y = paperHeight(position.x) + 0.042;
      model.group.position.copy(position);
      model.group.rotation.y = Math.atan2(tangent.x, tangent.z);
      if (water) {
        // Keep the hull and wake tangent to the book's gently curved sea.
        const slope = (paperHeight(position.x + 0.001) - paperHeight(position.x - 0.001)) / 0.002;
        model.group.rotation.order = 'YXZ';
        model.group.rotation.x = -Math.atan(slope * tangent.x);
        model.group.rotation.z = Math.atan(slope * tangent.z);
      }
      model.animate(time + phase * duration);
    },
  };
  actor.update(0);
  return actor;
}

export function* buildActors(
  chapter: Chapter,
  side: number,
  surface: THREE.Group,
  models: ReturnType<typeof createActorModels>,
): Steps<AmbientActor[]> {
  const actors: AmbientActor[] = [];
  const colors = [palette.roof, palette.waterDeep, palette.gold];
  if (chapter === 'landscapes') {
    const firstRoute = side < 0 ? 0 : 2;
    for (let index = 0; index < 2; index++) {
      const route = groundRoute(walkingLoop(TRAVELLER_ROUTES[firstRoute + index]), surface);
      actors.push(
        followRoute(models.person(colors[index], true), route, 28 + index * 7 + (side > 0 ? 3 : 0), index * 0.37 + 0.1),
      );
      yield;
    }
  } else if (chapter === 'connections') {
    if (side < 0) {
      actors.push(followRoute(models.boat('sailboat'), ellipseRoute(-0.39, 0.05, 0.08, 0.43), 24, 0.15, true));
      actors.push(followRoute(models.boat('ferry'), ellipseRoute(-2.21, 0.2, 0.035, 0.25), 32, 0.58, true));
    } else actors.push(followRoute(models.boat('cargo'), ellipseRoute(1.73, 1.3, 0.23, 0.065), 38, 0.35, true));
  } else {
    for (let index = 0; index < 3; index++) {
      const z = index === 0 ? -0.215 : index === 1 ? 0.225 : 1.24;
      const route = groundRoute(
        walkingLoop(
          [
            [side * 0.48, z],
            [side * 1.97, z],
          ],
          0.022,
        ),
        surface,
      );
      actors.push(
        followRoute(
          models.person(colors[index], false),
          route,
          25 + index * 6 + (side > 0 ? 2 : 0),
          (index * 0.29 + (side > 0 ? 0.18 : 0.05)) % 1,
        ),
      );
      yield;
    }
  }
  return actors;
}

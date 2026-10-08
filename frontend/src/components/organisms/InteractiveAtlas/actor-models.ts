import * as THREE from 'three';
import { palette } from './palette';

export type BoatKind = 'sailboat' | 'ferry' | 'cargo';

/** Resources belong to one spread and are released with its scene graph. */
export function createActorModels() {
  const box = new THREE.BoxGeometry(1, 1, 1);
  const sphere = new THREE.SphereGeometry(0.5, 8, 6);
  const materials = new Map<string, THREE.MeshStandardMaterial>();

  function part(
    shape: 'box' | 'sphere',
    color: string,
    size: [number, number, number],
    position: [number, number, number],
  ) {
    if (!materials.has(color)) materials.set(color, new THREE.MeshStandardMaterial({ color, roughness: 0.85 }));
    const object = new THREE.Mesh(shape === 'box' ? box : sphere, materials.get(color)!);
    object.scale.set(...size);
    object.position.set(...position);
    object.receiveShadow = true;
    return object;
  }

  function person(color: string, traveller: boolean) {
    const group = new THREE.Group();
    group.name = traveller ? 'traveller' : 'pedestrian';
    group.add(part('sphere', palette.stone, [0.045, 0.047, 0.045], [0, 0.134, 0]));
    group.add(part('box', color, [0.043, 0.058, 0.03], [0, 0.084, 0]));
    const limbs: THREE.Group[] = [];
    for (const side of [-1, 1]) {
      const leg = new THREE.Group();
      leg.position.set(side * 0.012, 0.059, 0);
      leg.add(part('box', palette.ink, [0.016, 0.052, 0.018], [0, -0.026, 0]));
      const arm = new THREE.Group();
      arm.position.set(side * 0.029, 0.109, 0);
      arm.add(part('box', color, [0.014, 0.047, 0.017], [0, -0.023, 0]));
      group.add(leg, arm);
      limbs.push(leg, arm);
    }
    if (traveller) group.add(part('box', palette.gold, [0.037, 0.043, 0.026], [0, 0.086, -0.027]));
    return {
      group,
      animate(time: number) {
        const step = Math.sin(time * 7) * 0.43;
        limbs[0].rotation.x = step;
        limbs[1].rotation.x = -step * 0.7;
        limbs[2].rotation.x = -step;
        limbs[3].rotation.x = step * 0.7;
      },
    };
  }

  function boat(kind: BoatKind) {
    const group = new THREE.Group();
    group.name = kind;
    const body = new THREE.Group();
    const length = kind === 'sailboat' ? 0.22 : kind === 'ferry' ? 0.3 : 0.36;
    body.add(part('sphere', palette.cover, [length * 0.4, 0.065, length], [0, 0.018, 0]));
    body.add(part('box', palette.paper, [length * 0.31, 0.022, length * 0.69], [0, 0.045, 0]));
    if (kind === 'sailboat') {
      body.add(part('box', palette.gold, [0.009, 0.2, 0.009], [0, 0.15, 0]));
      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute(
        'position',
        new THREE.Float32BufferAttribute([-0.075, 0.065, 0, 0, 0.25, 0, 0.065, 0.065, 0], 3),
      );
      geometry.computeVertexNormals();
      const sail = new THREE.Mesh(
        geometry,
        new THREE.MeshStandardMaterial({ color: palette.paper, side: THREE.DoubleSide }),
      );
      sail.rotation.y = Math.PI / 4;
      body.add(sail);
    } else {
      body.add(part('box', palette.stone, [0.075, 0.07, 0.075], [0, 0.086, -length * 0.22]));
      body.add(part('box', palette.waterDeep, [0.077, 0.018, 0.06], [0, 0.095, -length * 0.22]));
      if (kind === 'cargo') {
        for (let index = 0; index < 4; index++)
          body.add(
            part(
              'box',
              index % 2 ? palette.roof : palette.gold,
              [0.068, 0.043, 0.042],
              [0, 0.078, -0.035 + index * 0.046],
            ),
          );
      } else body.add(part('box', palette.paper, [0.075, 0.045, 0.11], [0, 0.075, 0.04]));
    }
    const wake = new THREE.Group();
    const wakeMaterial = new THREE.MeshBasicMaterial({
      color: palette.coast,
      transparent: true,
      opacity: 0.45,
      depthWrite: false,
    });
    for (let index = 0; index < 3; index++) {
      for (const side of [-1, 1]) {
        const streak = new THREE.Mesh(box, wakeMaterial);
        streak.scale.set(0.006, 0.002, 0.075);
        streak.rotation.y = side * -0.55;
        streak.position.set(side * (0.02 + index * 0.014), 0.006, -length / 2 - 0.015 - index * 0.038);
        wake.add(streak);
      }
    }
    group.add(body, wake);
    return {
      group,
      animate(time: number) {
        body.rotation.z = Math.sin(time * 1.5) * 0.035;
        body.position.y = Math.sin(time * 1.9) * 0.004;
        wakeMaterial.opacity = 0.35 + Math.sin(time * 2) * 0.1;
      },
    };
  }
  return { person, boat };
}

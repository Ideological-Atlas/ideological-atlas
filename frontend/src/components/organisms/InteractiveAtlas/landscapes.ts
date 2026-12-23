import * as THREE from 'three';
import { material, mesh, pageGeometry, paperHeight, path } from './book-geometry';
import { palette, type Chapter } from './palette';
import type { Steps } from './in-slices';
import { mergeMeshes } from './merge-meshes';
import { createActorModels } from './actor-models';
import { buildActors, type AmbientActor } from './ambient-actors';
import { TRAVELLER_ROUTES, type MapPoint } from './actor-routes';

function contourShape(x: number, z: number, radiusX: number, radiusZ: number, seed: number) {
  const points: THREE.Vector2[] = [];
  for (let i = 0; i <= 96; i++) {
    const angle = (i / 96) * Math.PI * 2;
    const ripple = 1 + 0.12 * Math.sin(angle * 3 + seed) + 0.075 * Math.cos(angle * 7 + seed);
    points.push(new THREE.Vector2(x + Math.cos(angle) * radiusX * ripple, -z + Math.sin(angle) * radiusZ * ripple));
  }
  return new THREE.Shape(points);
}

function contour(x: number, z: number, rx: number, rz: number, height: number, color: string, seed: number) {
  const geometry = new THREE.ExtrudeGeometry(contourShape(x, z, rx, rz, seed), {
    depth: 0.038,
    bevelEnabled: false,
    curveSegments: 32,
  });
  geometry.rotateX(-Math.PI / 2);
  const positions = geometry.attributes.position;
  for (let i = 0; i < positions.count; i++) {
    positions.setY(i, positions.getY(i) + paperHeight(positions.getX(i)) - paperHeight(x));
  }
  geometry.computeVertexNormals();
  const object = mesh(geometry, material(color));
  object.position.y = height;
  return object;
}

function* mountain(x: number, z: number, rx: number, rz: number, levels: number, seed: number): Steps<THREE.Group> {
  const group = new THREE.Group();
  for (let level = 0; level < levels; level++) {
    const ratio = Math.pow(1 - level / levels, 1.15);
    const color = levels >= 10 && level > levels - 3 ? palette.snow : palette.terraces[Math.min(level, 7)];
    group.add(
      contour(
        x + level * 0.017,
        z - level * 0.014,
        rx * ratio,
        rz * ratio,
        paperHeight(x) + 0.065 + level * 0.055,
        color,
        seed,
      ),
    );
    yield;
  }
  return group;
}

function lake(x: number, z: number, rx: number, rz: number, seed: number) {
  const group = new THREE.Group();
  const colors = [palette.land, palette.coast, palette.water, palette.waterDeep];
  colors.forEach((color, index) => {
    group.add(
      contour(
        x,
        z,
        rx * (1 - index * 0.13),
        rz * (1 - index * 0.13),
        paperHeight(x) + 0.058 + index * 0.016,
        color,
        seed,
      ),
    );
  });
  return group;
}

function route(points: readonly MapPoint[], color: string) {
  const group = new THREE.Group();
  const positions = points.map(([x, z]) => new THREE.Vector3(x, paperHeight(x) + 0.115, z));
  group.add(path(positions, color, 0.018));
  positions.forEach((point, index) => {
    const ring = mesh(new THREE.TorusGeometry(index % 2 === 0 ? 0.065 : 0.035, 0.015, 6, 20), material(palette.paper));
    ring.rotation.x = -Math.PI / 2;
    ring.position.copy(point);
    ring.position.y += 0.015;
    const dot = mesh(
      new THREE.SphereGeometry(index % 2 === 0 ? 0.06 : 0.032, 12, 8),
      material(color, { roughness: 0.45, metalness: 0.2 }),
    );
    dot.position.copy(ring.position);
    dot.scale.y = 0.45;
    group.add(ring, dot);
  });
  return group;
}

function tree(x: number, z: number, scale = 1) {
  const group = new THREE.Group();
  const trunk = mesh(new THREE.CylinderGeometry(0.016, 0.022, 0.12, 5), material(palette.ink));
  trunk.position.y = 0.06;
  group.add(trunk);
  for (let layer = 0; layer < 3; layer++) {
    const crown = mesh(
      new THREE.ConeGeometry(0.1 - layer * 0.023, 0.17, 7),
      material(palette.terraces[5 + (layer % 3)]),
    );
    crown.position.y = 0.15 + layer * 0.055;
    group.add(crown);
  }
  group.position.set(x, paperHeight(x) + 0.05, z);
  group.scale.setScalar(scale);
  return group;
}

function compass(side: number) {
  const group = new THREE.Group();
  const ring = mesh(new THREE.TorusGeometry(0.15, 0.007, 5, 40), material(palette.gold));
  ring.rotation.x = -Math.PI / 2;
  group.add(ring);
  for (let i = 0; i < 4; i++) {
    const needle = mesh(new THREE.ConeGeometry(0.028, 0.19, 3), material(i % 2 ? palette.gold : palette.ink));
    needle.rotation.x = Math.PI / 2;
    needle.rotation.z = (i * Math.PI) / 2;
    needle.position.set(Math.sin((i * Math.PI) / 2) * 0.08, 0, Math.cos((i * Math.PI) / 2) * 0.08);
    group.add(needle);
  }
  group.position.set(side * 2.15, paperHeight(2.15) + 0.045, 1.38);
  return group;
}

function mapGround(side: number, color = palette.land as string) {
  const geometry = new THREE.PlaneGeometry(2.25, 3.12, 32, 24);
  geometry.rotateX(-Math.PI / 2);
  const positions = geometry.attributes.position;
  for (let i = 0; i < positions.count; i++) {
    const x = positions.getX(i) + side * 1.29;
    positions.setXYZ(i, x, paperHeight(x) + 0.03, positions.getZ(i));
  }
  geometry.computeVertexNormals();
  return mesh(geometry, material(color));
}

function river() {
  const points = [
    [0.9, -1.55],
    [0.72, -1.15],
    [1.2, -0.72],
    [1.12, -0.3],
    [0.68, 0.2],
    [0.8, 0.6],
    [0.52, 1.1],
    [0.34, 1.5],
  ].map(([x, z]) => new THREE.Vector3(x, paperHeight(x) + 0.065, z));
  const group = new THREE.Group();
  const curve = new THREE.CatmullRomCurve3(points);
  for (const [width, color, offset] of [
    [0.12, palette.coast, 0],
    [0.085, palette.water, 0.005],
  ] as const) {
    const vertices: number[] = [];
    const indices: number[] = [];
    for (let i = 0; i <= 100; i++) {
      const point = curve.getPoint(i / 100);
      const tangent = curve.getTangent(i / 100);
      for (const side of [-1, 1]) {
        const x = point.x + tangent.z * width * side;
        vertices.push(x, paperHeight(x) + 0.064 + offset, point.z - tangent.x * width * side);
      }
      if (i < 100) {
        const start = i * 2;
        indices.push(start, start + 2, start + 1, start + 1, start + 2, start + 3);
      }
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3));
    geometry.setAttribute('uv', new THREE.Float32BufferAttribute(new Float32Array((vertices.length / 3) * 2), 2));
    geometry.setIndex(indices);
    geometry.computeVertexNormals();
    group.add(mesh(geometry, material(color, { side: THREE.DoubleSide })));
  }
  return group;
}

function* terrain(side: number): Steps<THREE.Group> {
  const group = new THREE.Group();
  group.add(mapGround(side));
  yield;
  if (side < 0) {
    group.add(yield* mountain(-1.17, -0.95, 0.86, 0.6, 16, 1));
    group.add(yield* mountain(-2.0, -0.67, 0.32, 0.63, 10, 3));
    group.add(yield* mountain(-0.56, 1.03, 0.37, 0.47, 8, 5));
    group.add(yield* mountain(-2.02, 1.04, 0.27, 0.44, 6, 1));
    group.add(lake(-1.38, 0.55, 0.84, 0.72, 2));
    yield;
    group.add(route(TRAVELLER_ROUTES[0], palette.gold));
    yield;
    group.add(route(TRAVELLER_ROUTES[1], palette.water));
    yield;
  } else {
    group.add(yield* mountain(1.84, -1.0, 0.47, 0.5, 13, 2));
    group.add(yield* mountain(0.39, -1.23, 0.26, 0.28, 7, 3));
    group.add(yield* mountain(1.78, 0.76, 0.52, 0.59, 12, 6));
    group.add(yield* mountain(1.62, -0.15, 0.38, 0.42, 8, 1));
    group.add(river());
    yield;
    group.add(lake(2.08, -0.02, 0.2, 0.29, 4));
    yield;
    group.add(route(TRAVELLER_ROUTES[2], palette.gold));
    yield;
    group.add(route(TRAVELLER_ROUTES[3], palette.gold));
    yield;
  }
  for (let i = 0; i < 10; i++) {
    group.add(tree(side * (0.27 + i * 0.057), (side < 0 ? -0.05 : 1.3) + Math.sin(i * 2) * 0.1, 0.55));
    yield;
  }
  return group;
}

function* islands(side: number): Steps<THREE.Group> {
  const group = new THREE.Group();
  group.add(mapGround(side, palette.water));
  yield;
  const locations =
    side < 0
      ? [
          [0.72, -0.92, 0.34],
          [1.74, -0.68, 0.43],
          [1.14, 0.33, 0.47],
          [1.97, 0.93, 0.27],
        ]
      : [
          [0.67, -0.56, 0.31],
          [1.61, -1.0, 0.48],
          [1.72, 0.19, 0.43],
          [0.83, 1.02, 0.3],
        ];
  for (const [x, z, size] of locations) {
    group.add(yield* mountain(side * x, z, size, size * 0.9, 5, x * 10));
  }
  const connection = locations.map(([x, z]) => new THREE.Vector3(side * x, paperHeight(x) + 0.35, z));
  for (let i = 0; i < connection.length - 1; i++) {
    const start = connection[i];
    const end = connection[i + 1];
    const middle = start.clone().lerp(end, 0.5);
    middle.y += 0.4;
    group.add(path([start, middle, end], palette.gold, 0.014));
    yield;
  }
  for (let i = 0; i < 13; i++) {
    const x = side * (0.48 + ((i * 7) % 17) * 0.105);
    const z = -1.35 + ((i * 3) % 13) * 0.21;
    group.add(
      path(
        [
          new THREE.Vector3(x - 0.06, paperHeight(x - 0.06) + 0.045, z),
          new THREE.Vector3(x, paperHeight(x) + 0.045, z + 0.02),
          new THREE.Vector3(x + 0.06, paperHeight(x + 0.06) + 0.045, z),
        ],
        palette.coast,
        0.006,
      ),
    );
    yield;
  }
  return group;
}

function* town(side: number): Steps<THREE.Group> {
  const group = new THREE.Group();
  group.add(mapGround(side));
  yield;
  group.add(yield* mountain(side * 1.55, -1.0, 0.65, 0.39, 7, 2));
  for (let i = 0; i < 15; i++) {
    const x = side * (0.58 + (i % 5) * 0.31 + (side > 0 ? Math.sin(i) * 0.04 : 0));
    const z = -0.42 + Math.floor(i / 5) * 0.43;
    const height = 0.15 + ((i * 7) % 5) * 0.045;
    const building = mesh(new THREE.BoxGeometry(0.19, height, 0.22), material(palette.stone));
    building.position.set(x, paperHeight(x) + 0.09 + height / 2, z);
    const roof = mesh(new THREE.ConeGeometry(0.165, 0.13, 4), material(i % 3 ? palette.roof : palette.cover));
    roof.rotation.y = Math.PI / 4;
    roof.position.set(x, paperHeight(x) + 0.09 + height + 0.065, z);
    group.add(building, roof);
    for (const dx of [-0.046, 0.046]) {
      const window = mesh(new THREE.BoxGeometry(0.028, 0.045, 0.005), material(palette.cover));
      window.position.set(x + dx, paperHeight(x) + 0.09 + height * 0.6, z + 0.112);
      group.add(window);
    }
    yield;
  }
  for (let i = 0; i < 12; i++) {
    group.add(tree(side * (0.5 + i * 0.14), 0.91 + Math.sin(i * 2) * 0.16));
    yield;
  }
  group.add(
    route(
      [
        [side * 0.3, -1.0],
        [side * 0.34, -0.25],
        [side * 0.37, 0.66],
        [side * 1.12, 0.7],
        [side * 2.15, 0.72],
      ],
      palette.gold,
    ),
  );
  return group;
}

export interface Spread {
  group: THREE.Group;
  update: (deltaSeconds: number) => void;
}

export function* buildSpread(chapter: Chapter): Steps<Spread> {
  const group = new THREE.Group();
  const models = createActorModels();
  const actors: AmbientActor[] = [];
  let elapsed = 0;
  for (const side of [-1, 1]) {
    const half = new THREE.Group();
    half.add(mesh(pageGeometry(side), material(palette.paper, { side: THREE.DoubleSide })));
    const build = chapter === 'landscapes' ? terrain : chapter === 'connections' ? islands : town;
    const content = yield* build(side);
    half.add(content, compass(side));
    const surface = yield* mergeMeshes(half);
    const inhabitants = yield* buildActors(chapter, side, surface, models);
    inhabitants.forEach(actor => surface.add(actor.group));
    actors.push(...inhabitants);
    group.add(surface);
  }
  return {
    group,
    update(deltaSeconds: number) {
      elapsed += deltaSeconds;
      actors.forEach(actor => actor.update(elapsed));
    },
  };
}

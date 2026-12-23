import * as THREE from 'three';
import { palette } from './palette';
import type { Steps } from './in-slices';
import { mergeMeshes } from './merge-meshes';

export const PAGE_WIDTH = 2.55;
export const PAGE_DEPTH = 3.5;
export const PAGE_HEIGHT = 0.26;

export function paperHeight(x: number) {
  return PAGE_HEIGHT + Math.sin((Math.abs(x) / PAGE_WIDTH) * Math.PI) * 0.12;
}

export function material(color: THREE.ColorRepresentation, options: THREE.MeshStandardMaterialParameters = {}) {
  return new THREE.MeshStandardMaterial({ color, roughness: 0.86, ...options });
}

export function mesh(geometry: THREE.BufferGeometry, surface: THREE.Material) {
  const object = new THREE.Mesh(geometry, surface);
  object.castShadow = true;
  object.receiveShadow = true;
  return object;
}

export function pageGeometry(side: number, offset = 0, width = PAGE_WIDTH, depth = PAGE_DEPTH) {
  const geometry = new THREE.PlaneGeometry(width, depth, 40, 8);
  geometry.rotateX(-Math.PI / 2);
  const positions = geometry.attributes.position;
  for (let i = 0; i < positions.count; i++) {
    const x = (positions.getX(i) + width / 2) * side;
    positions.setXYZ(i, x, paperHeight(x) + offset, positions.getZ(i));
  }
  if (side < 0) {
    const indices = geometry.index!;
    for (let i = 0; i < indices.count; i += 3) {
      const first = indices.getX(i);
      indices.setX(i, indices.getX(i + 2));
      indices.setX(i + 2, first);
    }
  }
  geometry.computeVertexNormals();
  return geometry;
}

export function path(points: THREE.Vector3[], color: string, radius = 0.012) {
  const curve = new THREE.CatmullRomCurve3(points);
  return mesh(new THREE.TubeGeometry(curve, 80, radius, 6, false), material(color));
}

export function* buildBook(): Steps<THREE.Group> {
  const book = new THREE.Group();
  const paper = material(palette.paper, { side: THREE.DoubleSide });
  const edge = material(palette.paperEdge, { side: THREE.DoubleSide });
  const cover = material(palette.cover, { side: THREE.DoubleSide });
  for (const side of [-1, 1]) {
    for (let layer = 0; layer < 14; layer++) {
      book.add(mesh(pageGeometry(side, -0.2 + layer * 0.015), layer % 3 === 0 ? edge : paper));
      yield;
    }
    for (const offset of [-0.24, -0.28]) {
      book.add(mesh(pageGeometry(side, offset, PAGE_WIDTH + 0.1, PAGE_DEPTH + 0.16), cover));
    }
    for (const z of [-1.8, 1.8]) {
      const border = Array.from({ length: 32 }, (_, i) => {
        const x = side * (0.08 + (i / 31) * 2.5);
        return new THREE.Vector3(x, paperHeight(x) - 0.235, z);
      });
      book.add(path(border, palette.gold, 0.006));
    }
  }
  const spine = mesh(new THREE.CylinderGeometry(0.11, 0.11, 3.65, 16), material(palette.spine));
  spine.rotation.x = Math.PI / 2;
  spine.position.y = 0.05;
  book.add(spine);
  const ribbon = mesh(new THREE.PlaneGeometry(0.12, 0.65), material(palette.gold, { side: THREE.DoubleSide }));
  ribbon.rotation.x = -Math.PI / 2 + 0.2;
  ribbon.position.set(0.1, 0.055, 1.88);
  book.add(ribbon);
  return yield* mergeMeshes(book);
}

export function disposeObject(root: THREE.Object3D) {
  const geometries = new Set<THREE.BufferGeometry>();
  const materials = new Set<THREE.Material>();
  const textures = new Set<THREE.Texture>();
  root.traverse(object => {
    if (!(object instanceof THREE.Mesh)) return;
    geometries.add(object.geometry);
    for (const surface of Array.isArray(object.material) ? object.material : [object.material]) {
      materials.add(surface);
      if ('map' in surface && surface.map instanceof THREE.Texture) textures.add(surface.map);
    }
  });
  textures.forEach(texture => texture.dispose());
  geometries.forEach(geometry => geometry.dispose());
  materials.forEach(surface => surface.dispose());
}

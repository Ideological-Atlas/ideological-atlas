import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { Steps } from './in-slices';

/** Bake static details by material so each paper layer is not a separate draw call. */
export function* mergeMeshes(root: THREE.Group): Steps<THREE.Group> {
  const batches = new Map<string, { material: THREE.MeshStandardMaterial; geometries: THREE.BufferGeometry[] }>();
  const originals = new Set<THREE.Material>();
  root.updateMatrixWorld(true);
  const parts: THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>[] = [];
  root.traverse(object => {
    if (object instanceof THREE.Mesh && object.material instanceof THREE.MeshStandardMaterial) parts.push(object);
  });
  for (const object of parts) {
    const surface = object.material;
    const key = [surface.color.getHex(), surface.roughness, surface.metalness, surface.side].join(':');
    if (!batches.has(key)) batches.set(key, { material: surface.clone(), geometries: [] });
    const geometry = object.geometry.index ? object.geometry.toNonIndexed() : object.geometry.clone();
    geometry.applyMatrix4(object.matrixWorld);
    batches.get(key)!.geometries.push(geometry);
    object.geometry.dispose();
    originals.add(surface);
    yield;
  }
  const result = new THREE.Group();
  for (const batch of batches.values()) {
    const geometry = mergeGeometries(batch.geometries);
    if (!geometry) throw new Error('Atlas geometry could not be merged');
    const object = new THREE.Mesh(geometry, batch.material);
    object.castShadow = true;
    object.receiveShadow = true;
    result.add(object);
    batch.geometries.forEach(part => part.dispose());
    yield;
  }
  originals.forEach(surface => surface.dispose());
  return result;
}

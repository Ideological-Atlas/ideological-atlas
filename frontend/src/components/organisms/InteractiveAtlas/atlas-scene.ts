import * as THREE from 'three';
import { buildBook, disposeObject, material, mesh, PAGE_WIDTH, pageGeometry, paperHeight } from './book-geometry';
import { inSlices, type Steps } from './in-slices';
import { buildSpread, type Spread } from './landscapes';
import { CHAPTERS, palette } from './palette';
import { createPageTexture } from './page-texture';

interface SceneOptions {
  ambientEnabled: boolean;
  onMotionPreference: (reduced: boolean) => void;
  onChange: (page: number, turning: boolean) => void;
  onError: () => void;
}

export interface AtlasScene {
  setAmbientMotion: (enabled: boolean) => void;
  turn: (direction: number) => void;
  rotate: (horizontal: number, vertical: number) => void;
  hover: (horizontal: number, vertical: number) => void;
  zoom: (direction: number) => void;
  reset: () => void;
  dispose: () => void;
}

const TURN_DURATION = 1250;
const REST_ROTATION = -0.12;

function foldHalf(half: THREE.Object3D, scale: number) {
  half.scale.y = scale;
  // Fold above the paper stack, rather than sinking the incoming map beneath it.
  half.position.y = paperHeight(PAGE_WIDTH / 2) * (1 - scale);
}

function* buildPieces(): Steps<{ book: THREE.Group; animatedSpreads: Spread[]; pageTextures: THREE.Texture[] }> {
  const book = yield* buildBook();
  const animatedSpreads: Spread[] = [];
  const pageTextures: THREE.Texture[] = [];
  for (const chapter of CHAPTERS) {
    animatedSpreads.push(yield* buildSpread(chapter));
    pageTextures.push(createPageTexture(chapter));
    yield;
  }
  return { book, animatedSpreads, pageTextures };
}

/** Rejects when the signal is aborted before the scene is ready. Nothing is left behind. */
export async function createAtlasScene(
  canvas: HTMLCanvasElement,
  options: SceneOptions,
  signal: AbortSignal,
): Promise<AtlasScene> {
  const { book, animatedSpreads, pageTextures } = await inSlices(buildPieces(), signal);
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'low-power' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.75));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.autoUpdate = false;
  renderer.shadowMap.needsUpdate = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 40);
  camera.position.set(0, 6.8, 7.2);
  camera.lookAt(0, 0.1, 0);
  scene.add(new THREE.HemisphereLight('#f7edcf', '#4b7773', 2));
  const key = new THREE.DirectionalLight('#fff0d0', 3.2);
  key.position.set(-3, 7, 4);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  Object.assign(key.shadow.camera, { left: -4, right: 4, top: 4, bottom: -4, near: 0.5, far: 16 });
  key.shadow.normalBias = 0.025;
  key.shadow.bias = -0.0003;
  scene.add(key);
  const fill = new THREE.DirectionalLight('#b9e5e4', 1.7);
  fill.position.set(4, 3, -3);
  scene.add(fill);

  book.rotation.y = REST_ROTATION;
  scene.add(book);
  const spreads = animatedSpreads.map(spread => spread.group);
  spreads.forEach((spread, index) => {
    spread.visible = index === 0;
    book.add(spread);
  });
  const leafMaterial = material(palette.paper, { side: THREE.DoubleSide, map: pageTextures[0] });
  const leaf = mesh(pageGeometry(1, 0.02), leafMaterial);
  leaf.visible = false;
  book.add(leaf);

  const shadow = mesh(new THREE.PlaneGeometry(20, 20), new THREE.ShadowMaterial({ opacity: 0.22 }));
  shadow.rotation.x = -Math.PI / 2;
  shadow.position.y = -0.24;
  shadow.castShadow = false;
  scene.add(shadow);

  function release() {
    leafMaterial.map = null;
    pageTextures.forEach(texture => texture.dispose());
    disposeObject(scene);
    key.shadow.dispose();
    renderer.dispose();
  }

  // The graphics card prepares its programs on its own; the first frame would otherwise wait for them.
  await renderer.compileAsync(scene, camera);
  if (signal.aborted) {
    release();
    throw signal.reason;
  }

  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  let motionReduced = reducedMotion.matches;
  const target = { x: 0, y: REST_ROTATION, zoom: 1.1, hoverX: 0, hoverY: 0 };
  camera.zoom = target.zoom;
  let currentPage = 0;
  let transition: { from: number; to: number; direction: number; start: number } | null = null;
  let frame = 0;
  let visible = true;
  let disposed = false;
  let lastFrame: number | null = null;
  let ambientEnabled = options.ambientEnabled;
  let forceRender = true;
  let nextAmbientFrame = 0;

  function invalidate() {
    forceRender = true;
    scheduleFrame();
  }

  function scheduleFrame() {
    if (!frame && !disposed && visible && !document.hidden) frame = requestAnimationFrame(render);
  }

  function finishTurn() {
    if (!transition) return;
    currentPage = transition.to;
    spreads.forEach((spread, index) => {
      spread.visible = index === currentPage;
      spread.children.forEach(half => {
        half.visible = true;
        foldHalf(half, 1);
      });
    });
    transition = null;
    renderer.shadowMap.needsUpdate = true;
    leaf.visible = false;
    options.onChange(currentPage, false);
  }

  function animateTurn(time: number) {
    if (!transition) return false;
    const progress = Math.min(1, (time - transition.start) / TURN_DURATION);
    if (progress === 1 || motionReduced) {
      finishTurn();
      return false;
    }
    const { from, to, direction } = transition;
    const turningHalf = direction > 0 ? 1 : 0;
    const landingHalf = 1 - turningHalf;
    const fold = Math.min(1, progress / 0.2);
    const unfold = Math.max(0.02, (progress - 0.75) / 0.25);
    foldHalf(spreads[from].children[turningHalf], Math.max(0.02, 1 - fold));
    spreads[from].children[turningHalf].visible = progress < 0.2;
    spreads[to].visible = progress >= 0.18;
    foldHalf(spreads[to].children[turningHalf], Math.min(1, Math.max(0.02, (progress - 0.25) / 0.4)));
    spreads[to].children[landingHalf].visible = progress > 0.65;
    foldHalf(spreads[to].children[landingHalf], Math.min(1, unfold));
    spreads[from].children[landingHalf].visible = progress < 0.65;
    const turnProgress = THREE.MathUtils.clamp((progress - 0.12) / 0.76, 0, 1);
    const eased = turnProgress * turnProgress * (3 - 2 * turnProgress);
    leaf.visible = progress > 0.12 && progress < 0.9;
    const angle = Math.PI * eased;
    const positions = leaf.geometry.attributes.position;
    for (let i = 0; i < positions.count; i++) {
      const column = i % 41;
      const x = (column / 40) * PAGE_WIDTH;
      const curl = Math.sin(eased * Math.PI) * Math.sin((x / PAGE_WIDTH) * Math.PI) * 0.42;
      const y = paperHeight(x) - paperHeight(0) + curl;
      positions.setXY(
        i,
        direction * (x * Math.cos(angle) - y * Math.sin(angle)),
        paperHeight(0) + 0.03 + x * Math.sin(angle) + y * Math.cos(angle),
      );
    }
    positions.needsUpdate = true;
    leaf.geometry.computeVertexNormals();
    return true;
  }

  function render(time: number) {
    frame = 0;
    if (disposed) return;
    const wantedX = target.x + target.hoverX;
    const wantedY = target.y + target.hoverY;
    const rotationChanged = Math.abs(book.rotation.x - wantedX) + Math.abs(book.rotation.y - wantedY) > 0.0001;
    const moving = rotationChanged || Math.abs(camera.zoom - target.zoom) > 0.001;
    const ambient = ambientEnabled && !motionReduced;
    const elapsed = lastFrame === null ? 0 : time - lastFrame;
    if (!forceRender && !transition && !moving && ambient && time < nextAmbientFrame) {
      scheduleFrame();
      return;
    }
    const delta = Math.min(elapsed / 1000, 0.05);
    lastFrame = time;
    nextAmbientFrame = forceRender || transition || moving ? time + 1000 / 30 : nextAmbientFrame + 1000 / 30;
    if (nextAmbientFrame < time) nextAmbientFrame = time + 1000 / 30;
    forceRender = false;
    const smoothing = motionReduced ? 1 : 1 - Math.exp(-12 * delta);
    book.rotation.x = THREE.MathUtils.lerp(book.rotation.x, wantedX, smoothing);
    book.rotation.y = THREE.MathUtils.lerp(book.rotation.y, wantedY, smoothing);
    const turnProgress = transition ? THREE.MathUtils.clamp((time - transition.start) / TURN_DURATION, 0, 1) : 0;
    const pageLift = Math.sin(turnProgress * Math.PI);
    camera.zoom = transition
      ? target.zoom * (1 - pageLift * 0.28)
      : THREE.MathUtils.lerp(camera.zoom, target.zoom, smoothing);
    camera.lookAt(0, 0.1 + pageLift * 0.3, 0);
    camera.updateProjectionMatrix();
    const wasTurning = transition !== null;
    const turning = animateTurn(time);
    if (ambient && !wasTurning) animatedSpreads[currentPage].update(delta);
    if (rotationChanged || wasTurning) renderer.shadowMap.needsUpdate = true;
    renderer.render(scene, camera);
    if (turning || moving || ambient) scheduleFrame();
    else lastFrame = null;
  }

  function resize() {
    const { width, height } = canvas.getBoundingClientRect();
    if (!width || !height) return;
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    invalidate();
  }

  function visibilityChanged() {
    lastFrame = null;
    if (document.hidden) {
      cancelAnimationFrame(frame);
      frame = 0;
    } else invalidate();
  }

  function contextLost(event: Event) {
    event.preventDefault();
    cancelAnimationFrame(frame);
    frame = 0;
    options.onError();
  }

  const resizeObserver = new ResizeObserver(resize);
  resizeObserver.observe(canvas);
  const intersection = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    lastFrame = null;
    if (visible) invalidate();
    else {
      cancelAnimationFrame(frame);
      frame = 0;
    }
  });
  intersection.observe(canvas);
  canvas.addEventListener('webglcontextlost', contextLost);
  document.addEventListener('visibilitychange', visibilityChanged);
  function motionPreferenceChanged() {
    lastFrame = null;
    motionReduced = reducedMotion.matches;
    options.onMotionPreference(motionReduced);
    invalidate();
  }
  reducedMotion.addEventListener('change', motionPreferenceChanged);
  motionPreferenceChanged();
  resize();

  return {
    setAmbientMotion(enabled) {
      ambientEnabled = enabled;
      lastFrame = null;
      invalidate();
    },
    turn(direction) {
      const next = currentPage + direction;
      if (transition || next < 0 || next >= spreads.length) return;
      transition = { from: currentPage, to: next, direction, start: performance.now() };
      leafMaterial.map = pageTextures[currentPage];
      options.onChange(currentPage, true);
      if (motionReduced) finishTurn();
      invalidate();
    },
    rotate(horizontal, vertical) {
      target.y = THREE.MathUtils.clamp(target.y + horizontal, -0.65, 0.65);
      target.x = THREE.MathUtils.clamp(target.x + vertical, -0.22, 0.3);
      target.hoverX = 0;
      target.hoverY = 0;
      invalidate();
    },
    hover(horizontal, vertical) {
      if (motionReduced) return;
      target.hoverY = horizontal * 0.055;
      target.hoverX = vertical * 0.035;
      invalidate();
    },
    zoom(direction) {
      target.zoom = THREE.MathUtils.clamp(target.zoom + direction * 0.1, 0.9, 1.2);
      invalidate();
    },
    reset() {
      Object.assign(target, { x: 0, y: REST_ROTATION, zoom: 1.1, hoverX: 0, hoverY: 0 });
      invalidate();
    },
    dispose() {
      disposed = true;
      cancelAnimationFrame(frame);
      resizeObserver.disconnect();
      intersection.disconnect();
      canvas.removeEventListener('webglcontextlost', contextLost);
      document.removeEventListener('visibilitychange', visibilityChanged);
      reducedMotion.removeEventListener('change', motionPreferenceChanged);
      release();
    },
  };
}

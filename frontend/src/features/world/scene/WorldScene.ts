/**
 * The 3D view of a world. Plain Three.js behind a small imperative API, so React never renders
 * per frame: the page pushes frames in, and the scene draws on its own animation loop.
 *
 * World coordinates (x, y) map to scene (x − W/2, height, y − H/2).
 */
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';

import type { Frame, MemoryPlace, WorldSummary } from '../../../types/api';
import { colorizer, type ColorMode } from './colors';
import { Creatures, type Highlight } from './creatures';
import { buildEnvironment, createUniforms, disposeTree, lightSky } from './environment';
import { buildField, surfaceAt, type TerrainField } from './field';
import { MemoryMarks } from './memoryMarks';
import { MotionBuffer } from './motion';
import { Plants, Shockwaves, Sparks } from './particles';
import { EMBER_400, LUMEN_300, MIST_100, MIST_50 } from '../../../styles/tokens';

/** Rendering effort, best first. `auto` steps down while the frame rate stays low. */
const LEVELS = [
  { bloom: true, pixelRatio: 1.5 },
  { bloom: true, pixelRatio: 1 },
  { bloom: false, pixelRatio: 1 },
  { bloom: false, pixelRatio: 0.7 },
] as const;
const SLOW_FRAME = 36; // ms; slower than this for SLOW_AFTER ms lowers the level
const SLOW_AFTER = 1500;
const IDLE_FRAME = 40; // ms between pictures while the world is paused and the camera is still

/** The level this machine settled on, kept while the app is open. */
let settledLevel = 0;

// Every colour here is chosen as it should look on screen, so no conversion may be applied.
THREE.ColorManagement.enabled = false;

const PICK_RADIUS = 26; // screen pixels
const TRAIL_POINTS = 240;

export interface SceneStats {
  fps: number;
  drawCalls: number;
  triangles: number;
  level: number;
}

export interface SceneCallbacks {
  onSelect: (id: number | null) => void;
  /** The user picked a spot on the ground while placing an event. */
  onPlace: (x: number, y: number) => void;
  /** The browser took the 3D context away (a graphics reset): nothing more can be drawn. */
  onLost?: () => void;
}

export interface SceneOptions extends SceneCallbacks {
  /** Fix the rendering level instead of adapting it. */
  level?: number;
  reducedMotion?: boolean;
  /**
   * A picture to look at, not an instrument: the camera stands low and close with the horizon
   * in view and turns slowly round the island, and the pointer does nothing.
   */
  vista?: boolean;
}

/** Where the camera of the lab stands, as a direction from the island to the eye. */
const OVERVIEW = new THREE.Vector3(0.14, 0.8, 1).normalize();
const FOV = 42;
/** How a vista stands: low and close, with the horizon in the upper part of the picture. */
const VISTA = {
  fov: 54,
  /** Height of the eye above the horizon, and the side it starts on, in radians. */
  elevation: 0.22,
  azimuth: 0.28,
  /** Share of the picture's width the island takes where the eye rests on it. */
  across: 0.92,
  /** Least share of the picture's height the island takes from front to back. */
  deep: 0.24,
  /** Where the middle of the island sits, as a share of the picture's height from the top. */
  rests: 0.34,
};

function circle(color: string, opacity: number): THREE.LineLoop {
  const points = Array.from({ length: 96 }, (_, i) => {
    const angle = (i / 96) * Math.PI * 2;
    return new THREE.Vector3(Math.cos(angle), 0, Math.sin(angle));
  });
  const loop = new THREE.LineLoop(
    new THREE.BufferGeometry().setFromPoints(points),
    new THREE.LineBasicMaterial({ color, transparent: true, opacity, depthTest: false }),
  );
  loop.visible = false;
  loop.renderOrder = 7;
  return loop;
}

export class WorldScene {
  private readonly renderer: THREE.WebGLRenderer;
  private readonly composer: EffectComposer;
  private readonly bloom: UnrealBloomPass;
  private readonly scene = new THREE.Scene();
  private readonly camera = new THREE.PerspectiveCamera(FOV, 1, 2, 9000);
  private readonly controls: OrbitControls;
  private readonly uniforms = createUniforms();
  private readonly motion = new MotionBuffer();
  private readonly creatures = new Creatures(this.uniforms);
  private readonly sparks = new Sparks(this.uniforms);
  private readonly waves = new Shockwaves(this.uniforms);
  private readonly marker = circle(MIST_50, 0.95);
  private readonly senseRing = circle(LUMEN_300, 0.4);
  private readonly placeRing = circle(EMBER_400, 0.95);
  private readonly memoryMarks = new MemoryMarks();
  private readonly trail: THREE.Line;
  private readonly resizer: ResizeObserver;
  private plants: Plants | null = null;
  private environment: THREE.Group | null = null;
  private world: WorldSummary | null = null;
  private field: TerrainField | null = null;
  private mode: ColorMode = 'species';
  private highlight: Highlight = { selected: null, species: null };
  private senseRadius = 0;
  private remembered: { places: readonly MemoryPlace[]; radius: number } | null = null;
  private following = false;
  private placing: number | null = null;
  private insets = { right: 0, bottom: 0 };
  private intro: { from: number; start: THREE.Vector3; end: THREE.Vector3 } | null = null;
  private home = true; // the camera still shows the whole world, nobody has moved it
  private level: number;
  private readonly adaptive: boolean;
  private trailCount = 0;
  private raf = 0;
  private last = 0;
  private slowFor = 0;
  private drawn = 0;
  private busyUntil = 0;
  private smoothed = 1000 / 60;
  private pressed: { x: number; y: number } | null = null;
  private drawing = true;
  private placed = false; // a vista has put the camera somewhere, so its side can be kept

  constructor(
    private readonly container: HTMLElement,
    private readonly options: SceneOptions,
  ) {
    this.renderer = new THREE.WebGLRenderer({
      antialias: true,
      powerPreference: 'high-performance',
      // The page asks before it builds a scene (graphics.ts). Asking again here means a scene
      // is never drawn in software, even if acceleration went away in between.
      failIfMajorPerformanceCaveat: true,
    });
    this.renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
    this.renderer.setClearColor(this.uniforms.uFog.value);
    this.renderer.info.autoReset = false;
    container.appendChild(this.renderer.domElement);
    this.renderer.domElement.className = 'block size-full touch-none outline-none';
    this.renderer.domElement.addEventListener('webglcontextlost', this.onContextLost);

    this.composer = new EffectComposer(
      this.renderer,
      new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: 2 }),
    );
    this.composer.addPass(new RenderPass(this.scene, this.camera));
    this.bloom = new UnrealBloomPass(new THREE.Vector2(1, 1), 0.6, 0.5, 0.72);
    this.composer.addPass(this.bloom);
    this.composer.addPass(new OutputPass());
    this.adaptive = options.level === undefined;
    this.level = Math.min(LEVELS.length - 1, options.level ?? settledLevel);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.controls.maxPolarAngle = 1.45;
    this.controls.zoomToCursor = true;
    this.controls.screenSpacePanning = false;
    this.controls.addEventListener('start', () => {
      this.intro = null;
      this.home = false;
    });
    this.controls.addEventListener('change', () => (this.busyUntil = performance.now() + 800));
    if (options.vista) {
      this.camera.fov = VISTA.fov;
      this.controls.enabled = false;
      this.controls.autoRotate = !options.reducedMotion;
      this.controls.autoRotateSpeed = 0.28;
    }

    const trail = new THREE.BufferGeometry();
    trail.setAttribute(
      'position',
      new THREE.BufferAttribute(new Float32Array(TRAIL_POINTS * 3), 3),
    );
    this.trail = new THREE.Line(
      trail,
      new THREE.LineBasicMaterial({ color: MIST_100, transparent: true, opacity: 0.5 }),
    );
    this.trail.frustumCulled = false;
    this.scene.add(
      this.creatures.group,
      this.sparks.points,
      this.waves.group,
      this.marker,
      this.senseRing,
      this.placeRing,
      this.memoryMarks.group,
      this.trail,
    );

    const canvas = this.renderer.domElement;
    if (options.vista) {
      canvas.style.pointerEvents = 'none';
    } else {
      canvas.addEventListener('pointerdown', this.onPointerDown);
      canvas.addEventListener('pointerup', this.onPointerUp);
      canvas.addEventListener('pointermove', this.onPointerMove);
    }
    this.resizer = new ResizeObserver(() => {
      this.resize();
      this.reframe();
    });
    this.resizer.observe(container);
    this.resize();
    this.raf = requestAnimationFrame(this.tick);
  }

  // -- inputs -------------------------------------------------------------
  setWorld(world: WorldSummary): void {
    const first =
      this.world?.width !== world.width || this.world.height !== world.height || !this.environment;
    if (this.environment) {
      this.scene.remove(this.environment);
      disposeTree(this.environment);
    }
    this.world = world;
    this.field = buildField(world);
    this.environment = buildEnvironment(world, this.field, this.uniforms);
    this.scene.add(this.environment);
    if (!this.plants) {
      this.plants = new Plants(this.uniforms, world.food_colour);
      this.scene.add(this.plants.points);
      this.resize();
    }
    const size = Math.max(world.width, world.height);
    this.uniforms.uFogRange.value.set(size * 1.6, size * 4.2);
    // The sea has faded into the haze well before the view ends.
    this.camera.far = Math.max(9000, size * 9);
    this.camera.updateProjectionMatrix();
    this.controls.minDistance = 26;
    this.placeMemory();
    if (first) this.resetView(true);
  }

  pushFrame(frame: Frame): void {
    const now = performance.now();
    this.motion.push(frame, now);
    this.busyUntil = now + 1500;
    const { light, temperature, growth } = frame.climate;
    this.uniforms.uLight.value = light;
    this.uniforms.uWarmth.value = temperature / 25;
    this.uniforms.uGrowth.value = growth;
    lightSky(this.uniforms);
    this.renderer.setClearColor(this.uniforms.uFog.value);
    this.dress(frame);
    if (this.world && this.field) {
      const seconds = this.uniforms.uTime.value;
      this.plants?.update(frame, this.world, this.field);
      this.sparks.mark(frame, this.world, this.field, seconds);
      for (const event of frame.new_events) {
        if (event.kind === 'meteor' || event.kind === 'migration') {
          this.waves.start(event, this.world, this.field, seconds);
        }
      }
    }
  }

  /** Forget the current run (another session is about to stream). */
  clear(): void {
    this.motion.clear();
    this.trailCount = 0;
  }

  setMode(mode: ColorMode): void {
    this.mode = mode;
    this.redress();
  }

  setHighlight(highlight: Highlight): void {
    if (highlight.selected !== this.highlight.selected) this.trailCount = 0;
    this.highlight = highlight;
    this.redress();
  }

  /** Radius within which the selected organism really senses right now (0 hides the ring). */
  setSenseRadius(radius: number): void {
    this.senseRadius = radius;
  }

  /** The places the selected organism remembers, each `radius` wide; null draws none. */
  setMemory(places: readonly MemoryPlace[] | null, radius: number): void {
    this.remembered = places ? { places, radius } : null;
    this.placeMemory();
  }

  setFollowing(following: boolean): void {
    this.following = following;
    if (following) this.home = false;
  }

  /** Pixels covered by panels: the picture is centred in what remains visible. */
  setInsets(right: number, bottom: number): void {
    if (right === this.insets.right && bottom === this.insets.bottom) return;
    this.insets = { right, bottom };
    this.resize();
    this.reframe();
  }

  /** Show a ring of this radius under the pointer and report the next click on the ground. */
  setPlacing(radius: number | null): void {
    this.placing = radius;
    this.placeRing.visible = false;
    this.renderer.domElement.style.cursor = radius === null ? '' : 'crosshair';
  }

  /** Stop drawing while nobody can see the picture; start again when somebody can. */
  setDrawing(drawing: boolean): void {
    this.drawing = drawing;
  }

  resetView(animate = false): void {
    if (!this.world) return;
    const size = Math.max(this.world.width, this.world.height);
    const { eye: end, target } = this.overview();
    this.controls.target.copy(target);
    this.following = false;
    this.home = true;
    if (animate && !this.options.reducedMotion) {
      const start = this.options.vista
        ? end.clone().add(new THREE.Vector3(size * 0.1, size * 0.3, size * 0.45))
        : new THREE.Vector3(size * 0.75, size * 0.2, size * 0.85);
      this.intro = { from: performance.now(), start, end };
      this.camera.position.copy(start);
    } else {
      this.intro = null;
      this.camera.position.copy(end);
    }
  }

  get stats(): SceneStats {
    const { calls, triangles } = this.renderer.info.render;
    return { fps: 1000 / this.smoothed, drawCalls: calls, triangles, level: this.level };
  }

  dispose(): void {
    cancelAnimationFrame(this.raf);
    this.resizer.disconnect();
    this.controls.dispose();
    disposeTree(this.scene);
    this.composer.dispose();
    this.bloom.dispose();
    this.renderer.dispose();
    // Giving the context back is itself a loss: it must not be reported as one.
    this.renderer.domElement.removeEventListener('webglcontextlost', this.onContextLost);
    this.renderer.forceContextLoss();
    this.renderer.domElement.remove();
  }

  private readonly onContextLost = (): void => this.options.onLost?.();

  // -- framing ------------------------------------------------------------
  /**
   * Where a vista looks from: across the island from low down, as close as lets it fill the
   * width of the picture, and on a narrow screen closer still, so that it never shrinks to a
   * sliver. The sea and the sky take the rest of the picture.
   */
  private vista(): { eye: THREE.Vector3; target: THREE.Vector3 } {
    const { width, height } = this.world ?? { width: 1, height: 1 };
    const size = Math.max(width, height);
    const vertical = Math.tan((VISTA.fov * Math.PI) / 360);
    const fills = size / 2 / (VISTA.across * vertical * this.camera.aspect);
    const stays = (size * Math.sin(VISTA.elevation)) / (2 * VISTA.deep * vertical);
    const target = new THREE.Vector3(0, this.field?.waterHeight ?? 0, 0);
    // The camera turns round the island by itself: a new fit keeps the side it has reached.
    const from = this.camera.position.clone().sub(target);
    const azimuth = this.placed ? Math.atan2(from.x, from.z) : VISTA.azimuth;
    const back = new THREE.Vector3(
      Math.sin(azimuth) * Math.cos(VISTA.elevation),
      Math.sin(VISTA.elevation),
      Math.cos(azimuth) * Math.cos(VISTA.elevation),
    );
    this.placed = true;
    return { eye: target.clone().addScaledVector(back, Math.min(fills, stays)), target };
  }

  /** The closest view that shows the whole island, centred in the space between the panels. */
  private overview(): { eye: THREE.Vector3; target: THREE.Vector3 } {
    if (this.options.vista) return this.vista();
    const { width, height } = this.world ?? { width: 1, height: 1 };
    const back = OVERVIEW.clone();
    const right = new THREE.Vector3(0, 1, 0).cross(back).normalize();
    const up = back.clone().cross(right);
    const pixels = { x: this.container.clientWidth || 1, y: this.container.clientHeight || 1 };
    const slope = Math.tan((this.camera.fov * Math.PI) / 360) / pixels.y;
    const limitX = slope * Math.max(0.3 * pixels.x, pixels.x - this.insets.right - 32);
    const limitY = slope * Math.max(0.3 * pixels.y, pixels.y - this.insets.bottom - 92);
    const target = new THREE.Vector3();
    const corner = new THREE.Vector3();
    let distance = Math.max(width, height);
    // Perspective couples distance and centring, so both are corrected together a few times.
    for (let round = 0; round < 12; round++) {
      const x = { min: Infinity, max: -Infinity };
      const y = { min: Infinity, max: -Infinity };
      for (const sx of [-0.5, 0.5]) {
        for (const sz of [-0.5, 0.5]) {
          corner.set(sx * width, 0, sz * height).sub(target);
          const depth = Math.max(1, distance - corner.dot(back));
          x.min = Math.min(x.min, corner.dot(right) / depth);
          x.max = Math.max(x.max, corner.dot(right) / depth);
          y.min = Math.min(y.min, corner.dot(up) / depth);
          y.max = Math.max(y.max, corner.dot(up) / depth);
        }
      }
      target.addScaledVector(right, ((x.min + x.max) / 2) * distance);
      target.addScaledVector(up, ((y.min + y.max) / 2) * distance);
      distance *= Math.max((x.max - x.min) / (2 * limitX), (y.max - y.min) / (2 * limitY));
    }
    // Orbiting should turn around a point on the ground, not one above or below it.
    const drop = target.y / back.y;
    target.addScaledVector(back, -drop);
    // A tall, narrow screen needs more distance than the usual zoom limit allows.
    const size = Math.max(width, height);
    this.controls.maxDistance = Math.max(size * 2.4, (distance + drop) * 1.2);
    return { eye: target.clone().addScaledVector(back, distance + drop), target };
  }

  /** Fit the world again after a layout change, unless the user has moved the camera. */
  private reframe(): void {
    if (!this.world || !this.home || this.following) return;
    const { eye, target } = this.overview();
    this.controls.target.copy(target);
    if (this.intro) this.intro.end.copy(eye);
    else this.camera.position.copy(eye);
  }

  // -- drawing ------------------------------------------------------------
  private redress(): void {
    if (this.motion.latest) this.dress(this.motion.latest);
  }

  private dress(frame: Frame): void {
    const slots = this.world?.memory?.slots ?? 0;
    this.creatures.dress(frame, colorizer(this.mode, frame, slots), this.highlight);
  }

  private placeMemory(): void {
    const { world, field, remembered } = this;
    if (world && field && remembered) {
      this.memoryMarks.show(remembered.places, remembered.radius, world, field);
    } else this.memoryMarks.hide();
    this.busyUntil = performance.now() + 200;
  }

  private resize(): void {
    const width = Math.max(1, this.container.clientWidth);
    const height = Math.max(1, this.container.clientHeight);
    const level = LEVELS[this.level] ?? LEVELS[0];
    const ratio = Math.min(window.devicePixelRatio || 1, level.pixelRatio);
    this.camera.aspect = width / height;
    // A vista keeps the island above the middle, where the page leaves the picture clear.
    const { right, bottom } = this.options.vista
      ? { right: 0, bottom: (1 - 2 * VISTA.rests) * height }
      : this.insets;
    this.camera.setViewOffset(width, height, right / 2, bottom / 2, width, height);
    this.renderer.setPixelRatio(ratio);
    this.renderer.setSize(width, height, false);
    this.composer.setPixelRatio(ratio);
    this.composer.setSize(width, height);
    // The glow is a blur, so half the resolution looks the same for a quarter of the work.
    this.bloom.setSize((width * ratio) / 2, (height * ratio) / 2);
    const pixels = (height * ratio) / (2 * Math.tan((this.camera.fov * Math.PI) / 360));
    if (this.plants) this.plants.pixels = pixels;
    this.sparks.pixels = pixels;
  }

  private adapt(delta: number): void {
    this.smoothed += 0.06 * (Math.min(delta, 250) - this.smoothed);
    if (!this.adaptive || document.hidden) return;
    this.slowFor = this.smoothed > SLOW_FRAME ? this.slowFor + Math.min(delta, 250) : 0;
    if (this.slowFor > SLOW_AFTER && this.level < LEVELS.length - 1) {
      this.level += 1;
      settledLevel = this.level;
      this.slowFor = 0;
      this.smoothed = 1000 / 60;
      this.resize();
    }
  }

  private readonly tick = (now: number): void => {
    this.raf = requestAnimationFrame(this.tick);
    if (!this.drawing) {
      this.last = 0; // the time away is not a slow frame
      return;
    }
    const delta = this.last ? now - this.last : 16;
    this.last = now;
    const idle = now > this.busyUntil && !this.intro && !this.pressed;
    if (idle && now - this.drawn < IDLE_FRAME) return;
    this.drawn = now;
    this.adapt(delta);
    this.uniforms.uTime.value += Math.min(delta, 100) / 1000;
    const { world, field } = this;
    if (world && field) {
      const state = this.motion.sample(now, world.width, world.height);
      this.creatures.arrange(state, world, field);
      this.trackSelection(state.id.subarray(0, state.count), state.x, state.y, world, field);
    }
    this.waves.update(this.uniforms.uTime.value);
    if (this.intro) {
      const t = Math.min(1, (now - this.intro.from) / 3200);
      const eased = 1 - Math.pow(1 - t, 3);
      this.camera.position.lerpVectors(this.intro.start, this.intro.end, eased);
      if (t >= 1) this.intro = null;
    }
    this.controls.update();
    this.renderer.info.reset();
    if (LEVELS[this.level]?.bloom) this.composer.render();
    else this.renderer.render(this.scene, this.camera);
  };

  private trackSelection(
    ids: Int32Array,
    xs: Float32Array,
    ys: Float32Array,
    world: WorldSummary,
    field: TerrainField,
  ): void {
    const { selected } = this.highlight;
    const row = selected === null ? -1 : ids.indexOf(selected);
    this.marker.visible = row >= 0;
    this.senseRing.visible = row >= 0 && this.senseRadius > 0;
    this.trail.visible = this.trailCount > 1;
    if (row < 0) return;
    const x = xs[row] ?? 0;
    const y = ys[row] ?? 0;
    const at = new THREE.Vector3(
      x - world.width / 2,
      surfaceAt(field, x, y) + 1.5,
      y - world.height / 2,
    );
    this.marker.position.copy(at);
    this.marker.scale.setScalar(9);
    this.senseRing.position.copy(at);
    this.senseRing.scale.setScalar(Math.max(1, this.senseRadius));
    this.extendTrail(at, world);
    if (this.following) {
      const shift = at.clone().sub(this.controls.target).multiplyScalar(0.09);
      this.controls.target.add(shift);
      this.camera.position.add(shift);
    }
  }

  private extendTrail(at: THREE.Vector3, world: WorldSummary): void {
    const attribute = this.trail.geometry.getAttribute('position') as THREE.BufferAttribute;
    const points = attribute.array as Float32Array;
    const n = this.trailCount;
    if (n > 0) {
      const dx = at.x - (points[(n - 1) * 3] ?? 0);
      const dz = at.z - (points[(n - 1) * 3 + 2] ?? 0);
      const moved = Math.hypot(dx, dz);
      if (moved < 2) return;
      if (moved > world.width / 2) this.trailCount = 0; // crossed a wrapped edge
    }
    if (this.trailCount === TRAIL_POINTS) {
      points.copyWithin(0, 3);
      this.trailCount -= 1;
    }
    points.set([at.x, at.y, at.z], this.trailCount * 3);
    this.trailCount += 1;
    attribute.needsUpdate = true;
    this.trail.geometry.setDrawRange(0, this.trailCount);
  }

  // -- pointer ------------------------------------------------------------
  private readonly onPointerDown = (event: PointerEvent): void => {
    this.pressed = { x: event.clientX, y: event.clientY };
  };

  private readonly onPointerUp = (event: PointerEvent): void => {
    const { pressed } = this;
    this.pressed = null;
    // A drag moves the camera; only a click selects or places.
    if (!pressed || Math.hypot(event.clientX - pressed.x, event.clientY - pressed.y) > 6) return;
    if (this.placing !== null) {
      const spot = this.groundAt(event);
      if (spot) this.options.onPlace(spot.x, spot.y);
      return;
    }
    this.options.onSelect(this.pick(event));
  };

  private readonly onPointerMove = (event: PointerEvent): void => {
    if (this.placing === null || !this.world || !this.field) return;
    const spot = this.groundAt(event);
    this.placeRing.visible = spot !== null;
    if (!spot) return;
    this.placeRing.position.set(
      spot.x - this.world.width / 2,
      surfaceAt(this.field, spot.x, spot.y) + 3,
      spot.y - this.world.height / 2,
    );
    this.placeRing.scale.setScalar(this.placing);
  };

  private toScreen(event: PointerEvent): { x: number; y: number; width: number; height: number } {
    const box = this.renderer.domElement.getBoundingClientRect();
    return {
      x: event.clientX - box.left,
      y: event.clientY - box.top,
      width: box.width,
      height: box.height,
    };
  }

  /** World coordinates under the pointer: a short march along the view ray to the surface. */
  private groundAt(event: PointerEvent): { x: number; y: number } | null {
    const { world, field } = this;
    if (!world || !field) return null;
    const at = this.toScreen(event);
    const caster = new THREE.Raycaster();
    caster.setFromCamera(
      new THREE.Vector2((at.x / at.width) * 2 - 1, 1 - (at.y / at.height) * 2),
      this.camera,
    );
    const { origin, direction } = caster.ray;
    if (direction.y >= -0.01) return null;
    let distance = -(origin.y - 60) / direction.y;
    for (let i = 0; i < 400; i++) {
      const x = origin.x + direction.x * distance + world.width / 2;
      const y = origin.z + direction.z * distance + world.height / 2;
      const above = origin.y + direction.y * distance - surfaceAt(field, x, y);
      if (above <= 0.5) {
        const inside = x >= 0 && y >= 0 && x <= world.width && y <= world.height;
        return inside ? { x, y } : null;
      }
      distance += Math.max(0.5, above * 0.6);
    }
    return null;
  }

  /** The organism drawn closest to the pointer, within a comfortable click radius. */
  private pick(event: PointerEvent): number | null {
    const { world, field } = this;
    if (!world || !field) return null;
    const at = this.toScreen(event);
    const state = this.motion.sample(performance.now(), world.width, world.height);
    const point = new THREE.Vector3();
    let best: number | null = null;
    let nearest = PICK_RADIUS;
    for (let i = 0; i < state.count; i++) {
      const x = state.x[i] ?? 0;
      const y = state.y[i] ?? 0;
      point.set(x - world.width / 2, surfaceAt(field, x, y) + 2, y - world.height / 2);
      point.project(this.camera);
      if (point.z > 1) continue;
      const distance = Math.hypot(
        ((point.x + 1) / 2) * at.width - at.x,
        ((1 - point.y) / 2) * at.height - at.y,
      );
      if (distance < nearest) {
        nearest = distance;
        best = state.id[i] ?? null;
      }
    }
    return best;
  }
}

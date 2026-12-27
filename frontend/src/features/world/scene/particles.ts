/** Food plants, and short-lived marks where births, deaths and events really happened. */
import * as THREE from 'three';

import type { Frame, LoggedEvent, WorldSummary } from '../../../types/api';
import type { SceneUniforms } from './environment';
import { hexToRgb, surfaceAt, type RGB, type TerrainField } from './field';
import { ALARM_400, EMBER_500, LUMEN_400, MIST_300, MOSS_300 } from '../../../styles/tokens';

/** Every pellet as a small glowing plant, at its exact position. */
export class Plants {
  readonly points: THREE.Points;
  private readonly geometry = new THREE.BufferGeometry();
  private capacity = 0;
  private position!: THREE.BufferAttribute;

  constructor(uniforms: SceneUniforms, color: string) {
    this.reserve(1024);
    const material = new THREE.ShaderMaterial({
      uniforms: {
        ...uniforms,
        uColor: { value: new THREE.Color(...hexToRgb(color)) },
        uPixels: { value: 900 },
      },
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      vertexShader: /* glsl */ `
        uniform float uTime, uPixels;
        varying float vPulse;
        void main() {
          float seed = fract(position.x * 0.731 + position.z * 0.377);
          vPulse = 0.75 + 0.25 * sin(uTime * 1.3 + seed * 6.283);
          vec3 p = position;
          p.y += 2.6;
          p.x += sin(uTime * 0.9 + seed * 9.0) * 0.5;
          vec4 view = modelViewMatrix * vec4(p, 1.0);
          gl_PointSize = clamp(9.0 * uPixels / -view.z, 2.5, 42.0);
          gl_Position = projectionMatrix * view;
        }
      `,
      fragmentShader: /* glsl */ `
        uniform vec3 uColor;
        uniform float uLight;
        varying float vPulse;
        void main() {
          float d = length(gl_PointCoord - 0.5) * 2.0;
          if (d > 1.0) discard;
          float core = (1.0 - smoothstep(0.1, 0.42, d));
          float halo = pow(1.0 - d, 2.2) * 0.4;
          gl_FragColor = vec4(uColor * (core * 0.85 + halo) * vPulse * mix(0.95, 0.72, uLight), 1.0);
        }
      `,
    });
    this.points = new THREE.Points(this.geometry, material);
    this.points.frustumCulled = false;
    this.points.renderOrder = 2;
  }

  set pixels(value: number) {
    const uniform = (this.points.material as THREE.ShaderMaterial).uniforms.uPixels;
    if (uniform) uniform.value = value;
  }

  private reserve(count: number): void {
    if (count <= this.capacity) return;
    this.capacity = Math.ceil(count * 1.4);
    this.geometry.dispose();
    this.position = new THREE.BufferAttribute(new Float32Array(this.capacity * 3), 3);
    this.position.setUsage(THREE.DynamicDrawUsage);
    this.geometry.setAttribute('position', this.position);
  }

  update(frame: Frame, world: WorldSummary, field: TerrainField): void {
    const { x, y } = frame.food;
    this.reserve(x.length);
    const out = this.position.array as Float32Array;
    for (let i = 0; i < x.length; i++) {
      const px = x[i] ?? 0;
      const py = y[i] ?? 0;
      out[i * 3] = px - world.width / 2;
      out[i * 3 + 1] = surfaceAt(field, px, py);
      out[i * 3 + 2] = py - world.height / 2;
    }
    this.position.needsUpdate = true;
    this.geometry.setDrawRange(0, x.length);
  }
}

const CAPACITY = 2400;
const BIRTH: RGB = hexToRgb(MOSS_300);
/** Indexed by the engine's cause codes: starvation, damage, old age, predation. */
const DEATH: RGB[] = [EMBER_500, ALARM_400, MIST_300, '#ff2f4f'].map(hexToRgb);

/** Sparks in a ring buffer. Their whole flight is computed on the GPU from a start time. */
export class Sparks {
  readonly points: THREE.Points;
  private readonly origin = new THREE.BufferAttribute(new Float32Array(CAPACITY * 3), 3);
  private readonly velocity = new THREE.BufferAttribute(new Float32Array(CAPACITY * 3), 3);
  private readonly color = new THREE.BufferAttribute(new Float32Array(CAPACITY * 3), 3);
  private readonly life = new THREE.BufferAttribute(new Float32Array(CAPACITY * 2).fill(-99), 2);
  private next = 0;

  constructor(uniforms: SceneUniforms) {
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', this.origin);
    geometry.setAttribute('velocity', this.velocity);
    geometry.setAttribute('tint', this.color);
    geometry.setAttribute('life', this.life);
    this.points = new THREE.Points(
      geometry,
      new THREE.ShaderMaterial({
        uniforms: { ...uniforms, uPixels: { value: 900 } },
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        vertexShader: /* glsl */ `
          uniform float uTime, uPixels;
          attribute vec3 velocity, tint;
          attribute vec2 life; // start time, duration
          varying vec3 vTint;
          varying float vFade;
          void main() {
            float age = uTime - life.x;
            float k = clamp(age / max(life.y, 0.001), 0.0, 1.0);
            vFade = (age < 0.0 || age > life.y) ? 0.0 : (1.0 - k) * (1.0 - k);
            vTint = tint;
            vec3 p = position + velocity * (1.0 - exp(-2.2 * age)) / 2.2;
            vec4 view = modelViewMatrix * vec4(p, 1.0);
            gl_PointSize = vFade > 0.0 ? clamp(5.0 * uPixels / -view.z, 1.5, 18.0) : 0.0;
            gl_Position = vFade > 0.0 ? projectionMatrix * view : vec4(2.0, 2.0, 2.0, 1.0);
          }
        `,
        fragmentShader: /* glsl */ `
          varying vec3 vTint;
          varying float vFade;
          void main() {
            float d = length(gl_PointCoord - 0.5) * 2.0;
            if (d > 1.0) discard;
            gl_FragColor = vec4(vTint * pow(1.0 - d, 1.5) * vFade * 1.4, 1.0);
          }
        `,
      }),
    );
    this.points.frustumCulled = false;
    this.points.renderOrder = 5;
  }

  set pixels(value: number) {
    const uniform = (this.points.material as THREE.ShaderMaterial).uniforms.uPixels;
    if (uniform) uniform.value = value;
  }

  emit(
    x: number,
    y: number,
    z: number,
    tint: RGB,
    count: number,
    force: number,
    now: number,
  ): void {
    for (let k = 0; k < count; k++) {
      const i = this.next;
      this.next = (this.next + 1) % CAPACITY;
      const angle = (k / count) * Math.PI * 2 + i;
      const lift = 0.35 + 0.65 * ((i * 0.618) % 1);
      const push = force * (0.4 + 0.6 * ((i * 0.377) % 1));
      this.origin.setXYZ(i, x, y, z);
      this.velocity.setXYZ(i, Math.cos(angle) * push, lift * force, Math.sin(angle) * push);
      this.color.setXYZ(i, ...tint);
      this.life.setXY(i, now, 0.7 + 0.9 * lift);
    }
    for (const attribute of [this.origin, this.velocity, this.color, this.life]) {
      attribute.needsUpdate = true;
    }
  }

  mark(frame: Frame, world: WorldSummary, field: TerrainField, now: number): void {
    const at = (x: number, y: number): [number, number, number] => [
      x - world.width / 2,
      surfaceAt(field, x, y) + 3,
      y - world.height / 2,
    ];
    for (const [x, y] of frame.births_at) this.emit(...at(x, y), BIRTH, 5, 16, now);
    for (const [x, y, cause] of frame.deaths_at) {
      this.emit(
        ...at(x, y),
        DEATH[cause] ?? BIRTH,
        cause === 3 ? 10 : 6,
        cause === 3 ? 30 : 13,
        now,
      );
    }
  }
}

interface Wave {
  mesh: THREE.Mesh<THREE.BufferGeometry, THREE.ShaderMaterial>;
  started: number;
  duration: number;
}

/** Expanding shock rings and light columns for impacts and arrivals. */
export class Shockwaves {
  readonly group = new THREE.Group();
  private waves: Wave[] = [];

  constructor(private readonly uniforms: SceneUniforms) {}

  start(event: LoggedEvent, world: WorldSummary, field: TerrainField, now: number): void {
    const meteor = event.kind === 'meteor';
    const material = new THREE.ShaderMaterial({
      uniforms: {
        uLight: this.uniforms.uLight,
        uAge: { value: 0 },
        uTint: { value: new THREE.Color(meteor ? '#ff7a3d' : LUMEN_400) },
      },
      transparent: true,
      depthWrite: false,
      depthTest: false,
      side: THREE.DoubleSide,
      blending: THREE.AdditiveBlending,
      vertexShader: /* glsl */ `
        varying vec2 vPlane;
        void main() {
          vPlane = position.xz;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: /* glsl */ `
        uniform float uAge;
        uniform vec3 uTint;
        varying vec2 vPlane;
        void main() {
          float d = length(vPlane);
          float front = 1.0 - pow(1.0 - uAge, 3.0);
          float ring = exp(-pow((d - front) * 16.0, 2.0));
          float flash = exp(-d * 5.0) * pow(1.0 - uAge, 5.0) * 2.4;
          float edge = (1.0 - smoothstep(0.9, 1.0, d));
          gl_FragColor = vec4(uTint * (ring * (1.0 - uAge) * 1.5 + flash) * edge, 1.0);
        }
      `,
    });
    const plane = new THREE.PlaneGeometry(2, 2);
    plane.rotateX(-Math.PI / 2);
    const mesh = new THREE.Mesh(plane, material);
    mesh.position.set(
      event.x - world.width / 2,
      surfaceAt(field, event.x, event.y) + 4,
      event.y - world.height / 2,
    );
    mesh.scale.set(event.radius, 1, event.radius);
    mesh.renderOrder = 6;
    this.group.add(mesh);
    this.waves.push({ mesh, started: now, duration: meteor ? 2.6 : 1.8 });
  }

  update(now: number): void {
    this.waves = this.waves.filter((wave) => {
      const age = (now - wave.started) / wave.duration;
      if (age >= 1) {
        this.group.remove(wave.mesh);
        wave.mesh.geometry.dispose();
        wave.mesh.material.dispose();
        return false;
      }
      const uniform = wave.mesh.material.uniforms.uAge;
      if (uniform) uniform.value = age;
      return true;
    });
  }
}

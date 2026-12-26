/**
 * Organisms as one instanced draw call.
 *
 * Every body is shaped by its owner's genes, never by a random variation: length and
 * slenderness follow `max_speed`, overall scale follows `size`, and the pointed head and dorsal
 * crest grow with `carnivory`. The swimming wave runs at the organism's real speed and stops
 * when it stands still. Brightness follows energy; a low-health body flickers.
 */
import * as THREE from 'three';

import type { Frame, WorldSummary } from '../../../types/api';
import type { RGB } from './field';
import { surfaceAt, type TerrainField } from './field';
import type { SceneUniforms } from './environment';
import { FOG_GLSL, SUN_GLSL } from './environment';
import type { MotionState } from './motion';

const RINGS = 14;
const SIDES = 9;
export const BODY_SCALE = 4.2; // drawn half-length of a size-1 body (its contact radius is 3 u)

/** A tube along x from tail (t = 0) to head (t = 1); the shader gives it its profile. */
function bodyGeometry(): THREE.InstancedBufferGeometry {
  const position: number[] = [];
  const index: number[] = [];
  for (let i = 0; i <= RINGS; i++) {
    for (let j = 0; j < SIDES; j++) {
      const angle = (j / SIDES) * Math.PI * 2;
      position.push(i / RINGS, Math.sin(angle), Math.cos(angle));
    }
  }
  for (let i = 0; i < RINGS; i++) {
    for (let j = 0; j < SIDES; j++) {
      const a = i * SIDES + j;
      const b = i * SIDES + ((j + 1) % SIDES);
      index.push(a, a + SIDES, b, b, a + SIDES, b + SIDES);
    }
  }
  const geometry = new THREE.InstancedBufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(position, 3));
  geometry.setIndex(index);
  return geometry;
}

const PER_INSTANCE = /* glsl */ `
  attribute vec4 iPlace;  // x, y, z, heading
  attribute vec4 iBody;   // size, speed, swiftness 0..1, diet 0..1
  attribute vec4 iState;  // energy, health, phase, emphasis
  attribute vec3 iColor;
`;

function bodyMaterial(uniforms: SceneUniforms): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    uniforms,
    vertexShader: /* glsl */ `
      uniform float uTime;
      ${PER_INSTANCE}
      varying vec3 vColor;
      varying vec3 vNormal;
      varying vec3 vToCamera;
      varying float vAlong;
      varying float vTop;
      varying vec4 vState;

      float profile(float t, float diet) {
        float grazer = pow(max(0.0, sin(3.14159 * pow(t, 0.62))), 0.8) * 0.46;
        float hunter = (smoothstep(0.0, 0.62, t) * (1.0 - pow(max(t - 0.55, 0.0) / 0.45, 1.5))) * 0.44;
        return max(mix(grazer, hunter, diet), 0.03 * step(0.001, t) * step(t, 0.999));
      }

      void main() {
        float t = position.x;
        float swift = iBody.z, diet = iBody.w;
        float scale = iBody.x * ${BODY_SCALE.toFixed(1)};
        float halfLength = mix(1.0, 1.55, swift);
        float r = profile(t, diet) * mix(1.0, 0.78, swift);

        vec3 p = vec3((t * 2.0 - 1.0) * halfLength, position.y * r * 0.82, position.z * r);
        // Hunters carry a crest: the upper side of the back rises into a fin.
        float back = smoothstep(0.55, 1.0, position.y) * smoothstep(0.1, 0.45, t) * (1.0 - smoothstep(0.5, 0.85, t));
        p.y += back * diet * 0.42;
        // A flat tail fluke, wider on fast bodies.
        float fluke = 1.0 - smoothstep(0.0, 0.2, t);
        p.z += position.z * fluke * mix(0.22, 0.38, swift);

        float beat = uTime * (5.0 + 3.0 * iBody.y) + iState.z;
        float wave = sin(beat + t * 4.6) * (1.0 - t) * (1.0 - t);
        float swing = wave * 0.36 * clamp(iBody.y * 0.7, 0.0, 1.0);
        p.z += swing;

        vec3 n = normalize(vec3(0.0, position.y, position.z) + vec3((t - 0.45) * 0.9, 0.0, 0.0));
        float c = cos(iPlace.w), s = sin(iPlace.w);
        mat3 turn = mat3(c, 0.0, s, 0.0, 1.0, 0.0, -s, 0.0, c);
        vec3 world = iPlace.xyz + turn * p * scale;
        world.y += scale * 0.42;

        vColor = iColor;
        vNormal = turn * n;
        vToCamera = cameraPosition - world;
        vAlong = t;
        vTop = position.y;
        vState = iState;
        gl_Position = projectionMatrix * viewMatrix * vec4(world, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uTime, uLight;
      varying vec3 vColor, vNormal, vToCamera;
      varying float vAlong, vTop;
      varying vec4 vState;
      ${FOG_GLSL}
      ${SUN_GLSL}
      void main() {
        vec3 n = normalize(vNormal);
        vec3 view = normalize(vToCamera);
        float rim = pow(1.0 - clamp(dot(n, view), 0.0, 1.0), 2.2);
        float energy = vState.x;
        float flicker = mix(0.55 + 0.45 * sin(uTime * 17.0 + vState.z), 1.0, smoothstep(0.1, 0.55, vState.y));

        float lambert = clamp(dot(n, sunDirection(uLight)), 0.0, 1.0);
        float lit = mix(0.24, 0.3 + 0.6 * lambert, uLight);
        // Light travels along the body from head to tail like a pulse; it is brighter when fed.
        float pulse = smoothstep(0.75, 1.0, sin(vAlong * 9.0 + uTime * 2.6 + vState.z));
        float spine = smoothstep(0.35, 1.0, vTop);
        vec3 color = vColor * lit;
        color += vColor * (rim * 0.9 + spine * (0.28 + 0.5 * pulse)) * (0.25 + 0.85 * energy);
        color += vec3(1.0) * smoothstep(0.9, 0.97, vAlong) * 0.22;
        color *= flicker * vState.w;
        gl_FragColor = vec4(withFog(color, length(vToCamera)), 1.0);
      }
    `,
  });
}

/** The pool of light an organism casts on the ground: it stays visible from far away. */
function glowMaterial(uniforms: SceneUniforms): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    uniforms,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    vertexShader: /* glsl */ `
      ${PER_INSTANCE}
      varying vec2 vUv;
      varying vec3 vColor;
      varying float vPower;
      void main() {
        vUv = position.xz;
        vColor = iColor;
        vPower = (0.25 + 0.75 * iState.x) * iState.w;
        vec3 world = iPlace.xyz + vec3(position.x, 0.0, position.z) * iBody.x * 13.0;
        world.y += 1.2;
        gl_Position = projectionMatrix * viewMatrix * vec4(world, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uLight;
      varying vec2 vUv;
      varying vec3 vColor;
      varying float vPower;
      void main() {
        float d = length(vUv);
        float glow = pow(max(0.0, 1.0 - d), 2.4);
        gl_FragColor = vec4(vColor * glow * vPower * mix(0.62, 0.24, uLight), 1.0);
      }
    `,
  });
}

export interface Highlight {
  selected: number | null;
  species: number | null;
}

export class Creatures {
  readonly group = new THREE.Group();
  private capacity = 0;
  private place!: THREE.InstancedBufferAttribute;
  private body!: THREE.InstancedBufferAttribute;
  private state!: THREE.InstancedBufferAttribute;
  private color!: THREE.InstancedBufferAttribute;
  private readonly bodies: THREE.InstancedBufferGeometry;
  private readonly glows: THREE.InstancedBufferGeometry;

  constructor(uniforms: SceneUniforms) {
    this.bodies = bodyGeometry();
    this.glows = new THREE.InstancedBufferGeometry();
    this.glows.setAttribute(
      'position',
      new THREE.Float32BufferAttribute([-1, 0, -1, -1, 0, 1, 1, 0, -1, 1, 0, 1], 3),
    );
    this.glows.setIndex([0, 1, 2, 2, 1, 3]);
    this.reserve(512);
    const glow = new THREE.Mesh(this.glows, glowMaterial(uniforms));
    const body = new THREE.Mesh(this.bodies, bodyMaterial(uniforms));
    glow.renderOrder = 2;
    body.renderOrder = 3;
    glow.frustumCulled = body.frustumCulled = false;
    this.group.add(glow, body);
  }

  private reserve(count: number): void {
    if (count <= this.capacity) return;
    this.capacity = Math.ceil(count * 1.4);
    const make = (size: number) => {
      const attribute = new THREE.InstancedBufferAttribute(
        new Float32Array(this.capacity * size),
        size,
      );
      attribute.setUsage(THREE.DynamicDrawUsage);
      return attribute;
    };
    this.place = make(4);
    this.body = make(4);
    this.state = make(4);
    this.color = make(3);
    for (const geometry of [this.bodies, this.glows]) {
      geometry.dispose(); // drop the GPU copies of the smaller buffers
      geometry.setAttribute('iPlace', this.place);
      geometry.setAttribute('iBody', this.body);
      geometry.setAttribute('iState', this.state);
      geometry.setAttribute('iColor', this.color);
    }
  }

  /** Move every body. Runs on each rendered frame. */
  arrange(motion: MotionState, world: WorldSummary, field: TerrainField): void {
    this.reserve(motion.count);
    const out = this.place.array as Float32Array;
    for (let i = 0; i < motion.count; i++) {
      const x = motion.x[i] ?? 0;
      const y = motion.y[i] ?? 0;
      out[i * 4] = x - world.width / 2;
      out[i * 4 + 1] = surfaceAt(field, x, y);
      out[i * 4 + 2] = y - world.height / 2;
      out[i * 4 + 3] = motion.heading[i] ?? 0;
    }
    this.place.needsUpdate = true;
    this.bodies.instanceCount = this.glows.instanceCount = motion.count;
  }

  /** Update shapes and colours. Runs once per received frame. */
  dress(frame: Frame, colorOf: (row: number) => RGB, highlight: Highlight): void {
    const o = frame.organisms;
    const n = o.id.length;
    this.reserve(n);
    const body = this.body.array as Float32Array;
    const state = this.state.array as Float32Array;
    const color = this.color.array as Float32Array;
    for (let i = 0; i < n; i++) {
      const id = o.id[i] ?? 0;
      body[i * 4] = o.size[i] ?? 1;
      body[i * 4 + 1] = o.speed[i] ?? 0;
      body[i * 4 + 2] = ((o.swift[i] ?? 2) - 0.5) / 3.5;
      body[i * 4 + 3] = o.diet[i] ?? 0;
      state[i * 4] = o.energy[i] ?? 0;
      state[i * 4 + 1] = o.health[i] ?? 1;
      state[i * 4 + 2] = (id * 2.399963) % (Math.PI * 2);
      const dimmed = highlight.species !== null && o.species[i] !== highlight.species;
      state[i * 4 + 3] = id === highlight.selected ? 1.7 : dimmed ? 0.12 : 1;
      color.set(colorOf(i), i * 3);
    }
    this.body.needsUpdate = this.state.needsUpdate = this.color.needsUpdate = true;
  }
}

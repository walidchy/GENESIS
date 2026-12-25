/** The land: terrain relief with contour lines, water, the sides of the slab, and rocks. */
import * as THREE from 'three';

import type { WorldSummary } from '../../../types/api';
import { surfaceAt, type TerrainField } from './field';

/** Conditions shared by every material in the scene. All of them come from the frame. */
export interface SceneUniforms {
  [name: string]: THREE.IUniform;
  uTime: THREE.IUniform<number>;
  uLight: THREE.IUniform<number>; // 0 night .. 1 day
  uWarmth: THREE.IUniform<number>; // degrees above (+) or below (−) normal, / 25
  uGrowth: THREE.IUniform<number>; // food regrowth multiplier
  uFog: THREE.IUniform<THREE.Color>;
  uFogRange: THREE.IUniform<THREE.Vector2>;
}

export function createUniforms(): SceneUniforms {
  return {
    uTime: { value: 0 },
    uLight: { value: 1 },
    uWarmth: { value: 0 },
    uGrowth: { value: 1 },
    uFog: { value: new THREE.Color('#04070c') },
    uFogRange: { value: new THREE.Vector2(1500, 4200) },
  };
}

export const FOG_GLSL = /* glsl */ `
  uniform vec3 uFog;
  uniform vec2 uFogRange;
  vec3 withFog(vec3 color, float distance) {
    return mix(color, uFog, smoothstep(uFogRange.x, uFogRange.y, distance));
  }
`;

const NOISE_GLSL = /* glsl */ `
  float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x),
               mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
  }
`;

function terrainGeometry(world: WorldSummary, field: TerrainField): THREE.BufferGeometry {
  const { nx, ny } = field;
  const position = new Float32Array(nx * ny * 3);
  const normal = new Float32Array(nx * ny * 3);
  const h = (i: number, j: number) =>
    field.height[Math.min(ny - 1, Math.max(0, j)) * nx + Math.min(nx - 1, Math.max(0, i))] ?? 0;
  for (let j = 0; j < ny; j++) {
    for (let i = 0; i < nx; i++) {
      const at = (j * nx + i) * 3;
      position[at] = i * field.stepX - world.width / 2;
      position[at + 1] = h(i, j);
      position[at + 2] = j * field.stepY - world.height / 2;
      const dx = (h(i + 1, j) - h(i - 1, j)) / (2 * field.stepX);
      const dz = (h(i, j + 1) - h(i, j - 1)) / (2 * field.stepY);
      const length = Math.hypot(dx, 1, dz);
      normal[at] = -dx / length;
      normal[at + 1] = 1 / length;
      normal[at + 2] = -dz / length;
    }
  }
  const index = new Uint32Array((nx - 1) * (ny - 1) * 6);
  let k = 0;
  for (let j = 0; j < ny - 1; j++) {
    for (let i = 0; i < nx - 1; i++) {
      const a = j * nx + i;
      index.set([a, a + nx, a + 1, a + 1, a + nx, a + nx + 1], k);
      k += 6;
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(position, 3));
  geometry.setAttribute('normal', new THREE.BufferAttribute(normal, 3));
  geometry.setAttribute('tone', new THREE.BufferAttribute(field.color, 3));
  geometry.setAttribute('heat', new THREE.BufferAttribute(field.heat, 1));
  geometry.setIndex(new THREE.BufferAttribute(index, 1));
  return geometry;
}

function terrainMaterial(uniforms: SceneUniforms, waterHeight: number): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    uniforms: { ...uniforms, uWater: { value: waterHeight } },
    vertexShader: /* glsl */ `
      attribute vec3 tone;
      attribute float heat;
      varying vec3 vTone;
      varying vec3 vNormal;
      varying vec3 vWorld;
      varying float vHeat;
      varying float vDistance;
      void main() {
        vTone = tone;
        vNormal = normal;
        vWorld = position;
        vHeat = heat;
        vec4 view = modelViewMatrix * vec4(position, 1.0);
        vDistance = length(view.xyz);
        gl_Position = projectionMatrix * view;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uTime, uLight, uWarmth, uGrowth, uWater;
      varying vec3 vTone, vNormal, vWorld;
      varying float vHeat, vDistance;
      ${FOG_GLSL}
      ${NOISE_GLSL}
      void main() {
        vec3 n = normalize(vNormal);
        float grain = noise(vWorld.xz * 0.09) * 0.6 + noise(vWorld.xz * 0.35) * 0.4;
        float grey = dot(vTone, vec3(0.3, 0.55, 0.15));

        // Food regrowth shows in the ground: drought bleaches it, a bloom deepens it.
        vec3 tone = mix(vTone, vec3(grey) * vec3(1.25, 1.02, 0.7), clamp(1.0 - uGrowth, 0.0, 1.0) * 0.75);
        tone = mix(tone, tone * vec3(0.8, 1.35, 0.85), clamp(uGrowth - 1.0, 0.0, 1.0) * 0.6);
        tone = mix(tone, tone * vec3(1.35, 0.92, 0.68), clamp(uWarmth, 0.0, 1.0) * 0.7);
        tone = mix(tone, vec3(0.66, 0.79, 0.88) * (0.45 + 0.6 * grey), clamp(-uWarmth, 0.0, 1.0) * 0.6);

        vec3 sun = normalize(vec3(-0.55, 0.32 + 0.6 * uLight, -0.4));
        float lambert = clamp(dot(n, sun), 0.0, 1.0);
        vec3 daylight = tone * (0.2 + 0.86 * lambert) * vec3(1.0, 0.98, 0.93);
        vec3 moonlight = tone * vec3(0.32, 0.5, 0.8) * (0.09 + 0.16 * clamp(n.y, 0.0, 1.0));
        vec3 color = mix(moonlight, daylight, uLight) * (0.82 + 0.36 * grain);

        // Contour lines every 11 height units, one screen pixel wide at any zoom.
        float level = vWorld.y / 11.0;
        float width = fwidth(level);
        float line = 1.0 - smoothstep(0.0, 1.4, abs(fract(level - 0.5) - 0.5) / max(width, 1e-4));
        line *= 1.0 - smoothstep(0.25, 0.7, width);
        color += vec3(0.31, 0.91, 0.85) * line * mix(0.17, 0.05, uLight);

        // A glowing shoreline where the ground meets the water.
        float shore = exp(-abs(vWorld.y - uWater) * 0.55);
        color += vec3(0.16, 0.75, 0.78) * shore * mix(0.34, 0.12, uLight);

        // Only living things and embers may glow, so bright ground stays below the bloom limit.
        vec3 over = max(color - 0.5, 0.0);
        color = min(color, 0.5) + 0.2 * (1.0 - exp(-over / 0.2));

        // Volcanic ground: embers breathing through the cracks.
        float crack = pow(max(0.0, 1.0 - abs(noise(vWorld.xz * 0.075 + uTime * 0.04) * 2.0 - 1.0)), 7.0);
        color = mix(color, color * 0.35, vHeat * 0.7);
        color += vec3(1.0, 0.33, 0.08) * vHeat * vHeat * (crack * 1.5 + 0.07);

        gl_FragColor = vec4(withFog(color, vDistance), 1.0);
      }
    `,
  });
}

/** The cut sides of the slab, fading into the dark below the world. */
function skirt(world: WorldSummary, field: TerrainField, uniforms: SceneUniforms): THREE.Mesh {
  const { nx, ny } = field;
  const rim: [number, number, number][] = [];
  const at = (i: number, j: number) => {
    rim.push([
      i * field.stepX - world.width / 2,
      field.height[j * nx + i] ?? 0,
      j * field.stepY - world.height / 2,
    ]);
  };
  for (let i = 0; i < nx; i++) at(i, 0);
  for (let j = 1; j < ny; j++) at(nx - 1, j);
  for (let i = nx - 2; i >= 0; i--) at(i, ny - 1);
  for (let j = ny - 2; j >= 0; j--) at(0, j);
  const position = new Float32Array(rim.length * 6);
  const depth = new Float32Array(rim.length * 2);
  const index: number[] = [];
  rim.forEach(([x, y, z], k) => {
    position.set([x, y, z, x, -190, z], k * 6);
    depth[k * 2 + 1] = 1;
    if (k > 0) index.push(k * 2 - 2, k * 2, k * 2 - 1, k * 2 - 1, k * 2, k * 2 + 1);
  });
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(position, 3));
  geometry.setAttribute('depth', new THREE.BufferAttribute(depth, 1));
  geometry.setIndex(index);
  const material = new THREE.ShaderMaterial({
    uniforms,
    side: THREE.DoubleSide,
    transparent: true,
    vertexShader: /* glsl */ `
      attribute float depth;
      varying float vDepth;
      varying float vHeight;
      void main() {
        vDepth = depth;
        vHeight = position.y;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uLight;
      varying float vDepth;
      varying float vHeight;
      void main() {
        float strata = 0.5 + 0.5 * sin(vHeight * 0.42 + sin(vHeight * 0.11) * 3.0);
        vec3 color = mix(vec3(0.05, 0.1, 0.14), vec3(0.09, 0.15, 0.18), strata);
        color += vec3(0.2, 0.75, 0.72) * (1.0 - smoothstep(0.0, 0.03, vDepth)) * 0.6;
        gl_FragColor = vec4(color * (0.55 + 0.35 * uLight), pow(clamp(1.0 - vDepth, 0.0, 1.0), 1.6));
      }
    `,
  });
  return new THREE.Mesh(geometry, material);
}

function water(world: WorldSummary, field: TerrainField, uniforms: SceneUniforms): THREE.Mesh {
  const geometry = new THREE.PlaneGeometry(world.width, world.height);
  geometry.rotateX(-Math.PI / 2);
  const material = new THREE.ShaderMaterial({
    uniforms,
    transparent: true,
    depthWrite: false,
    vertexShader: /* glsl */ `
      varying vec3 vWorld;
      varying vec3 vToCamera;
      void main() {
        vec4 world = modelMatrix * vec4(position, 1.0);
        vWorld = world.xyz;
        vToCamera = cameraPosition - world.xyz;
        gl_Position = projectionMatrix * viewMatrix * world;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uTime, uLight;
      varying vec3 vWorld;
      varying vec3 vToCamera;
      ${FOG_GLSL}
      ${NOISE_GLSL}
      void main() {
        vec2 p = vWorld.xz * 0.045;
        float ripple = noise(p + uTime * 0.12) + noise(p * 2.3 - uTime * 0.17) * 0.5;
        float slope = (ripple - 0.75) * 0.5;
        vec3 view = normalize(vToCamera);
        float fresnel = pow(1.0 - clamp(view.y + slope * 0.4, 0.0, 1.0), 3.0);
        vec3 deep = mix(vec3(0.012, 0.055, 0.09), vec3(0.05, 0.2, 0.25), uLight);
        vec3 sky = mix(vec3(0.05, 0.13, 0.2), vec3(0.34, 0.55, 0.6), uLight);
        vec3 color = mix(deep, sky, fresnel * 0.8);
        color += vec3(0.4, 0.95, 0.9) * smoothstep(1.16, 1.36, ripple) * mix(0.3, 0.16, uLight);
        gl_FragColor = vec4(withFog(color, length(vToCamera)), 0.8);
      }
    `,
  });
  const mesh = new THREE.Mesh(geometry, material);
  mesh.position.y = field.waterHeight;
  return mesh;
}

/** Rocks stand exactly where the engine blocks movement, with the engine's radius. */
function rocks(world: WorldSummary, field: TerrainField, uniforms: SceneUniforms): THREE.Mesh {
  const base = new THREE.IcosahedronGeometry(1, 3);
  const position = base.getAttribute('position');
  const v = new THREE.Vector3();
  for (let i = 0; i < position.count; i++) {
    v.fromBufferAttribute(position, i);
    // The same displacement for coincident corners, so the facets stay closed.
    const bump =
      0.09 * Math.sin(v.x * 5.1 + v.y * 3.3) + 0.07 * Math.sin(v.z * 6.7 - v.x * 2.9 + 1.7);
    v.multiplyScalar(1 + bump - 0.09);
    position.setXYZ(i, v.x, v.y, v.z);
  }
  base.computeVertexNormals();
  const material = new THREE.ShaderMaterial({
    uniforms,
    vertexShader: /* glsl */ `
      varying vec3 vNormal;
      varying vec3 vView;
      varying float vUp;
      void main() {
        vec4 world = instanceMatrix * vec4(position, 1.0);
        vNormal = normalize(mat3(instanceMatrix) * normal);
        vUp = position.y;
        vec4 view = modelViewMatrix * world;
        vView = -(vec4(view.xyz, 0.0) * viewMatrix).xyz;
        gl_Position = projectionMatrix * view;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uLight;
      varying vec3 vNormal;
      varying vec3 vView;
      varying float vUp;
      ${FOG_GLSL}
      void main() {
        vec3 n = normalize(vNormal);
        vec3 sun = normalize(vec3(-0.55, 0.32 + 0.6 * uLight, -0.4));
        float light = mix(0.05, 0.1 + 0.42 * clamp(dot(n, sun), 0.0, 1.0), uLight);
        float rim = pow(1.0 - clamp(dot(n, normalize(vView)), 0.0, 1.0), 3.0);
        vec3 color = vec3(0.36, 0.43, 0.5) * light * (0.6 + 0.5 * vUp);
        color += vec3(0.2, 0.62, 0.66) * rim * mix(0.4, 0.16, uLight);
        gl_FragColor = vec4(withFog(color, length(vView)), 1.0);
      }
    `,
  });
  const mesh = new THREE.InstancedMesh(base, material, Math.max(1, world.obstacles.length));
  mesh.count = world.obstacles.length;
  mesh.frustumCulled = false;
  const matrix = new THREE.Matrix4();
  const turn = new THREE.Quaternion();
  const up = new THREE.Vector3(0, 1, 0);
  world.obstacles.forEach((rock, i) => {
    turn.setFromAxisAngle(up, rock.x * 0.7 + rock.y);
    matrix.compose(
      new THREE.Vector3(
        rock.x - world.width / 2,
        surfaceAt(field, rock.x, rock.y) - rock.r * 0.18,
        rock.y - world.height / 2,
      ),
      turn,
      new THREE.Vector3(rock.r, rock.r * 0.72, rock.r),
    );
    mesh.setMatrixAt(i, matrix);
  });
  return mesh;
}

function stars(uniforms: SceneUniforms): THREE.Points {
  const count = 900;
  const position = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    // A golden-angle spiral covers the sphere evenly without random numbers.
    const y = 1 - (2 * (i + 0.5)) / count;
    const r = Math.sqrt(1 - y * y);
    const angle = i * 2.399963;
    const jitter = 1 + 0.08 * Math.sin(i * 12.9898);
    position.set(
      [Math.cos(angle) * r * 5200 * jitter, y * 5200, Math.sin(angle) * r * 5200],
      i * 3,
    );
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(position, 3));
  const material = new THREE.ShaderMaterial({
    uniforms,
    transparent: true,
    depthWrite: false,
    vertexShader: /* glsl */ `
      varying float vSeed;
      void main() {
        vSeed = fract(position.x * 0.013 + position.z * 0.017);
        gl_PointSize = 1.0 + 1.6 * vSeed;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uTime, uLight;
      varying float vSeed;
      void main() {
        float twinkle = 0.7 + 0.3 * sin(uTime * (0.4 + vSeed) + vSeed * 40.0);
        gl_FragColor = vec4(vec3(0.7, 0.85, 1.0), twinkle * (0.2 + 0.6 * vSeed) * mix(0.9, 0.25, uLight));
      }
    `,
  });
  const points = new THREE.Points(geometry, material);
  points.frustumCulled = false;
  return points;
}

export function buildEnvironment(
  world: WorldSummary,
  field: TerrainField,
  uniforms: SceneUniforms,
): THREE.Group {
  const group = new THREE.Group();
  const ground = new THREE.Mesh(
    terrainGeometry(world, field),
    terrainMaterial(uniforms, field.waterHeight),
  );
  const sea = water(world, field, uniforms);
  sea.renderOrder = 1;
  group.add(
    stars(uniforms),
    skirt(world, field, uniforms),
    ground,
    rocks(world, field, uniforms),
    sea,
  );
  return group;
}

/** Free every GPU resource below an object. */
export function disposeTree(root: THREE.Object3D): void {
  root.traverse((object) => {
    if (object instanceof THREE.Mesh || object instanceof THREE.Points) {
      (object.geometry as THREE.BufferGeometry).dispose();
      const material = object.material as THREE.Material | THREE.Material[];
      (Array.isArray(material) ? material : [material]).forEach((m) => m.dispose());
      if (object instanceof THREE.InstancedMesh) object.dispose();
    }
  });
}

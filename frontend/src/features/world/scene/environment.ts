/**
 * The land and what stands around it: terrain relief with contour lines, rocks, the cliff the
 * island ends in, the water, and the sky.
 *
 * The simulated world is the island. The sea that runs from its shore to the horizon and the
 * sky above are scenery: nothing lives or grows out there, and a line along the shore marks
 * where the simulation ends. Their colours are not decoration, though. They follow the light
 * and the temperature of the world, as the frame reports them.
 */
import * as THREE from 'three';

import type { WorldSummary } from '../../../types/api';
import { surfaceAt, type TerrainField } from './field';
import { skyTones } from './sky';

/** How far the sea reaches, in world sizes. The distance has faded into the haze before that. */
const SEA_REACH = 16;

/** Conditions shared by every material in the scene. All of them come from the frame. */
export interface SceneUniforms {
  [name: string]: THREE.IUniform;
  uTime: THREE.IUniform<number>;
  uLight: THREE.IUniform<number>; // 0 night .. 1 day
  uWarmth: THREE.IUniform<number>; // degrees above (+) or below (−) normal, / 25
  uGrowth: THREE.IUniform<number>; // food regrowth multiplier
  uFog: THREE.IUniform<THREE.Color>; // the horizon: what the distance fades into
  uSky: THREE.IUniform<THREE.Color>; // straight overhead
  uFogRange: THREE.IUniform<THREE.Vector2>;
}

export function createUniforms(): SceneUniforms {
  const uniforms: SceneUniforms = {
    uTime: { value: 0 },
    uLight: { value: 1 },
    uWarmth: { value: 0 },
    uGrowth: { value: 1 },
    uFog: { value: new THREE.Color() },
    uSky: { value: new THREE.Color() },
    uFogRange: { value: new THREE.Vector2(1500, 4200) },
  };
  lightSky(uniforms);
  return uniforms;
}

/** Give the horizon and the sky the colours of the light and warmth the uniforms now hold. */
export function lightSky(uniforms: SceneUniforms): void {
  const { haze, zenith } = skyTones(uniforms.uLight.value, uniforms.uWarmth.value);
  uniforms.uFog.value.setRGB(haze[0], haze[1], haze[2]);
  uniforms.uSky.value.setRGB(zenith[0], zenith[1], zenith[2]);
}

export const FOG_GLSL = /* glsl */ `
  uniform vec3 uFog;
  uniform vec2 uFogRange;
  vec3 withFog(vec3 color, float distance) {
    return mix(color, uFog, smoothstep(uFogRange.x, uFogRange.y, distance));
  }
`;

/** Where the light comes from. One direction for the ground, the bodies and the sky. */
export const SUN_GLSL = /* glsl */ `
  vec3 sunDirection(float light) {
    return normalize(vec3(-0.55, 0.32 + 0.6 * light, -0.4));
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
      ${SUN_GLSL}
      void main() {
        vec3 n = normalize(vNormal);
        float grain = noise(vWorld.xz * 0.09) * 0.6 + noise(vWorld.xz * 0.35) * 0.4;
        float grey = dot(vTone, vec3(0.3, 0.55, 0.15));

        // Food regrowth shows in the ground: drought bleaches it, a bloom deepens it.
        vec3 tone = mix(vTone, vec3(grey) * vec3(1.25, 1.02, 0.7), clamp(1.0 - uGrowth, 0.0, 1.0) * 0.75);
        tone = mix(tone, tone * vec3(0.8, 1.35, 0.85), clamp(uGrowth - 1.0, 0.0, 1.0) * 0.6);
        tone = mix(tone, tone * vec3(1.35, 0.92, 0.68), clamp(uWarmth, 0.0, 1.0) * 0.7);
        tone = mix(tone, vec3(0.66, 0.79, 0.88) * (0.45 + 0.6 * grey), clamp(-uWarmth, 0.0, 1.0) * 0.6);

        float lambert = clamp(dot(n, sunDirection(uLight)), 0.0, 1.0);
        vec3 daylight = tone * (0.2 + 0.86 * lambert) * vec3(1.0, 0.98, 0.93);
        // Night is blue and flat, and still bright enough to read the ground by.
        vec3 moonlight = tone * vec3(0.4, 0.6, 0.92) * (0.24 + 0.3 * clamp(n.y, 0.0, 1.0));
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

/** The cliff the island ends in, going down under the sea. */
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

/**
 * One sheet of water for the lakes of the island and the sea around it, so that a lake at the
 * shore runs into the sea without a seam.
 */
function water(world: WorldSummary, field: TerrainField, uniforms: SceneUniforms): THREE.Mesh {
  const size = Math.max(world.width, world.height);
  const geometry = new THREE.PlaneGeometry(SEA_REACH * size, SEA_REACH * size);
  geometry.rotateX(-Math.PI / 2);
  const material = new THREE.ShaderMaterial({
    // The shared uniforms by reference, and two of its own for the outline of the island.
    uniforms: {
      ...uniforms,
      uHalf: { value: new THREE.Vector2(world.width / 2, world.height / 2) },
      uShelf: { value: size * 0.09 },
    },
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
      uniform float uTime, uLight, uShelf;
      uniform vec2 uHalf;
      uniform vec3 uSky;
      varying vec3 vWorld;
      varying vec3 vToCamera;
      ${FOG_GLSL}
      ${NOISE_GLSL}
      ${SUN_GLSL}
      void main() {
        float distance = length(vToCamera);
        float far = smoothstep(uFogRange.x, uFogRange.y, distance);
        vec3 view = normalize(vToCamera);
        // How far out from the edge of the island this water lies. Zero for the lakes on it.
        float out_ = length(max(abs(vWorld.xz) - uHalf, 0.0));

        // Swell: long crests that run one way and drift, drawn as lines and not as spots.
        vec2 p = vec2(vWorld.x * 0.011 + vWorld.z * 0.004, vWorld.z * 0.034 - vWorld.x * 0.005);
        float swell = noise(p + vec2(uTime * 0.03, uTime * 0.09));
        float chop = noise(p * 2.7 - vec2(uTime * 0.05, uTime * 0.13));
        float wave = 0.65 * swell + 0.35 * chop;
        float crest = smoothstep(0.82, 1.0, 1.0 - abs(2.0 * wave - 1.0)) * (1.0 - far);

        // The island stands on a shelf: paler water at its foot, darker as the bottom falls away.
        float shelf = smoothstep(0.0, 10.0, out_) * exp(-out_ / uShelf);
        vec3 deep = mix(vec3(0.014, 0.052, 0.09), vec3(0.035, 0.17, 0.25), uLight);
        vec3 shallow = mix(vec3(0.03, 0.12, 0.16), vec3(0.1, 0.37, 0.4), uLight);
        vec3 color = mix(deep, shallow, 0.8 * shelf);

        // The water mirrors the sky it lies under: the horizon at a low angle, the blue above.
        float fresnel = pow(1.0 - clamp(view.y + (wave - 0.5) * 0.12, 0.0, 1.0), 3.0);
        color = mix(color, mix(uSky, uFog, 0.55), fresnel * 0.8);
        color += vec3(0.5, 0.92, 0.9) * crest * mix(0.1, 0.075, uLight);

        // The light on the water, by day, where the surface throws it toward the eye.
        vec3 normal = normalize(vec3((swell - 0.5) * 0.5, 1.0, (chop - 0.5) * 0.5));
        float glitter = pow(max(dot(reflect(-sunDirection(uLight), normal), view), 0.0), 70.0);
        color += uFog * glitter * 0.45 * uLight;

        // Where the sea meets the cliff it breaks.
        float surf = step(0.001, out_) * (1.0 - smoothstep(0.0, 4.0 + 9.0 * swell, out_));
        color += vec3(0.62, 0.8, 0.8) * surf * (0.16 + 0.34 * uLight);

        // Water never glows: only what lives may pass the limit of the glow.
        color *= min(1.0, 0.64 / max(0.001, dot(color, vec3(0.299, 0.587, 0.114))));
        // Near the island the bottom shows through; far out the sea is a closed surface.
        gl_FragColor = vec4(withFog(color, distance), mix(0.8, 1.0, max(far, 0.6 * surf)));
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
      ${SUN_GLSL}
      void main() {
        vec3 n = normalize(vNormal);
        float lambert = clamp(dot(n, sunDirection(uLight)), 0.0, 1.0);
        float light = mix(0.09 + 0.08 * clamp(n.y, 0.0, 1.0), 0.1 + 0.42 * lambert, uLight);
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

/**
 * The sky: the haze of the horizon rising into the colour overhead, brighter on the side the
 * light comes from. It is drawn at the far end of the view and turns with the camera only, so
 * the horizon stays where it is however far the camera travels.
 */
function sky(uniforms: SceneUniforms): THREE.Mesh {
  const material = new THREE.ShaderMaterial({
    uniforms,
    side: THREE.BackSide,
    depthWrite: false,
    vertexShader: /* glsl */ `
      varying vec3 vDirection;
      void main() {
        vDirection = position;
        vec4 at = projectionMatrix * mat4(mat3(viewMatrix)) * vec4(position, 1.0);
        gl_Position = at.xyww;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uLight;
      uniform vec3 uFog, uSky;
      varying vec3 vDirection;
      ${SUN_GLSL}
      void main() {
        vec3 direction = normalize(vDirection);
        float up = clamp(direction.y, 0.0, 1.0);
        // The haze is a thin layer that thins out upward: no edge where it ends, and a little
        // above the horizon the sky already has most of its own colour.
        vec3 color = mix(uFog, uSky, 1.0 - exp(-6.0 * up));
        // Brighter toward the light, and only a little: the sky never glows. Below the horizon
        // it is the haze alone, which is what the far sea has faded into, so no seam shows.
        float toward = max(dot(direction, sunDirection(uLight)), 0.0);
        color += uFog * 0.16 * pow(toward, 6.0) * (1.0 - up) * smoothstep(-0.02, 0.06, direction.y);
        gl_FragColor = vec4(color, 1.0);
      }
    `,
  });
  const dome = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 16), material);
  dome.frustumCulled = false;
  dome.renderOrder = -2;
  return dome;
}

function stars(uniforms: SceneUniforms): THREE.Points {
  const count = 700;
  const position = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    // A golden-angle spiral covers the upper half of the sky evenly without random numbers.
    const y = 0.03 + (0.97 * (i + 0.5)) / count;
    const r = Math.sqrt(1 - y * y);
    const angle = i * 2.399963;
    position.set([Math.cos(angle) * r, y, Math.sin(angle) * r], i * 3);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(position, 3));
  const material = new THREE.ShaderMaterial({
    uniforms,
    transparent: true,
    depthWrite: false,
    vertexShader: /* glsl */ `
      varying float vSeed;
      varying float vHeight;
      void main() {
        vSeed = fract(position.x * 67.9 + position.z * 88.3);
        vHeight = position.y;
        gl_PointSize = 1.0 + 1.6 * vSeed;
        vec4 at = projectionMatrix * mat4(mat3(viewMatrix)) * vec4(position, 1.0);
        gl_Position = at.xyww;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uTime, uLight;
      varying float vSeed;
      varying float vHeight;
      void main() {
        float twinkle = 0.7 + 0.3 * sin(uTime * (0.4 + vSeed) + vSeed * 40.0);
        // Stars are for the night, and the haze of the horizon hides the low ones.
        float seen = (1.0 - smoothstep(0.0, 0.45, uLight)) * smoothstep(0.03, 0.3, vHeight);
        gl_FragColor = vec4(vec3(0.7, 0.85, 1.0), twinkle * (0.2 + 0.6 * vSeed) * seen);
      }
    `,
  });
  const points = new THREE.Points(geometry, material);
  points.frustumCulled = false;
  points.renderOrder = -1;
  return points;
}

/**
 * A line along the shore: where the simulation ends. Solid where the edge is a wall, broken
 * where the world wraps round and an organism that leaves on one side arrives on the other.
 */
function shoreline(world: WorldSummary, field: TerrainField): THREE.Line {
  const { nx, ny } = field;
  const points: THREE.Vector3[] = [];
  const at = (i: number, j: number) => {
    const height = Math.max(field.height[j * nx + i] ?? 0, field.waterHeight);
    points.push(
      new THREE.Vector3(
        i * field.stepX - world.width / 2,
        height + 0.9,
        j * field.stepY - world.height / 2,
      ),
    );
  };
  for (let i = 0; i < nx; i++) at(i, 0);
  for (let j = 1; j < ny; j++) at(nx - 1, j);
  for (let i = nx - 2; i >= 0; i--) at(i, ny - 1);
  for (let j = ny - 2; j >= 0; j--) at(0, j);
  const geometry = new THREE.BufferGeometry().setFromPoints(points);
  const look = { color: '#eef4ee', transparent: true, opacity: 0.42 };
  const size = Math.max(world.width, world.height);
  const line = new THREE.Line(
    geometry,
    world.boundary === 'wrap'
      ? new THREE.LineDashedMaterial({ ...look, dashSize: size / 70, gapSize: size / 110 })
      : new THREE.LineBasicMaterial(look),
  );
  if (world.boundary === 'wrap') line.computeLineDistances();
  line.renderOrder = 2;
  return line;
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
  sea.name = 'sea';
  sea.renderOrder = 1;
  const edge = shoreline(world, field);
  edge.name = 'shoreline';
  group.add(
    sky(uniforms),
    stars(uniforms),
    skirt(world, field, uniforms),
    ground,
    rocks(world, field, uniforms),
    sea,
    edge,
  );
  return group;
}

/** Free every GPU resource below an object. */
export function disposeTree(root: THREE.Object3D): void {
  root.traverse((object) => {
    if (
      object instanceof THREE.Mesh ||
      object instanceof THREE.Points ||
      object instanceof THREE.Line
    ) {
      (object.geometry as THREE.BufferGeometry).dispose();
      const material = object.material as THREE.Material | THREE.Material[];
      (Array.isArray(material) ? material : [material]).forEach((m) => m.dispose());
      if (object instanceof THREE.InstancedMesh) object.dispose();
    }
  });
}

// Small, original sky objects, baked once in object space before optical projection.
const SIZE = 160;
const TAU = 2 * Math.PI;
const clamp = value => Math.max(0, Math.min(1, value));
const blend = (a, b, t) => a + (b - a) * t;
const fade = t => t * t * (3 - 2 * t);
const color = (a, b, t) => [blend(a[0], b[0], t), blend(a[1], b[1], t), blend(a[2], b[2], t)];

function grain(x, y, z) {
  let h = Math.imul(x, 1597334677) ^ Math.imul(y, 3812015801) ^ Math.imul(z, 2798796415);
  h = Math.imul(h ^ (h >>> 16), 2246822519);
  return ((h ^ (h >>> 13)) >>> 0) / 4294967295;
}

function noise(x, y, z) {
  const i = Math.floor(x), j = Math.floor(y), k = Math.floor(z);
  const u = fade(x - i), v = fade(y - j), w = fade(z - k);
  function plane(n) {
    return blend(blend(grain(i, j, n), grain(i + 1, j, n), u),
                 blend(grain(i, j + 1, n), grain(i + 1, j + 1, n), u), v);
  }
  return blend(plane(k), plane(k + 1), w);
}

// Camera looks along -Z. The unit direction from the object toward its key light.
const light = [-0.79, -0.43, 0.437];
const ringTilt = -0.35, ringCos = Math.cos(ringTilt), ringSin = Math.sin(ringTilt);
const ringFlatten = 0.34, ringRise = Math.sqrt(1 - ringFlatten * ringFlatten);
const ringNormal = [ringSin * ringRise, -ringCos * ringRise, ringFlatten];
const ringLight = ringNormal.reduce((sum, n, i) => sum + n * light[i], 0);
const bodyRadii = { 'planet-ring': 0.457, 'planet-tide': 0.83, 'planet-rust': 0.76 };

function ringDensity(r) {
  if (r < 0.55 || r > 0.965) return 0;
  const edges = clamp((r - 0.55) * 36) * clamp((0.965 - r) * 78);
  const division = 1 - 0.95 * Math.exp(-((r - 0.794) ** 2) / 0.000055);
  const bands = 0.62 + 0.16 * Math.cos(r * 112) + 0.12 * Math.cos(r * 283 + 0.3);
  return edges * division * bands;
}

function ground(kind, x, y, z) {
  const broad = noise(2.4*x + 12, 2.4*y, 2.4*z);
  const broken = noise(7*x + 41, 8*y - 3*broad, 7*z);
  const detail = noise(19*x, 19*y + 1, 19*z);
  if (kind === 'planet-ring') {
    const latitude = y * ringCos - x * ringSin;
    const bands = Math.cos(19 * latitude + 1.6 * broad) * 0.19 + Math.cos(38 * latitude + broken) * 0.08;
    return color([122, 71, 71], [246, 207, 156], clamp(0.56 + bands + 0.33 * (broken - 0.5)));
  }
  if (kind === 'planet-tide') {
    const shelf = clamp((broad * 0.68 + broken * 0.32 - 0.45) * 4.1);
    const ocean = color([15, 60, 75], [62, 178, 162], shelf);
    const swirl = noise(x * 7 + 4 * broad, y * 14 + 3 * broken, z * 5 + 23);
    const clouds = clamp((swirl * 0.70 + detail * 0.30 - 0.55) * 3.9);
    return color(ocean, [204, 232, 218], clouds * clouds);
  }
  const mesa = clamp(0.72 * broad + 0.50 * broken + 0.15 * detail);
  const fault = Math.abs(y + 0.23 * x + 0.34 * (broad - 0.6) + 0.1 * (broken - 0.5));
  const stone = color([102, 51, 50], [226, 145, 89], mesa);
  return color(stone, [87, 43, 41], clamp((0.051 - fault) * 36) * (0.45 + broken * 0.45));
}

function planetPixel(kind, x, y, distance) {
  const radius = bodyRadii[kind];
  const ringed = kind === 'planet-ring';
  const onDisc = distance <= radius;
  let rgba = [0, 0, 0, 0];
  let z = 0;
  if (onDisc) {
    z = Math.sqrt(Math.max(0, radius * radius - distance * distance));
    const nx = x / radius, ny = y / radius, nz = z / radius;
    const diffuse = Math.max(0, nx * light[0] + ny * light[1] + nz * light[2]);
    let illumination = 0.115 + 0.99 * Math.sqrt(diffuse);
    if (ringed && ringLight !== 0) {
      // Intersect a ray toward the light with the same ring plane that draws the bands.
      const t = -(x * ringNormal[0] + y * ringNormal[1] + z * ringNormal[2]) / ringLight;
      if (t > 0) illumination *= 1 - 0.61 * ringDensity(Math.hypot(x + t * light[0], y + t * light[1], z + t * light[2]));
    }
    const base = ground(kind, nx, ny, nz);
    const limb = Math.pow(1 - nz, 3) * (0.20 + 0.8 * diffuse);
    const rim = kind === 'planet-tide' ? [45, 105, 122] : [102, 67, 46];
    rgba = base.map((value, i) => value * illumination + rim[i] * limb);
    rgba.push(clamp((radius - distance) * SIZE * 0.5 + 0.5));
  }
  if (ringed) {
    const u = x * ringCos + y * ringSin, v = (-x * ringSin + y * ringCos) / ringFlatten;
    const r = Math.hypot(u, v), ringZ = v * ringRise;
    const density = ringDensity(r);
    if (density > 0 && (!onDisc || ringZ > z)) {
      const alongLight = -(x * light[0] + y * light[1] + ringZ * light[2]);
      const impact2 = r * r - alongLight * alongLight;
      const shadow = alongLight > 0 ? clamp((radius * radius - impact2) * 38) : 0;
      const band = color([133, 114, 108], [244, 218, 170], clamp(density * 1.05));
      const alpha = clamp(density * 1.24);
      const combined = rgba[3] + alpha * (1 - rgba[3]);
      for (let i = 0; i < 3; i++) {
        rgba[i] = (alpha * band[i] * (1 - 0.76 * shadow) + rgba[3] * (1 - alpha) * rgba[i]) / combined;
      }
      rgba[3] = combined;
    }
  }
  return rgba;
}

function sunPixel(kind, x, y, r) {
  const blue = kind === 'sun-blue';
  const radius = blue ? 0.425 : 0.48;
  if (r < radius) {
    const nx = x / radius, ny = y / radius;
    const nz = Math.sqrt(Math.max(0, 1 - nx * nx - ny * ny));
    const frequency = blue ? 4.3 : 3.2;
    const broad = noise(nx * frequency + (blue ? 36 : 10), ny * frequency, nz * frequency);
    const granule = noise(nx * 16 + broad, ny * 16, nz * 16);
    const spot = clamp(((blue ? 0.24 : 0.29) - broad - 0.08 * granule) * 7);
    const heat = clamp(0.08 + nz * 0.67 + granule * 0.19 + broad * 0.14 - spot * 0.52);
    return [...color(blue ? [73, 139, 255] : [246, 102, 22], blue ? [247, 255, 255] : [255, 246, 182], heat), 1];
  }
  const h = (r - radius) / (1 - radius);
  const angle = Math.atan2(y, x);
  const ridges = Math.pow(0.5 + 0.5 * Math.cos((blue ? 7 : 9) * angle + 2.7 * Math.sin(3 * angle + h)), 5);
  const fan = 0.70 + 0.30 * Math.cos(2 * angle + (blue ? 1.5 : 0.55));
  const alpha = (0.64 * Math.exp(-13 * h) + (0.28 + 0.32 * ridges) * Math.exp(-4.4 * h) * fan) * clamp(1 - h);
  return [...(blue ? [112, 170, 255] : [255, 153, 64]), clamp(alpha)];
}

/** Bake a transparent surface once, independent of the camera and its lens. */
export function createCelestialSurface(doc, kind) {
  const stellar = kind === 'sun-amber' || kind === 'sun-blue';
  const sprite = doc.createElement('canvas');
  sprite.width = sprite.height = SIZE;
  const canvas = sprite.getContext('2d');
  const pixels = canvas.createImageData(SIZE, SIZE);
  for (let row = 0; row < SIZE; row++) {
    for (let col = 0; col < SIZE; col++) {
      const x = 2 * (col + 0.5) / SIZE - 1, y = 2 * (row + 0.5) / SIZE - 1;
      const r = Math.hypot(x, y);
      if (r > 0.99) continue;
      const pixel = stellar ? sunPixel(kind, x, y, r) : planetPixel(kind, x, y, r);
      const offset = 4 * (row * SIZE + col);
      for (let channel = 0; channel < 3; channel++) pixels.data[offset + channel] = pixel[channel];
      pixels.data[offset + 3] = 255 * pixel[3];
    }
  }
  canvas.putImageData(pixels, 0, 0);
  return sprite;
}

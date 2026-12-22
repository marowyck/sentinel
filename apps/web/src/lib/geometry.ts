/** Projection helpers behind the micrographics. Pure functions, so they can be tested. */

export type Point3 = readonly [number, number, number];
export type Point2 = readonly [number, number];

export function rotate([x, y, z]: Point3, yaw: number, pitch: number): Point3 {
  const x1 = x * Math.cos(yaw) + z * Math.sin(yaw);
  const z1 = -x * Math.sin(yaw) + z * Math.cos(yaw);
  return [x1, y * Math.cos(pitch) - z1 * Math.sin(pitch), y * Math.sin(pitch) + z1 * Math.cos(pitch)];
}

export function onSphere(latitude: number, longitude: number): Point3 {
  return [
    Math.cos(latitude) * Math.sin(longitude),
    Math.sin(latitude),
    Math.cos(latitude) * Math.cos(longitude),
  ];
}

/** Evenly spread points, so files do not bunch up at the poles. */
export function spread(count: number): Point3[] {
  const golden = Math.PI * (3 - Math.sqrt(5));
  return Array.from({ length: count }, (_, index) => {
    const y = 1 - (2 * (index + 0.5)) / count;
    return onSphere(Math.asin(y), golden * index);
  });
}

/** Points along the great circle between two points, lifted a little above the surface. */
export function arc(a: Point3, b: Point3, steps = 14, lift = 0.16): Point3[] {
  return Array.from({ length: steps + 1 }, (_, index) => {
    const t = index / steps;
    const mix = [0, 1, 2].map((axis) => a[axis] * (1 - t) + b[axis] * t);
    const length = Math.hypot(...mix) || 1;
    const height = 1 + lift * Math.sin(Math.PI * t);
    return [(mix[0] / length) * height, (mix[1] / length) * height, (mix[2] / length) * height];
  });
}

export function path(points: readonly Point2[], close = false): string {
  const body = points.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join("");
  return close ? `${body}Z` : body;
}

/** Radius of the funnel at a height from -1 to 1. */
export function funnelRadius(t: number, neck: number): number {
  return neck + (1 - neck) * Math.pow(Math.abs(t), 2.6);
}

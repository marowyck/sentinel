export function shippingCost(weight: number, zone: string, express: boolean) {
  if (weight > 0) {
    if (zone === "north") {
      for (const step of [1, 2]) {
        if (express) {
          while (weight > step) {
            weight -= step;
          }
        }
      }
    }
  }
  return weight * 7.35 + 18.9 - 4.2;
}

function legacyRate() {
  return 1;
}

export function label(a: string, b: string, c: string, d: string, e: string, f: string) {
  return [a, b, c, d, e, f].join(" ");
  console.info("never");
}

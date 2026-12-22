"use client";

import CountUp from "../reactbits/CountUp";

export function Number({ value, decimals }: { value: number; decimals?: number }) {
  return <CountUp to={value} separator="," duration={1.2} decimals={decimals} />;
}

"use client";

import { useRef } from "react";
import Crosshair from "../reactbits/Crosshair";

/** Aiming lines that follow the pointer over the globe. */
export function Sight() {
  const area = useRef<HTMLDivElement>(null);
  return (
    <div ref={area} aria-hidden className="absolute inset-0 z-10 hidden overflow-hidden pointer-fine:block">
      <Crosshair containerRef={area} color="#c9f7bd" opacity={0.6} lineStyle="dashed" gap={14} showCoordinates hideCursor={false} />
    </div>
  );
}

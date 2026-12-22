"use client";

import dynamic from "next/dynamic";

const Topography = dynamic(() => import("../reactbits/Topography"), { ssr: false });

/** Contour lines behind the closing section. Purely decorative. */
export function Terrain() {
  return (
    <div aria-hidden className="absolute inset-0 -z-10 [mask-image:linear-gradient(to_bottom,black_20%,rgb(0_0_0/0.25)_75%)]">
      <Topography color="#e4eee2" lineCount={22} speed={0.25} glow={0.5} mouseInteraction={false} dpr={1.5} className="size-full" />
    </div>
  );
}

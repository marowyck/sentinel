"use client";

import { useEffect, useRef } from "react";

const EYE = [
  "M2 16C7 7.5 12 5 16 5s9 2.5 14 11c-5 8.5-10 11-14 11S7 24.5 2 16Z",
  "M9.5 16a6.5 6.5 0 1 0 13 0a6.5 6.5 0 1 0 -13 0",
  "M16 9.5c-3.5 3.5-3.5 9.5 0 13M16 9.5c3.5 3.5 3.5 9.5 0 13M9.5 16h13",
];
const REACH = 46;

interface Grain {
  x: number;
  y: number;
  vx: number;
  vy: number;
  homeX: number;
  homeY: number;
  size: number;
}

/** The logo as loose grains that gather, and scatter around the pointer. Decorative. */
export function Particles({ className }: { className?: string }) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    const context = canvas?.getContext("2d");
    if (!canvas || !context) return;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const pointer = { x: -999, y: -999 };
    let grains: Grain[] = [];
    let frame = 0;
    let visible = false;

    const paint = () => {
      context.clearRect(0, 0, canvas.clientWidth, canvas.clientHeight);
      context.fillStyle = "#e6f0e4";
      for (const g of grains) context.fillRect(g.x, g.y, g.size, g.size);
    };
    const tick = () => {
      for (const g of grains) move(g, pointer);
      paint();
      frame = visible ? requestAnimationFrame(tick) : 0;
    };
    const resize = () => {
      const scale = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = canvas.clientWidth * scale;
      canvas.height = canvas.clientHeight * scale;
      context.setTransform(scale, 0, 0, scale, 0, 0);
      grains = scatter(canvas.clientWidth, canvas.clientHeight, still);
      paint();
    };
    const follow = (event: PointerEvent) => {
      const box = canvas.getBoundingClientRect();
      pointer.x = event.clientX - box.left;
      pointer.y = event.clientY - box.top;
    };
    const sizes = new ResizeObserver(resize);
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting && !still;
      if (visible && !frame) frame = requestAnimationFrame(tick);
    });
    sizes.observe(canvas);
    observer.observe(canvas);
    window.addEventListener("pointermove", follow, { passive: true });
    return () => {
      visible = false;
      cancelAnimationFrame(frame);
      sizes.disconnect();
      observer.disconnect();
      window.removeEventListener("pointermove", follow);
    };
  }, []);

  return <canvas ref={ref} aria-hidden className={className} />;
}

function move(g: Grain, pointer: { x: number; y: number }) {
  const [dx, dy] = [g.x - pointer.x, g.y - pointer.y];
  const distance = Math.hypot(dx, dy) || 1;
  const push = distance < REACH ? (1 - distance / REACH) * 2.4 : 0;
  g.vx = (g.vx + (g.homeX - g.x) * 0.022 + (dx / distance) * push + (Math.random() - 0.5) * 0.12) * 0.86;
  g.vy = (g.vy + (g.homeY - g.y) * 0.022 + (dy / distance) * push + (Math.random() - 0.5) * 0.12) * 0.86;
  g.x += g.vx;
  g.y += g.vy;
}

/** Draw the logo once out of sight and keep a grain for every inked pixel that is picked. */
function scatter(width: number, height: number, settled: boolean): Grain[] {
  const sheet = document.createElement("canvas");
  sheet.width = Math.max(1, Math.floor(width));
  sheet.height = Math.max(1, Math.floor(height));
  const context = sheet.getContext("2d", { willReadFrequently: true });
  if (!context) return [];
  const scale = Math.min(width, height * 1.2) / 32;
  context.translate(width / 2 - 16 * scale, height / 2 - 16 * scale);
  context.scale(scale, scale);
  context.lineWidth = 2.1;
  for (const d of EYE) context.stroke(new Path2D(d));
  const { data } = context.getImageData(0, 0, sheet.width, sheet.height);
  const grains: Grain[] = [];
  for (let y = 0; y < sheet.height; y += 2) {
    for (let x = 0; x < sheet.width; x += 2) {
      if (data[(y * sheet.width + x) * 4 + 3] < 128 || Math.random() > 0.8) continue;
      const away = settled ? 0 : 1;
      grains.push({
        x: x + (Math.random() - 0.5) * width * away,
        y: y + (Math.random() - 0.5) * height * away,
        vx: 0,
        vy: 0,
        homeX: x + Math.random() ** 14 * width * 0.35,
        homeY: y + (Math.random() - 0.5) * 2,
        size: Math.random() < 0.25 ? 1.6 : 1,
      });
    }
  }
  return grains;
}

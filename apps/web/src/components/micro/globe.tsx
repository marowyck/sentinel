"use client";

import { useEffect, useRef } from "react";
import { arc, onSphere, type Point3, rotate, spread } from "@/lib/geometry";
import type { Severity } from "@/lib/types";

export interface GlobeNode {
  id: string;
  severity: Severity | null;
}

interface GlobeProps {
  nodes: GlobeNode[];
  edges: [number, number][];
  label: string;
  className?: string;
}

const INK = "230, 240, 228";
const COLORS: Record<Severity, string> = {
  critical: "240, 58, 106",
  high: "245, 143, 46",
  medium: "242, 233, 138",
  low: "74, 163, 224",
  info: INK,
};
const PITCH = 0.38;
const TURN_PER_MS = 0.00011;

/** A dependency graph on a wireframe sphere: every point is a file, every arc an import. */
export function Globe({ nodes, edges, label, className }: GlobeProps) {
  const ref = useRef<HTMLCanvasElement>(null);
  const yaw = useRef(0.6); // kept when the points change, so the sphere does not jump

  useEffect(() => {
    const canvas = ref.current;
    const context = canvas?.getContext("2d");
    if (!canvas || !context) return;
    const scene = prepare(nodes, edges);
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let frame = 0;
    let visible = true;
    let before = 0;

    const resize = () => {
      const scale = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = canvas.clientWidth * scale;
      canvas.height = canvas.clientHeight * scale;
      context.setTransform(scale, 0, 0, scale, 0, 0);
      draw(context, canvas.clientWidth, canvas.clientHeight, scene, yaw.current);
    };
    const tick = (time: number) => {
      yaw.current += before ? Math.min(time - before, 50) * TURN_PER_MS : 0;
      before = time;
      draw(context, canvas.clientWidth, canvas.clientHeight, scene, yaw.current);
      frame = visible ? requestAnimationFrame(tick) : 0;
    };
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting && !still;
      before = 0;
      if (visible && !frame) frame = requestAnimationFrame(tick);
    });
    const sizes = new ResizeObserver(resize);
    sizes.observe(canvas);
    observer.observe(canvas);
    return () => {
      cancelAnimationFrame(frame);
      visible = false;
      observer.disconnect();
      sizes.disconnect();
    };
  }, [nodes, edges]);

  return <canvas ref={ref} role="img" aria-label={label} className={className} />;
}

interface Scene {
  wires: Point3[][];
  arcs: Point3[][];
  points: { at: Point3; color: string; marked: boolean }[];
}

function prepare(nodes: GlobeNode[], edges: [number, number][]): Scene {
  const places = spread(nodes.length);
  const steps = Array.from({ length: 49 }, (_, i) => i / 48);
  const meridians = Array.from({ length: 12 }, (_, i) => (i * Math.PI) / 6);
  const parallels = [-60, -30, 0, 30, 60].map((degrees) => (degrees * Math.PI) / 180);
  return {
    wires: [
      ...meridians.map((lon) => steps.map((t) => onSphere((t - 0.5) * Math.PI, lon))),
      ...parallels.map((lat) => steps.map((t) => onSphere(lat, t * Math.PI * 2))),
    ],
    arcs: edges.map(([a, b]) => arc(places[a], places[b])),
    points: nodes.map((node, i) => ({
      at: places[i],
      color: node.severity ? COLORS[node.severity] : INK,
      marked: node.severity !== null && node.severity !== "info",
    })),
  };
}

function draw(context: CanvasRenderingContext2D, width: number, height: number, scene: Scene, yaw: number) {
  const radius = Math.min(width, height) * 0.4;
  const small = radius < 180;
  const place = (point: Point3) => {
    const [x, y, z] = rotate(point, yaw, PITCH);
    return [width / 2 + x * radius, height / 2 - y * radius, z] as const;
  };
  const line = (points: Point3[], color: string, front: number, back: number) => {
    for (let i = 1; i < points.length; i++) {
      const [x1, y1, z1] = place(points[i - 1]);
      const [x2, y2, z2] = place(points[i]);
      context.strokeStyle = `rgba(${color}, ${z1 + z2 > 0 ? front : back})`;
      context.beginPath();
      context.moveTo(x1, y1);
      context.lineTo(x2, y2);
      context.stroke();
    }
  };
  context.clearRect(0, 0, width, height);
  context.lineWidth = 0.8;
  for (const wire of scene.wires) line(wire, INK, 0.34, 0.09);
  context.beginPath();
  context.strokeStyle = `rgba(${INK}, 0.9)`;
  context.shadowColor = `rgba(${INK}, 0.7)`;
  context.shadowBlur = 8;
  context.arc(width / 2, height / 2, radius, 0, Math.PI * 2);
  context.stroke();
  context.shadowBlur = 0;
  context.lineWidth = 1;
  for (const curve of scene.arcs) line(curve, INK, small ? 0.36 : 0.6, 0.06);
  for (const { at, color, marked } of scene.points) {
    const [x, y, z] = place(at);
    context.fillStyle = `rgba(${color}, ${z > 0 ? 1 : 0.25})`;
    const size = (marked ? 3.6 : 2) * (small ? 0.75 : 1);
    context.fillRect(x - size, y - size, size * 2, size * 2);
    if (marked && z > 0) {
      context.strokeStyle = `rgba(${color}, 0.75)`;
      const box = size * 2;
      context.strokeRect(x - box, y - box, box * 2, box * 2);
    }
  }
}

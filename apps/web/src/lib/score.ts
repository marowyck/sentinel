/** The total of docs/health-score.md, for the desk on the landing page. The engine has the real one. */

export type Cap = "none" | "high" | "critical";

export const CAPS: Record<Cap, number> = { none: 100, high: 79, critical: 59 };
const GRADES: [number, string][] = [[90, "A"], [80, "B"], [70, "C"], [60, "D"], [0, "F"]];

export interface Part {
  name: string;
  weight: number;
  /** null when it was not measured, which leaves it out of the average. */
  score: number | null;
}

export function total(parts: Part[], cap: Cap): { value: number; grade: string } | null {
  const measured = parts.filter((part) => part.score !== null);
  const weight = measured.reduce((sum, part) => sum + part.weight, 0);
  if (weight === 0) return null;
  const average = measured.reduce((sum, part) => sum + part.score! * part.weight, 0) / weight;
  const value = Math.round(Math.min(average, CAPS[cap]));
  return { value, grade: GRADES.find(([minimum]) => value >= minimum)![1] };
}

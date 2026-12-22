import { log } from "./log";

export const rows: unknown[] = [];

export function save(row: unknown) {
  rows.push(row);
  log("saved");
  return row;
}

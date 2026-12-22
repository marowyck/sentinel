import { rows } from "./store";

export function log(message: string) {
  console.info(message, rows.length);
}

import { save } from "@/infrastructure/store";
import type { Customer } from "./customer";

export interface Order {
  id: string;
  total: number;
  customer: Customer;
}

export function place(order: Order) {
  return save(order);
}

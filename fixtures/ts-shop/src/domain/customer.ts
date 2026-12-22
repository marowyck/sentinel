import type { Order } from "./order";

export interface Customer {
  name: string;
  orders: Order[];
}

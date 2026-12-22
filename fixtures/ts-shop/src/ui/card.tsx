import { label } from "../shipping";
import { missing } from "./missing";
import React from "react";

export const Card = ({ name }: { name: string }) => (
  <article>
    <h2>{label(name, "", "", "", "", "")}</h2>
    <p>{missing}</p>
  </article>
);

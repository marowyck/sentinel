"use client";

import DecryptedText from "../reactbits/DecryptedText";

/** Text that decodes once when it comes into view. */
export function Reveal({ text }: { text: string }) {
  return <DecryptedText text={text} animateOn="view" sequential speed={35} encryptedClassName="text-muted" />;
}

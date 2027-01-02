import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

// The promises of docs/design.md about color, measured on the tokens that the app uses.
const css = readFileSync(new URL("../app/globals.css", import.meta.url), "utf8");
const [light, dark] = [...css.matchAll(/:root \{([^}]+)\}/g)].map((block) =>
  Object.fromEntries([...block[1]!.matchAll(/--([\w-]+): (#[0-9a-f]{6});/g)].map(([, name, hex]) => [name!, hex!])),
) as [Record<string, string>, Record<string, string>];

type Triple = [number, number, number];
const linear = (hex: string) =>
  [1, 3, 5].map((at) => {
    const part = parseInt(hex.slice(at, at + 2), 16) / 255;
    return part <= 0.04045 ? part / 12.92 : ((part + 0.055) / 1.055) ** 2.4;
  }) as Triple;
const times = (rows: Triple[], [x, y, z]: Triple) => rows.map(([a, b, c]) => a * x + b * y + c * z) as Triple;

/** Contrast as the accessibility guidelines (WCAG) define it: 1 is none, 21 is black on white. */
function contrast(one: string, other: string) {
  const [low, high] = [one, other].map((hex) => times([[0.2126, 0.7152, 0.0722], [0, 0, 0], [0, 0, 0]], linear(hex))[0]).sort((a, b) => a - b) as [number, number];
  return (high + 0.05) / (low + 0.05);
}

// region: simulate
/** How people see colors who lack one kind of cone (Machado, Oliveira and Fernandes, 2009). */
const EYES: Record<string, Triple[]> = {
  "full color": [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
  "no red cones": [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
  "no green cones": [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.01182, 0.04294, 0.968881]],
};

/** A color in OKLab, where the same distance looks like the same difference. */
function seen(hex: string, eye: string) {
  const light = times(EYES[eye]!, linear(hex)).map((part) => Math.min(1, Math.max(0, part))) as Triple;
  const cones = times([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]], light);
  return times([[0.2104542553, 0.793617785, -0.0040720468], [1.9779984951, -2.428592205, 0.4505937099], [0.0259040371, 0.7827717662, -0.808675766]], cones.map(Math.cbrt) as Triple);
}

const difference = (one: string, other: string, eye: string) => {
  const [a, b] = [seen(one, eye), seen(other, eye)];
  return 100 * Math.hypot(...a.map((part, index) => part - b[index]!));
};
// endregion: simulate

describe.each([
  ["light", light],
  ["dark", dark],
])("%s colors", (_, color) => {
  const backgrounds = ["canvas", "surface", "raised"];
  const stages = Object.keys(light).filter((name) => name.startsWith("stage-"));

  it.each(["ink", "muted", "accent", "danger", ...stages])("text in %s can be read on every background", (name) => {
    for (const background of backgrounds) expect(contrast(color[name]!, color[background]!)).toBeGreaterThanOrEqual(4.5);
  });

  it("text on the main button can be read", () => expect(contrast(color["on-accent"]!, color.accent!)).toBeGreaterThanOrEqual(4.5));

  it.each(["field-line", "chart", "chart-okay", "chart-poor"])("%s stands out from the page", (name) => {
    expect(contrast(color[name]!, color.canvas!)).toBeGreaterThanOrEqual(3);
  });

  // Any two parts of a line can touch, and 8 is a clear difference between neighbors.
  it.each(Object.keys(EYES))("all chart colors differ for people with %s", (eye) => {
    const names = ["chart", "chart-okay", "chart-poor", "chart-rest"];
    const alike = names.flatMap((one, index) => names.slice(index + 1).map((other) => ({ one, other, difference: difference(color[one]!, color[other]!, eye) }))).filter((pair) => pair.difference < 8);
    expect(alike).toEqual([]);
  });
});

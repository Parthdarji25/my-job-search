// The four kinds of parts in every diagram: fill and border. Each box also has a label, so color is never the only sign.
export const KINDS = {
  web: ["#dbeafe", "#1d4ed8"],
  api: ["#dcfce7", "#15803d"],
  data: ["#e5e7eb", "#4b5563"],
  ext: ["#ffedd5", "#c2410c"],
};
export const INK = "#111827";

/** The lines that give a flowchart its colors. */
export const classDefs = Object.entries(KINDS).map(([kind, [fill, line]]) => `  classDef ${kind} fill:${fill},stroke:${line},color:${INK}`);

// Draws every Mermaid diagram of a page in the reader's theme. Pages without one do not load the library.
import { classDefs, INK, KINDS } from "./kinds.mjs";

// A drawing may shrink until its text is 12px high, and no further.
const FONT = 14;
const SCALE = 12 / FONT;
const places = [...document.querySelectorAll<HTMLElement>("[data-diagram]")];

/** A flowchart gets the shared colors. */
const colored = (code: string) => (/^\s*flowchart/m.test(code) ? `${code}\n${classDefs.join("\n")}` : code);

/** The same diagram for a narrow screen: a flowchart runs downwards, and everything stands closer together. */
function narrow(code: string, room: number) {
  const people = code.match(/^\s*participant /gm)?.length ?? 1;
  const [actorMargin, edge] = [8, 2];
  const width = Math.floor((room / SCALE - 2 * edge - (people - 1) * actorMargin) / people);
  const tight = { padding: 5, nodeSpacing: 10, diagramPadding: 1 };
  const settings = {
    flowchart: { ...tight, minNodeWidth: 0, wrappingWidth: 120 },
    sequence: { width, actorMargin, diagramMarginX: edge, wrapPadding: 4 },
    er: { ...tight, minEntityWidth: 60, entityPadding: 8 },
  };
  return `%%{init: ${JSON.stringify(settings)}}%%\n${code.replace(/^(\s*flowchart) LR/, "$1 TB")}`;
}

/** Who is who in a sequence diagram stands in a comment, such as "%% kinds: B web, D data". A table is stored data. */
function colorTheRest(element: HTMLElement, code: string) {
  const paint = (box: string, kind: string) => {
    const [fill, line] = KINDS[kind as keyof typeof KINDS];
    for (const shape of element.querySelectorAll<SVGElement>(`${box} rect`)) Object.assign(shape.style, { fill, stroke: line });
    for (const text of element.querySelectorAll<SVGElement>(`${box} text`)) text.style.fill = INK;
  };
  for (const [, name, kind] of (code.match(/%% kinds:(.*)/)?.[1] ?? "").matchAll(/(\w+) (\w+)/g)) paint(`.participant[data-id="${name}"]`, kind);
  if (/^\s*erDiagram/m.test(code)) paint("g.node", "data");
}

async function start() {
  const { default: mermaid } = await import("mermaid");

  async function drawAll() {
    const dark = document.documentElement.dataset.theme === "dark";
    mermaid.initialize({
      startOnLoad: false,
      theme: dark ? "dark" : "neutral",
      // Notes look like the page around them, not like yellow paper. The lines of people stay behind the text.
      themeVariables: dark
        ? { fontSize: `${FONT}px`, noteBkgColor: "#17181c", noteTextColor: "#f2f2f5", noteBorderColor: "#8b8ba8", actorLineColor: "#4b5563" }
        : { fontSize: `${FONT}px`, noteBkgColor: "#ffffff", noteTextColor: "#1c1c22", noteBorderColor: "#77777f" },
      securityLevel: "strict",
      // Narrow enough for a phone.
      flowchart: { nodeSpacing: 24 },
      sequence: { wrap: true, width: 120, actorMargin: 30, diagramMarginX: 8 },
    });
    for (const [index, element] of places.entries()) {
      const draw = async (code: string) => {
        element.innerHTML = (await mermaid.render(`diagram-${index}`, colored(code))).svg;
        const drawing = element.querySelector("svg")!;
        drawing.ariaHidden = "true"; // the box around it has the caption as its name
        const needs = Math.round(drawing.viewBox.baseVal.width * SCALE);
        drawing.style.minWidth = `${needs}px`;
        return needs <= element.clientWidth;
      };
      const code = element.dataset.diagram ?? "";
      if (!(await draw(code))) await draw(narrow(code, element.clientWidth));
      colorTheRest(element, code);
      element.dataset.drawn = "true";
    }
  }

  await drawAll();
  new MutationObserver(() => void drawAll()).observe(document.documentElement, { attributeFilter: ["data-theme"] });
}

if (places.length) void start();

// Settings of the code boxes.
import { defineEcConfig } from "@astrojs/starlight/expressive-code";
import { select, setProperty } from "@astrojs/starlight/expressive-code/hast";

// Every box can get the focus, so the arrow keys move a long line. In the browser, the theme takes this away again from
// boxes that fit. It would also call each of the others a main part of the page, but leaves those alone that have it.
const focus = {
  name: "focus",
  hooks: {
    postprocessRenderedBlock: ({ renderData }) => {
      const box = select("pre", renderData.blockAst);
      if (box) setProperty(box, "tabindex", "0");
    },
  },
};

export default defineEcConfig({ plugins: [focus] });

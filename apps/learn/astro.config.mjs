import starlight from "@astrojs/starlight";
import { defineConfig } from "astro/config";
import { addressOf, DECISIONS, PAGES } from "./scripts/docs.mjs";

const sections = [
  ["Frontend", "frontend"],
  ["Backend", "backend"],
  ["Database", "database"],
  ["Security", "security"],
  ["Testing", "testing"],
  ["DevOps", "devops"],
  ["Generative AI", "genai"],
  ["Architecture", "architecture"],
];

const scripts = {
  name: "scripts",
  hooks: {
    "astro:config:setup": ({ injectScript }) => injectScript("page", 'import "/src/lib/diagrams.ts"; import "/src/lib/access.ts";'),
  },
};

export default defineConfig({
  integrations: [
    scripts,
    starlight({
      title: "JobPilot Learn",
      description: "How JobPilot works, one skill at a time.",
      customCss: ["./src/styles/diagram.css"],
      sidebar: [
        { label: "Start here", items: [{ autogenerate: { directory: "start" } }] },
        {
          label: "Documentation",
          collapsed: true,
          items: [
            ...PAGES.map(addressOf),
            { label: "Decisions", collapsed: true, items: DECISIONS.map((name) => addressOf(`adr/${name}`)) },
          ],
        },
        ...sections.map(([label, directory]) => ({ label, collapsed: true, items: [{ autogenerate: { directory } }] })),
        { label: "Skills A to Z", link: "/skills/" },
      ],
    }),
  ],
});

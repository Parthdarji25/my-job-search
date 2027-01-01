import starlight from "@astrojs/starlight";
import { defineConfig } from "astro/config";

const sections = [
  ["Start here", "start"],
  ["Frontend", "frontend"],
  ["Backend", "backend"],
  ["Database", "database"],
  ["Security", "security"],
  ["Testing", "testing"],
  ["DevOps", "devops"],
  ["Generative AI", "genai"],
  ["Architecture", "architecture"],
];

export default defineConfig({
  integrations: [
    starlight({
      title: "JobPilot Learn",
      description: "How JobPilot works, one skill at a time.",
      sidebar: [
        ...sections.map(([label, directory]) => ({ label, items: [{ autogenerate: { directory } }] })),
        { label: "Skills A to Z", link: "/skills/" },
      ],
    }),
  ],
});

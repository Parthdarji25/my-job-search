import { describe, expect, it } from "vitest";

import { EMPTY_RESUME, splitLines, tidy, toText } from "./resumes";

describe("splitLines", () => {
  it("keeps the ID on the first line only, so an old AI claim never points to new words", () => {
    const lines = splitLines({ id: "L4", kind: "text", text: "old" }, "First\n\n- Second\n• Third");
    expect(lines).toEqual([
      { id: "L4", kind: "text", text: "First" },
      { id: null, kind: "bullet", text: "Second" },
      { id: null, kind: "bullet", text: "Third" },
    ]);
  });

  it("returns nothing for an emptied line", () => {
    expect(splitLines({ id: "L4", kind: "text", text: "old" }, "  \n ")).toEqual([]);
  });
});

describe("tidy and toText", () => {
  const data = {
    contact: { name: "Asha Rao", email: "asha@example.com", phone: "", location: "Pune", links: ["https://asha.example", " "] },
    sections: [
      { kind: "experience" as const, title: " ", lines: [{ id: "L1", kind: "entry" as const, text: "Engineer, Acorn" }, { id: null, kind: "bullet" as const, text: " " }, { id: "L2", kind: "bullet" as const, text: "Built an API" }] },
      { kind: "skills" as const, title: "Skills", lines: [] },
    ],
  };

  it("drops what was left empty and names a section without a title", () => {
    const clean = tidy(data);
    expect(clean.sections).toHaveLength(1);
    expect(clean.sections[0]).toMatchObject({ title: "Experience", lines: [{ id: "L1" }, { id: "L2" }] });
    expect(clean.contact.links).toEqual(["https://asha.example"]);
    expect(tidy(EMPTY_RESUME).sections).toEqual([]);
  });

  it("writes plain text", () => {
    expect(toText(tidy(data))).toBe("Asha Rao\nasha@example.com | Pune\nhttps://asha.example\n\nEXPERIENCE\nEngineer, Acorn\n- Built an API");
  });
});

import { type ClassValue, clsx } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

const merge = extendTailwindMerge({
  extend: { classGroups: { "font-size": [{ text: ["title", "heading", "body", "small", "tiny"] }] } },
});

export const cn = (...values: ClassValue[]) => merge(clsx(values));

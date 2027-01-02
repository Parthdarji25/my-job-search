import { cva, type VariantProps } from "class-variance-authority";
import type { ComponentProps } from "react";

import { cn } from "@/lib/cn";

// region: looks
const styles = cva(
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-control px-4 text-small font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-55 lg:min-h-9 [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      look: {
        main: "bg-accent text-on-accent hover:opacity-90",
        plain: "border border-field-line bg-surface text-ink hover:bg-canvas",
        quiet: "text-ink hover:bg-line/60",
        danger: "border border-danger text-danger hover:bg-danger hover:text-surface",
      },
      shape: { text: "", icon: "min-w-11 px-0 lg:min-w-9" },
    },
    defaultVariants: { look: "plain", shape: "text" },
  },
);
// endregion: looks

export type ButtonProps = ComponentProps<"button"> & VariantProps<typeof styles>;

export function Button({ look, shape, className, type = "button", ...props }: ButtonProps) {
  return <button type={type} className={cn(styles({ look, shape }), className)} {...props} />;
}

export const buttonStyles = styles;

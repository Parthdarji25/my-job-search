import { DropdownMenu } from "radix-ui";
import type { ReactNode } from "react";

/** A button's menu. Items are at least 44px tall on touch screens. */
export function Menu({ trigger, label, children }: { trigger: ReactNode; label?: string; children: ReactNode }) {
  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger asChild>{trigger}</DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content
          align="end"
          className="z-[55] max-h-[70dvh] min-w-44 overflow-y-auto rounded-dialog border border-line bg-raised p-1 shadow-float print:hidden"
        >
          {label && <DropdownMenu.Label className="px-3 py-2 text-tiny text-muted">{label}</DropdownMenu.Label>}
          {children}
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}

const item =
  "flex min-h-11 cursor-pointer items-center gap-2 rounded-control px-3 text-small outline-none data-highlighted:bg-line lg:min-h-8";

export function MenuItem({ onSelect, danger, className = "", children }: { onSelect: () => void; danger?: boolean; className?: string; children: ReactNode }) {
  return (
    <DropdownMenu.Item onSelect={onSelect} className={`${item} ${danger ? "text-danger" : ""} ${className}`}>
      {children}
    </DropdownMenu.Item>
  );
}

export function MenuCheck({ checked, onChange, children }: { checked: boolean; onChange: (on: boolean) => void; children: ReactNode }) {
  return (
    <DropdownMenu.CheckboxItem checked={checked} onCheckedChange={onChange} onSelect={(e) => e.preventDefault()} className={item}>
      <span aria-hidden className="w-4">{checked ? "✓" : ""}</span>
      {children}
    </DropdownMenu.CheckboxItem>
  );
}

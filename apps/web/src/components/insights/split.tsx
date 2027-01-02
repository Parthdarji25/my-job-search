export interface Part {
  label: string;
  value: number;
  color: string;
}

/** One thin line split into parts. The numbers are always written beside it. */
export function Split({ parts, rest = 0 }: { parts: Part[]; /** Left empty at the end, to compare several lines. */ rest?: number }) {
  return (
    <span aria-hidden className="flex h-2">
      <span className="flex gap-0.5 overflow-hidden rounded-full" style={{ flex: `${parts.reduce((sum, part) => sum + part.value, 0)} 1 0` }}>
        {parts
          .filter((part) => part.value)
          .map((part) => (
            <span key={part.label} style={{ flex: `${part.value} 1 0`, background: part.color }} />
          ))}
      </span>
      {rest > 0 && <span style={{ flex: `${rest} 1 0` }} />}
    </span>
  );
}

export const Swatch = ({ color }: { color: string }) => <span aria-hidden className="inline-block size-2.5 shrink-0 rounded-full" style={{ background: color }} />;

import { type ComponentProps, useEffect, useRef } from "react";

interface Props extends Omit<ComponentProps<"input">, "type" | "onChange"> {
  onFile: (file: File, input: HTMLInputElement) => void;
}

/** A file field. It also takes a file that was chosen before the page had started to listen, as on a slow phone. */
export function FileInput({ onFile, ...props }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const take = () => {
    const file = input.current?.files?.[0];
    if (file) onFile(file, input.current!);
  };
  useEffect(take, []);
  return <input ref={input} type="file" onChange={take} {...props} />;
}

import { useEffect, useRef, useState } from "react";

/** A text field that reports its value shortly after typing stops, and follows changes from outside. */
export function useDelayed(value: string, commit: (value: string) => void, wait = 350) {
  const [text, setText] = useState(value);
  const latest = useRef(commit);
  latest.current = commit;
  useEffect(() => setText(value), [value]);
  useEffect(() => {
    if (text === value) return;
    const timer = setTimeout(() => latest.current(text), wait);
    return () => clearTimeout(timer);
  }, [text, value, wait]);
  return { value: text, onChange: (event: { target: { value: string } }) => setText(event.target.value) };
}

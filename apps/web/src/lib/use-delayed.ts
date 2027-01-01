import { useEffect, useRef, useState } from "react";

const asTyped = (text: string) => text;

/**
 * A text field that reports its value shortly after typing stops, and follows changes from outside.
 * `read` turns the text into the value. What was typed stays in the field while it still means that value.
 */
export function useDelayed(value: string, commit: (value: string) => void, read = asTyped, wait = 350) {
  const [text, setText] = useState(value);
  const latest = useRef(commit);
  latest.current = commit;
  const meant = read(text);
  useEffect(() => setText((now) => (read(now) === value ? now : value)), [value, read]);
  useEffect(() => {
    if (meant === value) return;
    const timer = setTimeout(() => latest.current(meant), wait);
    return () => clearTimeout(timer);
  }, [meant, value, wait]);
  return { value: text, onChange: (event: { target: { value: string } }) => setText(event.target.value) };
}

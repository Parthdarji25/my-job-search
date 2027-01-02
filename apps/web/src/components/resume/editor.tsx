import { MoreHorizontal, Plus } from "lucide-react";
import { useEffect, useState } from "react";

import { LINES, type Line, type ResumeData, SECTIONS, type Section, splitLines } from "@/lib/resumes";
import { toast } from "@/lib/toast";

import { Button } from "../ui/button";
import { Disclosure } from "../ui/disclosure";
import { TextArea, TextField } from "../ui/field";
import { Menu, MenuCheck, MenuItem } from "../ui/menu";

interface Props {
  data: ResumeData;
  /** Takes the newest data, so an undo brings back one line and keeps every later correction. */
  update: (change: (now: ResumeData) => ResumeData) => void;
}

/** The resume as a document. Selecting a line opens it for a correction, so 100 lines never become 100 fields. */
export function ResumeEditor({ data, update }: Props) {
  const [open, setOpen] = useState<string | null>(null);
  const setSections = (change: (sections: Section[]) => Section[]) => update((now) => ({ ...now, sections: change(now.sections) }));
  const setSection = (index: number, values: Partial<Section>) => setSections((all) => all.map((s, n) => (n === index ? { ...s, ...values } : s)));
  const setLines = (index: number, change: (lines: Line[]) => Line[]) => setSections((all) => all.map((s, n) => (n === index ? { ...s, lines: change(s.lines) } : s)));
  const removeSection = (index: number, section: Section) => {
    setSections((all) => all.filter((_, n) => n !== index));
    toast("The section was removed.", { action: { label: "Undo", run: () => setSections((all) => all.toSpliced(index, 0, section)) } });
  };
  const removeLine = (index: number, n: number, line: Line) => {
    setOpen(null);
    setLines(index, (lines) => lines.toSpliced(n, 1));
    if (line.text) toast("The line was removed.", { action: { label: "Undo", run: () => setLines(index, (lines) => lines.toSpliced(n, 0, line)) } });
  };
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-6">
      <Contact data={data} update={update} />
      {data.sections.map((section, index) => (
        <section key={index} className="grid grid-cols-[minmax(0,1fr)] gap-1" aria-label={section.title || SECTIONS[section.kind]}>
          <div className="flex items-center gap-1 border-b border-line">
            <input
              aria-label="Section title"
              className="-ml-px min-h-11 min-w-0 flex-1 rounded-control border border-transparent bg-transparent text-heading font-semibold hover:border-line focus:px-2 lg:min-h-9"
              value={section.title}
              maxLength={100}
              placeholder={SECTIONS[section.kind]}
              onChange={(e) => setSection(index, { title: e.target.value })}
            />
            <Menu
              label="This section is about"
              trigger={
                <Button look="quiet" shape="icon" className="print:hidden" aria-label={`Options for ${section.title || SECTIONS[section.kind]}`}>
                  <MoreHorizontal aria-hidden />
                </Button>
              }
            >
              {Object.entries(SECTIONS).map(([kind, label]) => (
                <MenuCheck key={kind} checked={section.kind === kind} onChange={() => setSection(index, { kind: kind as Section["kind"] })}>
                  {label}
                </MenuCheck>
              ))}
              <MenuItem danger onSelect={() => removeSection(index, section)}>
                Remove section
              </MenuItem>
            </Menu>
          </div>
          <ul className="grid">
            {section.lines.map((line, n) => {
              const key = `${index}-${n}`;
              return (
                <li key={key}>
                  {open === key ? (
                    <LineForm
                      line={line}
                      onSave={(lines) => {
                        setLines(index, (now) => now.toSpliced(n, 1, ...lines));
                        setOpen(null);
                      }}
                      onRemove={() => removeLine(index, n, line)}
                    />
                  ) : (
                    <button
                      type="button"
                      onClick={() => setOpen(key)}
                      className={`flex min-h-11 w-full items-center gap-2 rounded-control py-1.5 text-left hover:bg-line/50 lg:min-h-8 print:min-h-0 print:py-0.5 ${line.kind === "entry" ? "font-semibold" : ""} ${line.kind === "entry" && n > 0 ? "print:mt-2" : ""}`}
                    >
                      <span className="sr-only">Correct this line: </span>
                      {line.kind === "bullet" && (
                        <span aria-hidden className="self-start pl-1">
                          •
                        </span>
                      )}
                      <span className="min-w-0" dir="auto">
                        {line.text}
                      </span>
                    </button>
                  )}
                </li>
              );
            })}
          </ul>
          <Button
            look="quiet"
            className="-ml-4 justify-self-start text-muted print:hidden"
            onClick={() => {
              const kind = section.lines.at(-1)?.kind ?? (section.kind === "experience" || section.kind === "projects" ? "entry" : "text");
              setLines(index, (lines) => [...lines, { id: null, kind, text: "" }]);
              setOpen(`${index}-${section.lines.length}`);
            }}
          >
            <Plus aria-hidden />
            Add a line
          </Button>
        </section>
      ))}
      <Button className="justify-self-start print:hidden" onClick={() => setSections((all) => [...all, { kind: "other", title: "", lines: [] }])}>
        Add a section
      </Button>
    </div>
  );
}

function LineForm({ line, onSave, onRemove }: { line: Line; onSave: (lines: Line[]) => void; onRemove: () => void }) {
  const [text, setText] = useState(line.text);
  const [kind, setKind] = useState(line.kind);
  const done = () => {
    const lines = splitLines({ ...line, kind }, text);
    if (lines.length) onSave(lines);
    else onRemove();
  };
  return (
    <div
      className="my-1 grid gap-2 rounded-control border border-field-line bg-surface p-3"
      onKeyDown={(event) => {
        if (event.key !== "Escape") return;
        event.stopPropagation();
        done();
      }}
    >
      <TextArea
        label="Text"
        autoFocus
        rows={Math.min(8, Math.max(2, Math.ceil(text.length / 60)))}
        value={text}
        placeholder="One line, or paste several"
        onChange={(e) => setText(e.target.value)}
      />
      <div className="flex flex-wrap items-center gap-2">
        <div role="group" aria-label="Show it as" className="flex gap-1">
          {Object.entries(LINES).map(([value, label]) => (
            <Button key={value} look="quiet" aria-pressed={kind === value} className="px-3 text-muted aria-pressed:bg-line/70 aria-pressed:text-ink" onClick={() => setKind(value as Line["kind"])}>
              {label}
            </Button>
          ))}
        </div>
        <span className="flex-1" />
        <Button look="quiet" className="text-danger" onClick={onRemove}>
          Remove
        </Button>
        <Button onClick={done}>Done</Button>
      </div>
    </div>
  );
}

const CONTACT = [
  { name: "name", label: "Name", max: 200 },
  { name: "email", label: "Email", max: 320 },
  { name: "phone", label: "Phone", max: 50 },
  { name: "location", label: "Place", max: 200 },
] as const;

function Contact({ data: { contact }, update }: Props) {
  const change = (values: Partial<ResumeData["contact"]>) => update((now) => ({ ...now, contact: { ...now.contact, ...values } }));
  const [links, setLinks] = useState(contact.links.join("\n"));
  const saved = contact.links.join("\n");
  useEffect(() => setLinks((now) => (now.trim() === saved ? now : saved)), [saved]);
  const line = [contact.name, contact.email, contact.phone, contact.location].filter(Boolean).join(", ");
  return (
    <>
      <Disclosure
        className="print:hidden"
        open={!line || undefined}
        label={
          <>
            <span className="font-semibold">Contact details</span> <span className="text-small font-normal text-muted">{line || "Nothing yet"}</span>
          </>
        }
      >
        <div className="grid gap-3 pt-2 md:grid-cols-2">
          {CONTACT.map(({ name, label, max }) => (
            <TextField key={name} label={label} maxLength={max} value={contact[name]} onChange={(e) => change({ [name]: e.target.value })} />
          ))}
          <TextArea
            label="Links"
            className="md:col-span-2"
            rows={2}
            hint="One on each line"
            value={links}
            onChange={(e) => {
              setLinks(e.target.value);
              change({ links: e.target.value.split("\n").slice(0, 10) });
            }}
          />
          <p className="text-small text-muted md:col-span-2">These are for you only. AI never gets them.</p>
        </div>
      </Disclosure>
      <div className="hidden print:block">
        <p className="text-title font-semibold">{contact.name}</p>
        <p>{[contact.email, contact.phone, contact.location, ...contact.links].filter(Boolean).join(" | ")}</p>
      </div>
    </>
  );
}

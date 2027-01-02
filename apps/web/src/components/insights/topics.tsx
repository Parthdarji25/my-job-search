import Link from "next/link";

import { type Insights, plural } from "@/lib/insights";

import { buttonStyles } from "../ui/button";
import { Split, Swatch } from "./split";

type Topic = Insights["most_asked"][number];

const PARTS = [
  { id: "good", label: "Good", color: "var(--chart)" },
  { id: "okay", label: "Okay", color: "var(--chart-okay)" },
  { id: "poor", label: "Poor", color: "var(--chart-poor)" },
  { id: "unrated", label: "Not rated", color: "var(--field-line)" },
] as const;

const counts = ({ asked, good, okay, poor }: Topic) => ({ good, okay, poor, unrated: asked - good - okay - poor });
const bank = (topic: string) => `/questions?${new URLSearchParams({ topic })}`;

/** Every topic with its questions. A longer line means more questions, and the colors say how they went. */
export function MostAsked({ topics }: { topics: Topic[] }) {
  const most = Math.max(...topics.map((topic) => topic.asked));
  return (
    <div className="grid gap-3">
      <ul aria-label="Colors" className="flex flex-wrap gap-x-4 gap-y-1 text-small text-muted">
        {PARTS.map((part) => (
          <li key={part.id} className="flex items-center gap-1.5">
            <Swatch color={part.color} />
            {part.label}
          </li>
        ))}
      </ul>
      <ul>
        {topics.map((topic) => (
          <li key={topic.topic} className="grid gap-1.5 border-b border-line py-3 text-small lg:py-2.5">
            <div className="flex justify-between gap-4">
              <TopicLink topic={topic.topic} />
              <span className="shrink-0 tabular-nums">{plural(topic.asked, "question")}</span>
            </div>
            <Split parts={PARTS.map((part) => ({ ...part, value: counts(topic)[part.id] }))} rest={most - topic.asked} />
            <span className="sr-only">{words(topic)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Where practice helps most. */
export function Weakest({ topics }: { topics: Topic[] }) {
  if (!topics.length) return <p className="text-small text-muted">No answer went badly so far. After an interview, note how each answer went: good, okay or poor.</p>;
  return (
    <div className="grid justify-items-start gap-4">
      <ul className="w-full">
        {topics.map((topic) => (
          <li key={topic.topic} className="flex flex-wrap justify-between gap-x-4 gap-y-0.5 border-b border-line py-3 text-small lg:py-2.5">
            <TopicLink topic={topic.topic} />
            <span className="text-muted">{words(topic)}</span>
          </li>
        ))}
      </ul>
      <Link href="/questions/practice" className={buttonStyles()}>
        Practice weak questions first
      </Link>
    </div>
  );
}

const TopicLink = ({ topic }: { topic: string }) => (
  <Link href={bank(topic)} className="min-w-0 font-medium underline-offset-2 hover:underline max-lg:-my-3 max-lg:py-3">
    {topic}
  </Link>
);

/** "2 poor, 1 okay, 3 good" */
const words = (topic: Topic) =>
  [...PARTS]
    .reverse()
    .filter((part) => part.id !== "unrated" && counts(topic)[part.id])
    .map((part) => `${counts(topic)[part.id]} ${part.label.toLowerCase()}`)
    .join(", ") || "Not rated yet";

import Link from "next/link";

import type { Insights } from "@/lib/insights";
import { plural, share } from "@/lib/insights";

import { Split } from "./split";

type Source = Insights["sources"][number];
type Resume = Insights["resumes"][number];

export interface Group {
  key: string;
  name: string;
  href?: string;
  results: Source | Resume;
}

export const sourceGroups = (rows: Source[]): Group[] =>
  rows.map((results) => ({
    key: results.name ?? `others-${results.combined}`,
    name: results.name ?? (results.combined ? `${results.combined} other places` : "Not written down"),
    href: results.name ? `/applied?${new URLSearchParams({ source: results.name })}` : undefined,
    results,
  }));

export const resumeGroups = (rows: Resume[]): Group[] =>
  rows.map((results) => {
    let name = results.name ?? "No resume chosen";
    if (results.combined) name = `${results.combined} other resumes`;
    else if (results.tailored) name = results.name ? `${results.name}, tailored` : "Tailored, from a deleted resume";
    return { key: `${results.id}-${results.tailored}-${results.combined}`, name, href: results.id ? `/resumes/${results.id}` : undefined, results };
  });

/** A table on wide screens. On a phone every row is two lines of text, because five columns do not fit. */
export function Groups({ first, groups }: { first: string; groups: Group[] }) {
  return (
    <>
      <table className="hidden w-full text-small sm:table">
        <thead>
          <tr className="border-b border-line text-left text-muted">
            <th className="py-2 pr-4 font-medium">{first}</th>
            <th className="w-20 py-2 pl-3 text-right font-medium">Applied</th>
            <th className="w-28 py-2 pl-3 text-right font-medium">Answered</th>
            <th className="w-24 py-2 pl-3 text-right font-medium">Interviews</th>
            <th className="w-16 py-2 pl-3 text-right font-medium">Offers</th>
          </tr>
        </thead>
        <tbody>
          {groups.map(({ key, results, ...group }) => (
            <tr key={key} className="border-b border-line">
              <th scope="row" className="grid gap-1.5 py-2.5 pr-4 text-left font-normal">
                <Name {...group} />
                <Answers results={results} />
              </th>
              <td className="py-2.5 pl-3 text-right align-top">{results.applied.toLocaleString()}</td>
              <td className="py-2.5 pl-3 text-right align-top whitespace-nowrap">
                {results.answered.toLocaleString()} <span className="text-muted">({share(results.answered, results.applied)})</span>
              </td>
              <td className="py-2.5 pl-3 text-right align-top">{results.interviews.toLocaleString()}</td>
              <td className="py-2.5 pl-3 text-right align-top">{results.offers.toLocaleString()}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <ul className="sm:hidden">
        {groups.map(({ key, results, ...group }) => (
          <li key={key} className="grid gap-1.5 border-b border-line py-3">
            <Name {...group} />
            <Answers results={results} />
            <span className="text-small text-muted">
              {results.answered.toLocaleString()} of {results.applied.toLocaleString()} answered ({share(results.answered, results.applied)}), {plural(results.interviews, "interview")},{" "}
              {plural(results.offers, "offer")}
            </span>
          </li>
        ))}
      </ul>
    </>
  );
}

const Name = ({ name, href }: Pick<Group, "name" | "href">) =>
  href ? (
    <Link href={href} className="justify-self-start font-medium underline-offset-2 hover:underline max-sm:-my-2.5 max-sm:py-2.5">
      {name}
    </Link>
  ) : (
    <span className="text-muted">{name}</span>
  );

/** The filled part of the line is the share that got an answer. */
const Answers = ({ results: { applied, answered } }: Pick<Group, "results">) => (
  <Split
    parts={[
      { label: "Answered", value: answered, color: "var(--chart)" },
      { label: "No answer", value: applied - answered, color: "var(--line)" },
    ]}
  />
);

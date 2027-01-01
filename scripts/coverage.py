"""Coverage table tool: seed rows from both prompts, set a status, show totals.

seed: every table row, bullet, checkbox and paragraph becomes one row, so nothing is missed.
set:  python scripts/coverage.py set ID[,ID...] STATUS "evidence"
      python scripts/coverage.py set < file, one "ID,ID | STATUS | evidence" on each line
sum:  totals by phase and status
"""

import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "COVERAGE.md"
STATUSES = ("not started", "done", "partial", "not verified live", "blocked")
# Section heading -> (ID prefix, phase where the work lands).
PART1 = {
    "Objective": ("OBJ", 5), "Working rules (read first)": ("RULE", 0), "Stack (fixed)": ("STACK", 1),
    "Architecture": ("ARCH", 1), "Repository layout": ("LAYOUT", 1),
    "Free-tier constraints you MUST design for": ("FREE", 1), "AI models and backups": ("AIR", 4),
    "Data and hosting backups": ("BAK", 5), "Job fetching": ("JOB", 3), "Features (v1)": ("FEAT", 2),
    "Main focus: backend and AI": ("FOCUS", 4), "Service layer": ("SVC", 2),
    "Edge cases you MUST handle": ("EDGE", 2), "Agent design": ("AGT", 4), "Data model": ("DATA", 1),
    "Security": ("SEC", 1), "Design": ("DES", 2), "Teaching mode": ("TEACH", 1),
    "Learning website (`apps/learn`)": ("LEARN", 0), "Claude Code project setup (Phase 0)": ("SETUP", 0),
    "Phases": ("PHASE", 0), "Documentation to deliver": ("DOC", 5), "Acceptance criteria": ("ACC", 5),
    "Phase report format": ("REP", 5),
}
PART2 = {
    "Objective": ("P2OBJ", 10), "Before you start": ("P2PRE", 6), "Rules for this part": ("P2RULE", 6),
    "Phase 6: GenAI features in the app": ("P6", 6), "Phase 7: Full-stack features in the app": ("P7", 7),
    "Phase 8: Backend and data labs": ("P8", 8), "Phase 9: DevOps labs": ("P9", 9),
    "Phase 10: AI model labs": ("P10", 10), "Learning site additions": ("P2LEARN", 10),
    "Acceptance criteria": ("P2ACC", 10),
}
FEATURE_PHASE = {"Discover": 3, "AI": 4, "Insights and account": 5}
EDGE_PHASE = {"Jobs": 3, "AI": 4, "Auth": 2, "Account": 4}


def rows(path: Path, sections: dict[str, tuple[str, int]]) -> list[tuple[str, str, int]]:
    found: list[tuple[str, str, int]] = []
    counts: Counter[str] = Counter()
    section, group, fenced, header_next = "", "", False, True
    lines = path.read_text(encoding="utf-8").splitlines()
    for index, raw in enumerate(lines):
        line = raw.strip()
        if line.startswith("```"):
            fenced = not fenced
            continue
        heading = re.match(r"#{2,3} (.+)", line)
        if heading and not fenced:
            section, group = heading[1], ""
            if section not in sections:
                raise SystemExit(f"Unmapped section: {section}")
            continue
        if not line or not section or line.startswith("# "):
            continue
        prefix, phase = sections[section]
        if fenced:
            # Diagrams are covered by DOC rows; layout listings are requirements.
            if "-->" in line or line.startswith("flowchart") or line == "end":
                continue
            text = line
        elif line.startswith("|"):
            following = lines[index + 1].strip() if index + 1 < len(lines) else ""
            if re.match(r"^\|[-| ]+\|$", line) or re.match(r"^\|[-| ]+\|$", following):
                continue
            text = " / ".join(cell.strip() for cell in line.strip("|").split("|"))
        else:
            label = re.match(r"\*\*([^*]+?)\*\*", line)
            if label and section == "Features (v1)":
                group = label[1].rstrip(":")
                if line.endswith("**"):
                    continue
            text = re.sub(r"^(- \[ \] |- |\d+\. )", "", line)
        if section == "Features (v1)":
            phase = FEATURE_PHASE.get(group, 2)
            text = f"[{group}] {text}"
        if section == "Edge cases you MUST handle":
            phase = EDGE_PHASE.get(text.split(" / ")[0], 2)
        counts[prefix] += 1
        found.append((f"{prefix}-{counts[prefix]:02d}", text.replace("|", "/"), phase))
    return found


def parse() -> list[list[str]]:
    table = []
    for line in OUT.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 5 and re.match(r"^[A-Z0-9]+-\d+$", cells[0]):
            table.append(cells)
    return table


def write(table: list[list[str]]) -> None:
    done = Counter(row[3] for row in table)
    head = (
        "# Coverage\n\nEvery requirement in both prompts, its phase, its true status and the evidence. "
        "`scripts/coverage.py` maintains this file.\n\n"
        + " · ".join(f"{s}: {done[s]}" for s in STATUSES)
        + f" · total: {len(table)}\n\n| ID | Requirement | Phase | Status | Evidence |\n|---|---|---|---|---|\n"
    )
    OUT.write_text(head + "".join("| " + " | ".join(r) + " |\n" for r in table), encoding="utf-8", newline="\n")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    command = sys.argv[1]
    if command == "seed":
        if OUT.exists():
            raise SystemExit("docs/COVERAGE.md exists; refusing to overwrite statuses")
        seeded = rows(ROOT / "job-tracker-claude-code-prompt.md", PART1)
        seeded += rows(ROOT / "job-tracker-part-2-advanced-skills.md", PART2)
        write([[i, t, str(p), "not started", ""] for i, t, p in seeded])
    elif command == "set":
        changes = [sys.argv[2:5]] if len(sys.argv) > 2 else [x.split("|", 2) for x in sys.stdin if x.strip()]
        table = parse()
        for ids, status, evidence in ([part.strip() for part in change] for change in changes):
            wanted = ids.split(",")
            if status not in STATUSES or (status == "done" and not evidence):
                raise SystemExit(f"{ids}: unknown status, or 'done' without evidence")
            missing = set(wanted) - {r[0] for r in table}
            if missing:
                raise SystemExit(f"Unknown IDs: {sorted(missing)}")
            table = [[*r[:3], status, evidence.replace("|", "/")] if r[0] in wanted else r for r in table]
        write(table)
    for (phase, status), n in sorted(Counter((int(r[2]), r[3]) for r in parse()).items()):
        print(f"phase {phase}: {status} {n}")


if __name__ == "__main__":
    main()

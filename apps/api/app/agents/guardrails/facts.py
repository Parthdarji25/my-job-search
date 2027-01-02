"""Checks in code that a sentence about a person says nothing their resume does not say.

A model can be told not to invent things, but only code can make sure. The check is strict on purpose: a true sentence
that it cannot confirm is left out and shown to the person, who knows better.
"""

import re
from collections.abc import Iterable, Sequence

from app.agents.guardrails.words import (
    ASKS,
    CLAIMED,
    COUNTS,
    DEED,
    EMPLOYER_FIRST,
    FACT,
    GAINS,
    HABIT,
    HAPPENED,
    LEARNS,
    PERSON,
    PLAIN,
    PLAN,
    PLANNED,
    POLITE,
    PROVEN,
    REWORDING,
    STARTS,
    WISH,
    YEARS,
    stem,
)
from app.core.skills import find_skills
from app.core.text import normalize
from app.services.resumes import SafeLine

SCALES = {
    "k": 1e3, "hundred": 1e2, "thousand": 1e3, "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "m": 1e6, "mn": 1e6,
    "million": 1e6, "crore": 1e7, "crores": 1e7, "bn": 1e9, "billion": 1e9,
}  # fmt: skip
UNITS = {"%": "%", "percent": "%", "per cent": "%", "x": "x", "times": "x"}
NUMBER = re.compile(
    rf"(?<![A-Za-z\d.])(\d[\d,]*(?:\.\d+)?)\s*(%|(?:{'|'.join([*SCALES, *list(UNITS)[1:]])})(?![A-Za-z]))?", re.I
)
NUMBER_WORDS = {word: str(value) for value, word in enumerate(COUNTS, 2)} | {
    "dozen": "12", "thirty": "30", "forty": "40", "fifty": "50", "sixty": "60", "ninety": "90", "a decade": "10",
}  # fmt: skip
NUMBER_WORDS |= {
    f"{one} {scale}": f"1 {scale}" for one in ("a", "one") for scale in ("hundred", "thousand", "million", "billion")
}
NUMBER_WORD = re.compile(rf"\b({'|'.join(NUMBER_WORDS)})\b", re.I)
VAGUE = re.compile(
    r"\b(dozens|hundreds|thousands|millions|billions|decades|half|halved|doubled|twice|tripled|quadrupled)\b", re.I
)

WORD = re.compile(r"(?<!\w)[^\W\d_][\w+#.]*")
SENTENCE_START = re.compile(r"(?:^|[.!?:;\n•]\s+|[\"“(]\s*)$")
# Capital letters that say nothing about a person.
USUAL = {"i", "api", "apis", "ui", "it", "ok", "cv", "pdf"}
LONG_ENTRIES = {"experience", "projects", "education", "certificates"}

NO_SOURCE = "nothing in your resume says this"
OTHER_SOURCE = "the lines it names say something else"


def numbers(text: str) -> set[tuple[float, str]]:
    """Every amount in a text, so "two million", "2M" and "2,000,000" are the same, and "30%" is not "30"."""
    digits_only = NUMBER_WORD.sub(lambda match: NUMBER_WORDS[match.group().lower()], text)
    found = set()
    for digits, unit in NUMBER.findall(digits_only):
        unit = unit.lower()
        found.add((float(digits.replace(",", "")) * SCALES.get(unit, 1), UNITS.get(unit, "")))
    return found


def _shown(number: tuple[float, str]) -> str:
    return f"{number[0]:,.10g}{number[1]}"


def names(text: str) -> list[str]:
    """Words that look like names: a capital letter inside a sentence, or anywhere but at the start of a word."""
    found = []
    for match in WORD.finditer(text):
        word = match.group().rstrip(".")
        starts = bool(SENTENCE_START.search(text[max(0, match.start() - 20) : match.start()]))
        inner = any(letter.isupper() for letter in word[1:])
        if word.casefold() not in USUAL and (inner or (word[0].isupper() and not starts)):
            found.append(word)
    return list(dict.fromkeys(found))


def first_name(sentence: str, common: str) -> list[str]:
    """The first word when it is probably a name, as in "Google hired me".

    Every sentence starts with a capital letter, so this is a name only when it is neither a usual first word nor
    written small anywhere in `common`, which holds the resume and the job.
    """
    match = WORD.match(sentence.lstrip("\"'\u201c("))
    word = match.group().rstrip(".") if match else ""
    small = word.casefold()
    usual = small in STARTS | USUAL or small.endswith(("ing", "ed", "ly")) or stem(small) in PLAIN | REWORDING
    if not word[:1].isupper() or usual or re.search(rf"(?<!\w){re.escape(small)}", common):
        return []
    return [word]


def says(text: str, word: str) -> bool:
    """Whether a text has this word, in any case and with or without an "s" at the end."""
    plain = re.escape(word.removesuffix("s") if word[:-1].isupper() else word)
    return bool(re.search(rf"(?<!\w){plain}s?(?!\w)", text, re.I))


def without_title(sentence: str, title: str) -> str:
    """A sentence without the job it applies for, so "the role of Senior Engineer" says nothing about the person.

    "I was a Senior Engineer" keeps the words, because there they are a claim.
    """
    if not title.strip():
        return sentence
    name, job = re.escape(title.strip()), r"(?:role|position|job|post|opening)"
    before = rf"(?:{job} (?:of|as)|appl(?:y|ying|ication) (?:for|as))(?: (?:an?|the|your))? {name}"
    return re.sub(rf"\b(?:{before}\b|{name}(?= {job}\b))", " ", sentence, flags=re.I)


def strong_words(claim: str, proof: str) -> list[str]:
    """Words such as "led", "expert" or "award" that need a word of the same kind in the proof."""
    found = []
    for label, pattern in CLAIMED.items():
        if (word := pattern.search(claim)) and not PROVEN[label].search(proof):
            found.append(f"“{word.group()}”" if label != "a team" else "a team")
    return found


def meaning(text: str) -> dict[str, str]:
    """The words that carry the meaning of a text, by their stem."""
    words = (word for word in normalize(text).split() if len(word) > 3 and not word.isdigit())
    return {key: word for word in words if (key := stem(word)) not in PLAIN}


def borrowed(claim: str, proof: str, job: str) -> list[str]:
    """Words that a claim took from the job and that its proof does not have."""
    proven, wanted = meaning(proof), meaning(job)
    return [word for key, word in meaning(claim).items() if key in wanted and key not in proven]


# region: to-confirm
def to_confirm(claim: str, proof: str, job: str = "", resume: str = "") -> list[str]:
    """Words of a claim that its proof does not have, such as "fraud" in "I designed the fraud checks".

    Such a word can be another name for the same work, or something the person never did. Code cannot tell the two
    apart, so the person is asked. A word that only says the same differently, such as "application" for "service",
    or that stands elsewhere in the resume, is a question only when the job asks for it.
    """
    proven, wanted = meaning(proof), meaning(job)
    fine = REWORDING | meaning(resume).keys()
    polite = POLITE if WISH.search(claim) else frozenset[str]()
    return [
        word
        for key, word in meaning(claim).items()
        if key not in proven and key not in polite and (key in wanted or key not in fine)
    ]


# endregion: to-confirm


# region: unsupported
def unsupported(
    claim: str, proof: str, *, known_names: str = "", title: str = "", wishes: Iterable[str] = ()
) -> list[str]:
    """What a claim says that its proof does not: amounts, skills, names and strong words. Empty means supported.

    `known_names` is for names that prove nothing about the person, such as the company they write to, and `title` for
    the job they apply for. `wishes` are the skills that the job asks for, which our own list of skills may not have.
    """
    found = [_shown(number) for number in sorted(numbers(claim) - numbers(proof))]
    vague = {word.lower() for word in VAGUE.findall(claim)} - {word.lower() for word in VAGUE.findall(proof)}
    found += sorted(vague)
    proven = set(find_skills(proof, 200))
    named = [*find_skills(claim, 200), *(wish for wish in wishes if says(claim, wish) and not says(proof, wish))]
    skills = [skill for skill in named if skill not in proven and not says(known_names, skill)]
    found += skills
    for name in names(claim):
        if not says(f"{proof}\n{known_names}", name) and not any(says(skill, name) for skill in [*skills, *proven]):
            found.append(name)
    return list(dict.fromkeys(found + strong_words(without_title(claim, title), proof)))


# endregion: unsupported


def about_the_person(sentence: str) -> bool:
    """Whether a sentence of a letter talks about the writer, so it needs a line of the resume."""
    return bool(PERSON.search(sentence))


def only_a_wish(sentence: str) -> bool:
    """Whether it says only what the writer hopes for, and nothing that they did, know or have."""
    return bool(WISH.search(sentence)) and not (FACT.search(sentence) or HABIT.search(sentence))


def only_a_plan(sentence: str) -> bool:
    """Whether a spoken answer says here what the person would do, and nothing that they did."""
    told = FACT.search(sentence) or HABIT.search(sentence) or HAPPENED.search(sentence)
    return bool(PLANNED.search(sentence)) and not told


def about_the_employer(sentence: str, company: str = "") -> bool:
    """Whether a sentence speaks about the employer from its first words, and does not praise the writer on the way."""
    named = re.match(rf"\W*(?:(?:at|for|in|with|from) )?{re.escape(company)}\b", sentence, re.I) if company else None
    if about_the_person(sentence) or not (named or EMPLOYER_FIRST.match(sentence)) or GAINS.search(sentence):
        return False
    return bool(ASKS.search(sentence)) or not YEARS.search(sentence)


def worked_there(sentence: str, company: str) -> bool:
    """Whether a sentence says that the writer worked for the company they write to: "I built it at Tidewater"."""
    jobs = "".join(f"(?<!{word} )" for word in ("role", "position", "job", "opening", "post", "team", "here"))
    place = rf"{jobs}\b(?:at|for|with|from|within|inside|joined|left) (?:the )?{re.escape(company)}\b"
    return bool(company and re.search(place, sentence, re.I))


# region: unproven
def unproven(
    sentence: str,
    ids: Iterable[str],
    facts: "ResumeFacts",
    *,
    employer: str = "",
    company: str = "",
    known_names: str = "",
    title: str = "",
    own_words: str = "",
    general: bool = False,
    wishes: Iterable[str] = (),
) -> list[str]:
    """What a whole sentence says that nothing proves. Empty means that it may stay.

    A sentence about the employer may repeat the job text. With `general`, a sentence may explain how something works,
    when it cites nothing and tells nothing that happened. Every other sentence is about the person, so it needs a line
    of their resume or their own words, unless it only says what they hope for.
    """
    ids = list(ids)
    proof = "\n".join(part for part in (facts.cited(ids), own_words) if part)
    if about_the_employer(sentence, company):
        return unsupported(sentence, f"{employer}\n{proof}", known_names=known_names, title=title)
    if general and not ids and not (about_the_person(sentence) or DEED.match(sentence) or HAPPENED.search(sentence)):
        return []
    claim, wish = sentence, only_a_wish(sentence)
    if wish:
        claim = PLAN.sub(" ", sentence)
        proof = f"{proof}\n{employer}" if LEARNS.search(sentence) else proof
    elif not proof and WISH.search(sentence):
        # "I would like to show how my experience with Python can help" names no line, but any line may prove it.
        proof = facts.text
    missing = unsupported(claim, proof, known_names=known_names, title=title, wishes=wishes)
    if not wish and worked_there(sentence, company) and not says(proof, company):
        missing.append(company)
    hidden = first_name(sentence, f"{facts.text}\n{employer}\n{own_words}")
    missing += [name for name in hidden if not says(f"{proof}\n{known_names}", name)]
    if missing or wish:
        return missing
    if not proof:
        return [NO_SOURCE]
    # Three new words or more, and most of the sentence: the lines are about something else.
    new = to_confirm(sentence, f"{proof}\n{known_names}")
    if len(new) < 3 or 2 * len(new) <= len(meaning(sentence)):
        return []
    return [OTHER_SOURCE if ids else NO_SOURCE]


# endregion: unproven


class ResumeFacts:
    """The lines of a resume, and which of them belong to the same job or project."""

    def __init__(self, lines: Sequence[SafeLine]) -> None:
        self.lines = {line.id: line for line in lines}
        self._entry: dict[str, str] = {}
        section, head = "", ""
        for line in lines:
            if line.section != section or line.kind == "entry":
                section, head = line.section, line.id
            self._entry[line.id] = head

    @property
    def text(self) -> str:
        """Everything that the resume says."""
        return "\n".join(line.text for line in self.lines.values())

    def known(self, ids: Iterable[str]) -> list[str]:
        """The cited IDs that exist, in order and once each."""
        return [line_id for line_id in dict.fromkeys(ids) if line_id in self.lines]

    def cited(self, ids: Iterable[str]) -> str:
        """The text of cited lines, each with the line that names its employer or project."""
        wanted = dict.fromkeys(part for line_id in self.known(ids) for part in (self._entry[line_id], line_id))
        return "\n".join(self.lines[line_id].text for line_id in wanted)

    def proof_for_edit(self, line_id: str, ids: Iterable[str]) -> str:
        """What a new wording of a line may say.

        A line about one job may use only facts of that job. A skill from the skills section, or a number from another
        job, would tell a reader something that did not happen there.
        """
        cited = [line_id, *self.known(ids)]
        if self.lines[line_id].section in LONG_ENTRIES:
            cited = [other for other in cited if self._entry[other] == self._entry[line_id]]
        return self.cited(cited)

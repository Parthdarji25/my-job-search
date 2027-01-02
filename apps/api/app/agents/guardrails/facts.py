"""Checks in code that a sentence about a person says nothing their resume does not say.

A model can be told not to invent things, but only code can make sure. The check is strict on purpose: a true sentence
that it cannot confirm is left out and shown to the person, who knows better.
"""

import re
from collections.abc import Iterable, Sequence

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
WORDS = (
    "two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen "
    "nineteen twenty"
).split()
NUMBER_WORDS = {word: str(value) for value, word in enumerate(WORDS, 2)} | {
    "dozen": "12", "thirty": "30", "forty": "40", "fifty": "50", "sixty": "60", "ninety": "90", "a hundred": "100"
}  # fmt: skip
NUMBER_WORD = re.compile(rf"\b({'|'.join(NUMBER_WORDS)})\b", re.I)
VAGUE = re.compile(
    r"\b(dozens|hundreds|thousands|millions|billions|half|halved|doubled|twice|tripled|quadrupled)\b", re.I
)

# A word of a group in the claim needs a word of the same group in the resume.
CLAIMS = {
    "led": r"led|heads?|headed|heading|spearhead\w*|supervis\w+|lead(?=s? (a|the|our|an)\b)|leading(?= (a|the|an)\b)",
    "managed": r"manag(ed?|es|ing|ers?|ement)|oversaw|oversee\w*|directed",
    "a team": r"(?<!your )(?<!your whole )(?<!the )teams?|cross-functional|stakeholders?|direct reports",
    "taught others": r"mentor\w*|coach\w*|trained|training|onboard\w*|taught",
    "a better result": (
        r"improv(ed|ing)|increas(ed|ing)|reduc(ed|ing|tion)|decreas(ed|ing)|boost(ed|ing)|grew|growing|saved|saving|cut|"
        r"cutting|lower(ed|ing)|accelerat(ed|ing)|optimi[sz](ed|ing)|streamlin(ed|ing)|enhanc(ed|ing)|sped up|speeding|"
        r"faster|maximi[sz](ed|ing)|minimi[sz](ed|ing)"
    ),
    "an award or certificate": r"award\w*|won|prize\w*|certifi\w+|promoted|promotion|patent\w*|published",
    "an expert level": (
        r"experts?|expertise|fluent|proficien\w+|master(ed|y)|extensive|world[- ]class|award-winning|highly skilled|"
        r"deep (knowledge|experience|understanding)|proven|seasoned"
    ),
    "founded": r"founded|founder|co-?founded|pioneered|established",
    "a job level": r"senior|principal|chief|head of|director|architect|staff(?= (engineer|developer))",
}
PATTERNS = {name: re.compile(rf"\b(?:{pattern})\b", re.I) for name, pattern in CLAIMS.items()}

WORD = re.compile(r"(?<!\w)[^\W\d_][\w+#.]*")
SENTENCE_START = re.compile(r"(?:^|[.!?:;\n•]\s+|[\"“(]\s*)$")
# Capital letters that say nothing about a person.
USUAL = {"i", "api", "apis", "ui", "it", "ok", "cv", "pdf"}
LONG_ENTRIES = {"experience", "projects", "education", "certificates"}

PERSON = re.compile(
    r"\b(?:I|us)\b|(?i:\b(my|me|myself|mine|we|our|ours|candidate|applicant|experience[ds]?|background|expertise|skilled|"
    r"qualified)\b)"
)
EMPLOYER = re.compile(r"\b(you|yours?|(the|this) (role|position|job|company))\b", re.I)
# "Built a service" is about the writer too, although it has no "I".
DEED = re.compile(r"\W*(?!indeed)(\w+ed|built|led|ran|wrote|made|won|grew|cut|took|drove|taught|began|gave)\b", re.I)
# "Every query was faster after that" tells what happened, so it is no explanation of how something works.
HAPPENED = re.compile(r"\b(was|were|had|did|became|went|got|ran|fell|rose|grew|dropped|took|worked)\b", re.I)
NO_SOURCE = "nothing in your resume says this"
WISH = re.compile(
    r"\b(would|hope|look(ing)? forward|like to|love to|apply(ing)?|application|interest(ed|s)?|excited|keen|happy|glad|"
    r"available|thank|welcome|drawn|eager|want(s|ed)?|please)\b",
    re.I,
)

ENDING = re.compile(r"(?<=\w{3})(?:ies|ing|ed|es|s|e|y)$")
# Words that say nothing about what a person has done, by their stem.
PLAIN = frozenset(
    ENDING.sub("", word)
    for word in (
        "able about above after again along also always among around ask because been before being best better between "
        "both come could daily each enough especially even every find first fit from gets give good great have having "
        "help here high into join just keep kind know known large last less like list look main make many match more "
        "most much must name need never next only onto other over part people person place plus position really role "
        "same several should show since small some such take than that their them then there these they thing think "
        "this those through time together under until upon used using very want well were what when where whether "
        "which while whole will wish with within without word work would year yours apis"
    ).split()
)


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
        starts = bool(SENTENCE_START.search(text[: match.start()]))
        inner = any(letter.isupper() for letter in word[1:])
        if word.casefold() not in USUAL and (inner or (word[0].isupper() and not starts)):
            found.append(word)
    return list(dict.fromkeys(found))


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
    for label, pattern in PATTERNS.items():
        if (word := pattern.search(claim)) and not pattern.search(proof):
            found.append(f"“{word.group()}”" if label != "a team" else "a team")
    return found


def meaning(text: str) -> dict[str, str]:
    """The words that carry the meaning of a text. The keys are rough stems, so "moved" and "moving" are the same."""
    words = (word for word in normalize(text).split() if len(word) > 3 and not word.isdigit())
    return {stem: word for word in words if (stem := ENDING.sub("", word)) not in PLAIN}


def borrowed(claim: str, proof: str, job: str) -> list[str]:
    """Words that a claim took from the job and that its proof does not have, such as "intensive" in "intensive care".

    Such a word can be another name for the same work, or a wish of the job that the person never did. Code cannot tell
    the two apart, so the person is asked.
    """
    proven, wanted = meaning(proof), meaning(job)
    return [word for stem, word in meaning(claim).items() if stem in wanted and stem not in proven]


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
    """Whether it says what the writer hopes for, not what they did."""
    return bool(WISH.search(sentence))


# region: unproven
def unproven(
    sentence: str,
    ids: Iterable[str],
    facts: "ResumeFacts",
    *,
    employer: str = "",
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
    if not about_the_person(sentence) and not DEED.match(sentence):
        if EMPLOYER.search(sentence):
            return unsupported(sentence, f"{employer}\n{proof}", known_names=known_names, title=title)
        if general and not ids and not HAPPENED.search(sentence):
            return []
    missing = unsupported(sentence, proof, known_names=known_names, title=title, wishes=wishes)
    return missing if missing or proof or only_a_wish(sentence) else [NO_SOURCE]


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

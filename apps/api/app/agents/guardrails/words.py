"""The word lists of the fact check: which words make a claim, and what a sentence is about."""

import re

from app.core.when import MONTH, WEEKDAY

COUNTS = (
    "two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen "
    "nineteen twenty"
).split()

# A word of a group in the claim needs a word of the same group in the resume.
CLAIMS = {
    "led": r"led|heads?|headed|heading|spearhead\w*|supervis\w+|lead(?=s? (a|the|our|an)\b)|leading(?= (a|the|an)\b)",
    "managed": r"manag(ed?|es|ing|ers?|ement)|oversaw|oversee\w*|directed",
    "a team": r"(?<!your )(?<!your whole )(?<!the )teams?|cross-functional|stakeholders?|direct reports",
    "taught others": r"mentor\w*|coach\w*|trained(?! me\b)|training|onboard\w*|taught(?! me\b)",
    "a better result": (
        r"improv(ed|ing)|increas(ed|ing)|reduc(ed|ing|tion)|decreas(ed|ing)|boost(ed|ing)|grew|growing|saved|saving|cut|"
        r"cutting|lower(ed|ing)|accelerat(ed|ing)|optimi[sz](ed|ing)|streamlin(ed|ing)|enhanc(ed|ing)|sped up|speeding|"
        r"faster|maximi[sz](ed|ing)|minimi[sz](ed|ing)"
    ),
    "an award or certificate": (
        r"award\w*|won(?!['\u2019]t)|prize\w*|certifi\w+|promoted|promotion|patent\w*|published"
    ),
    "an expert level": (
        r"experts?|expertise|fluent|proficien\w+|master(ed|y)|extensive|world[- ]class|award-winning|highly skilled|"
        r"deep (knowledge|experience|understanding)|proven|seasoned"
    ),
    "founded": r"founded|founder|co-?founded|pioneered|established",
    "a job level": r"senior|principal|chief|head of|director|architect|staff(?= (engineer|developer))",
}
# More words that prove a claim. A "Team Lead" has led, but "a lead time of two days" proves nothing.
PROOFS = {
    "led": (
        r"(?:team|tech|technical|project|squad|shift|group|engineering)[ -]lead|leader(?:s|ship)?|"
        r"(?-i:Lead)(?= (?-i:[A-Z]))"
    )
}
CLAIMED = {name: re.compile(rf"\b(?:{words})\b", re.I) for name, words in CLAIMS.items()}
PROVEN = {
    name: re.compile(rf"\b(?:{words}|{PROOFS[name]})\b", re.I) if name in PROOFS else CLAIMED[name]
    for name, words in CLAIMS.items()
}

PERSON = re.compile(
    r"\b(?:I|us)\b|(?i:\b(my|me|myself|mine|we|our|ours|candidate|applicant|experience[ds]?|background|expertise|skilled|"
    r"qualified)\b)"
)
# "Built a service" is about the writer too, although it has no "I".
DEED = re.compile(r"\W*(?!indeed)(\w+ed|built|led|ran|wrote|made|won|grew|cut|took|drove|taught|began|gave)\b", re.I)
# "Every query was faster after that" tells what happened, so it is no explanation of how something works.
HAPPENED = re.compile(
    r"\b(was|were|had|did|became|went|got|ran|fell|rose|grew|dropped|took|worked)\b"
    r"|\b(?:my|our) (?:[\w+#.-]+ ){1,2}\w{3,}ed\b",
    re.I,
)

# Only a sentence that speaks about the employer from its first words may rest on the job text.
EMPLOYER_FIRST = re.compile(
    r"\W*(?:(?:at|for|in|with|from|as) )?"
    r"(?:yours?|you|(?:the|this) (?:role|position|job|company|team|listing|opening))\b",
    re.I,
)
# These praise the writer all the same: "your team would gain ...", "this role is a good step after ten years of ...".
GAINS = re.compile(
    r"\b(?:would|could|can|will)\b(?:\W+\w+){0,2}?\W+(?:gain|get|benefit|profit|receive|hire|win|have)\b", re.I
)
YEARS = re.compile(r"\byears?\b", re.I)
ASKS = re.compile(
    r"\b(?:ask|require|need|want|look(?:ing)? for|seek|expect|mention|list|call for|prefer)(?:s|ed|ing)?\b", re.I
)

PAST = dict(
    pair.split("=")
    for pair in (
        "built=build wrote=write written=write taught=teach sold=sell drove=drive grew=grow grown=grow kept=keep "
        "brought=bring spoke=speak chose=choose held=hold made=make gave=give given=give took=take taken=take "
        "found=find began=begin spent=spend paid=pay sent=send bought=buy caught=catch dealt=deal drew=draw"
    ).split()
)

# What a job has that the writer likes. "What draws me to this role is the mix of Python and SQL" claims no skill.
LIKES = r"(draws?|attracts?|excites?|interests?) me|drawn|appeals? to me|caught my (eye|attention)"
# "I'd start small" is what someone would do. "I'd built it before" is what they had done.
I_WOULD = rf"\bI['\u2019]d (?!\w+ed\b|(?:{'|'.join(PAST)}|been|had|done|led|won|seen)\b)"
WISH = re.compile(
    r"\b(would|hope|look(ing)? forward|like to|love to|apply(ing)?|application|interest(ed|s)?|excited|keen|happy|glad|"
    rf"available|ready|can start|thank|welcome|eager|want(s|ed)?|please|{LIKES})\b|{I_WOULD}",
    re.I,
)
# What a spoken answer plans: "I would count the requests of one minute".
PLANNED = re.compile(rf"\b(would|might|should)\b|{I_WOULD}", re.I)
# The same words can tell what someone did again and again: "every week I would brief the board".
HABIT = re.compile(
    r"\b(?:every|each|whenever)\b.*\bI(?: would|['\u2019]d)\b(?! (?:like|love|be)\b)"
    r"|\bI(?: would|['\u2019]d) (?:often|always|usually|regularly|sometimes|frequently)\b|\bI used to\b",
    re.I,
)
# A wish can hide a claim: "I want you to know I hold a doctorate", "I would love to use my experience with Kafka".
FACT = re.compile(
    r"\bI(?:['\u2019]ve| hold| own| had| was| did| bring| speak| have(?! (?:read|seen|heard|followed|wanted|attached|"
    r"(?:a |some |any |no )?questions?)\b)| am (?:an?|the|used|skilled|experienced|certified|trained|licensed|"
    r"qualified|fluent))\b"
    r"|\bI (?:(?:also|then|once|first|often|later|already|recently) )*(?:\w{3,}ed|built|led|ran|wrote|made|won|grew|"
    r"cut|took|drove|taught|began|gave|kept|sold|held|met|brought|found|spent)\b"
    r"|\bmy (?:[\w+#.-]+ ){0,2}(?:experience|background|work|years?|career|training|skills?|knowledge|degree|studies|"
    r"projects?)(?= (?:with|in|of|as|on|at|from|for|includes?|covers?|is|was|are|were|has|have)\b)"
    r"|\bI(?:['\u2019]d| would) (?:say|argue|claim|(?:call|describe) myself)\b",
    re.I,
)
# "I look forward to learning Kafka" claims no skill.
LEARNS = re.compile(
    r"\b(learn(ing)?|explor(e|ing)|understand(ing)?|get(ting)? to know|(hear(ing)?|talk(ing)?|know|see) (more )?"
    rf"(about|how)|discuss(ing)?|{LIKES})\b",
    re.I,
)
# "From 1 March" and "in the next two weeks" are plans. In a wish they claim no amount.
PLAN = re.compile(
    rf"\b(?:\d{{1,2}}(?:st|nd|rd|th)?\s+)?(?:{'|'.join(MONTH)})\b(?:\s+\d{{1,2}}(?:st|nd|rd|th)?\b)?(?:,?\s+20\d\d\b)?"
    rf"|\b(?:{'|'.join(WEEKDAY)})\b"
    rf"|\b(?:\d+|an?|one|{'|'.join(COUNTS)})[\s-]+(?:minute|hour|day|week|month)s?\b(?!\s+(?:of|as)\b)",
    re.I,
)

ENDING = re.compile(r"(?<=\w{3})(?:ies|ing|ed|es|s|e|y|er|or|ion|ment)$")


def stem(word: str) -> str:
    """A rough stem, so "develop", "developed" and "developers" are the same, and "wrote" is "write"."""
    word = PAST.get(word, word)
    while (shorter := ENDING.sub("", word)) != word:
        word = shorter
    # "Shipped" leaves "shipp", and "ship" has to be the same.
    return word[:-1] if len(word) > 3 and word[-1] == word[-2] else word


def _stems(words: str) -> frozenset[str]:
    return frozenset(stem(word) for word in words.split())


# Words that say nothing about what a person has done.
PLAIN = _stems(
    "able about above after again along also always among around ask because been before being best better between "
    "both come could daily each enough especially even every find first fit from gets give good great have having "
    "help here high into join just keep kind know known large last less like list look main make many match more most "
    "much must name need never next only onto other over part people person place plus position really role same "
    "several should show since small some such take than that their them then there these they thing think this those "
    "through time together under until upon used using very want well were what when where whether which while whole "
    "will wish with within without word work would year yours apis "
    "background build career company complete confident create current currently deliver develop done employer "
    "everyone everything experience handle hour job knowledge minute month morning nobody nothing previous previously "
    "process produce provide recent recently run serve skill someone something spend start still task today week write "
    "actually case decide easily easy matter notice quick quickly right simple simply slow slowly sure wrong "
    "almost another anyone anything away became become came doing during early either else ever exactly going happen "
    "however itself late maybe myself ones perhaps quite rather reason said seen soon themselves therefore told true "
    "went"
)
# Words that only put the same fact differently. They count all the same when the job asks for them.
REWORDING = _stems(
    "accept across add allow already answer application apply back bring carefully catch change check clear code "
    "collect contain contribute design directly enable end ensure example feature finish focus gain goal implement "
    "improve include involve later learn live maintain mainly means move offer often open order own project reach "
    "receive regular regularly remove result return save send service ship software solution step store successfully "
    "support system talk tool turn usual"
)
# Words of a polite wish, such as "I would welcome the chance to discuss how my experience could help your team".
POLITE = _stems(
    "answer bring chance consideration contribute conversation convince discuss excited explain forward glad happy "
    "hear interest interview learn look meet opportunity question share show talk team tell thank welcome"
)
# Usual first words of a sentence. Any other one with a capital letter may be a name.
STARTS = frozenset(
    "a an the this that these those there here it its he she they we i you my our your his her their at in on as with "
    "for from to of by after before since while during when where what which who how why if because although though "
    "despite beyond besides outside inside within without through throughout under over between among alongside about "
    "above below across against along around behind near off onto up down out via per one both all each every any "
    "some many most much more few several no not nor now then today tomorrow later earlier soon once twice again also "
    "too so and but or yet still thus hence therefore however moreover furthermore finally first second third last "
    "next apart even just only please thank thanks yes whenever wherever whatever whether until like unlike given "
    "instead together meanwhile afterwards overall especially".split()
).union(COUNTS)

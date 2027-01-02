import asyncio
import uuid
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, tzinfo
from itertools import chain, pairwise
from statistics import median
from typing import NamedTuple, Protocol, get_args
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.applications import ApplicationRepository
from app.repositories.insights import InsightsRepository
from app.schemas.insights import (
    Insights,
    PathStage,
    Results,
    ResumeResults,
    SourceResults,
    StageReached,
    StageTime,
    TopicResults,
)

PATH: tuple[PathStage, ...] = get_args(PathStage)
RANK: dict[str, int] = {stage: step for step, stage in enumerate(PATH)}
MAX_ROWS = 8
MAX_TOPICS = 6

# How many applications of a group count for each column of `Results`.
Tally = Counter[str]
ResumeGroup = tuple[uuid.UUID | None, bool]


class StageEvent(Protocol):
    """One line of an application's history."""

    @property
    def kind(self) -> str: ...
    @property
    def to_stage(self) -> str | None: ...
    @property
    def created_at(self) -> datetime: ...


class Version(Protocol):
    """The part of a resume version that says where it comes from."""

    @property
    def name(self) -> str: ...
    @property
    def origin(self) -> str: ...
    @property
    def based_on_id(self) -> uuid.UUID | None: ...


class Stay(NamedTuple):
    """A stage an application was in. `since` is empty when nobody recorded the day it began."""

    stage: str
    since: date | None


@dataclass(frozen=True, slots=True)
class Progress:
    """How one application went. `columns` is empty for a job that was only saved."""

    stage: str
    path: list[Stay]
    furthest: int
    columns: list[str]
    source: str
    resume: ResumeGroup


# region: stays
def stays(events: Iterable[StageEvent], stage: str, applied_at: date | None, zone: tzinfo) -> list[Stay]:
    """The stages one application really went through, oldest first.

    A change that was undone did not happen, and a move backwards, such as from Interview to Applied, corrects an
    earlier one. A job that was added in a later stage was applied to before that, on the day the person gave.
    """
    happened: list[StageEvent] = []
    for event in events:
        if event.kind != "stage_undone":
            happened.append(event)
        elif happened and happened[-1].kind == "stage_changed":
            happened.pop()
    path: list[Stay] = []
    for event in happened:
        new, day = event.to_stage or stage, event.created_at.astimezone(zone).date()
        if event.kind != "stage_changed":
            # The first line says when a job was added here. Only Saved began on that day.
            path = [Stay(new, day if new == "saved" else None)]
            continue
        # Nothing comes after a rejection, so a later move takes it back.
        while path and RANK.get(path[-1].stage, 99) > RANK.get(new, 98):
            path.pop()
        if not path or path[-1].stage != new:
            path.append(Stay(new, day))
    path = path or [Stay(stage, None)]
    if path[-1].stage == "saved":
        return path
    saved = [stay for stay in path if stay.stage == "saved"]
    later = [stay for stay in path if stay.stage not in ("saved", "applied")]
    return [*saved, Stay("applied", applied_at), *later]


# endregion: stays


def columns_of(stage: str, furthest: int) -> list[str]:
    """The columns of `Results` that an application counts for. A rejection is an answer too."""
    found = ["applied"]
    if stage == "rejected" or furthest >= RANK["screening"]:
        found.append("answered")
    if furthest >= RANK["interview"]:
        found.append("interviews")
    if furthest >= RANK["offer"]:
        found.append("offers")
    return found


def days_between(start: date | None, end: date | None) -> int | None:
    """Whole days, or nothing when a day is unknown or the two are the wrong way round."""
    return (end - start).days if start and end and end >= start else None


def middle(days: Iterable[int | None]) -> tuple[int, float | None]:
    """How many of the values are known, and the one in the middle. A few very slow cases do not change it much."""
    known = [value for value in days if value is not None]
    return len(known), float(median(known)) if known else None


def resume_group(version_id: uuid.UUID | None, versions: Mapping[uuid.UUID, Version]) -> ResumeGroup:
    """The resume that a version was made from, and whether it was tailored for a job."""
    tailored = False
    while version_id and (version := versions.get(version_id)) and version.origin == "tailored":
        tailored, version_id = True, version.based_on_id
    return version_id, tailored


def largest[Key](groups: Mapping[Key, Tally]) -> tuple[list[tuple[Key, Tally]], Tally, int]:
    """The groups with the most applications, all others added up, and how many those are."""
    ordered = sorted(groups.items(), key=lambda group: -group[1]["applied"])
    # A last row for one single group would only hide its name.
    shown = len(ordered) if len(ordered) <= MAX_ROWS + 1 else MAX_ROWS
    rest: Tally = Counter()
    for _, tally in ordered[shown:]:
        rest.update(tally)
    return ordered[:shown], rest, len(ordered) - shown


def count(applied: Iterable[Progress]) -> Tally:
    return Counter(chain.from_iterable(one.columns for one in applied))


def stage_times(progress: Sequence[Progress], today: date) -> list[StageTime]:
    moved: defaultdict[str, list[int | None]] = defaultdict(list)
    waiting: defaultdict[str, list[int | None]] = defaultdict(list)
    for one in progress:
        for stay, following in pairwise(one.path):
            moved[stay.stage].append(days_between(stay.since, following.since))
        waiting[one.path[-1].stage].append(days_between(one.path[-1].since, today))
    found = []
    for stage in PATH[:-1]:
        (measured, days), (_, so_far) = middle(moved[stage]), middle(waiting[stage])
        here = len(waiting[stage])
        found.append(
            StageTime(stage=stage, measured=measured, median_days=days, waiting=here, waiting_median_days=so_far)
        )
    return found


def source_rows(applied: Iterable[Progress]) -> list[SourceResults]:
    """One row per source, whatever the spelling: the one used most gives the name."""
    groups: defaultdict[str, Tally] = defaultdict(Counter)
    spellings: defaultdict[str, Counter[str]] = defaultdict(Counter)
    for one in applied:
        key = one.source.casefold()
        groups[key].update(one.columns)
        spellings[key][one.source] += 1
    unknown = groups.pop("", None)
    top, rest, combined = largest(groups)
    rows = [SourceResults(name=spellings[key].most_common(1)[0][0], **tally) for key, tally in top]
    if combined:
        rows.append(SourceResults(name=None, combined=combined, **rest))
    if unknown:
        rows.append(SourceResults(name=None, **unknown))
    return rows


def resume_rows(applied: Iterable[Progress], versions: Mapping[uuid.UUID, Version]) -> list[ResumeResults]:
    groups: defaultdict[ResumeGroup, Tally] = defaultdict(Counter)
    for one in applied:
        groups[one.resume].update(one.columns)
    unknown = groups.pop((None, False), None)
    top, rest, combined = largest(groups)
    rows = [
        ResumeResults(id=key, name=versions[key].name if key else None, tailored=tailored, **tally)
        for (key, tailored), tally in top
    ]
    if combined:
        rows.append(ResumeResults(id=None, name=None, combined=combined, **rest))
    if unknown:
        rows.append(ResumeResults(id=None, name=None, **unknown))
    return rows


def weakness(topic: TopicResults) -> float:
    """The share of answers that went badly. One that went okay counts half."""
    return (topic.poor + topic.okay / 2) / max(1, topic.good + topic.okay + topic.poor)


class InsightsService:
    """Works out how the person's applications and interview questions go. It reads, and it stores nothing."""

    def __init__(self, db: AsyncSession) -> None:
        self.repo, self.applications = InsightsRepository(db), ApplicationRepository(db)

    async def overview(self, user_id: uuid.UUID) -> Insights:
        """Return the funnel, the answers, the days per stage, results by source and by resume, and the topics.

        Rules: only the person's own records count, without deleted ones; a later stage includes the earlier ones; a
        rejected or withdrawn application keeps the furthest stage it reached; an interview round shows that the
        company answered, even if the card was never moved; days are counted only between two known dates.
        """
        zone = ZoneInfo(await self.applications.timezone(user_id))
        versions = {version.id: version for version in await self.repo.resumes(user_id)}
        progress = await self._progress(user_id, zone, versions)
        applied = [one for one in progress if one.columns]
        silent = Counter(one.stage for one in applied if "answered" not in one.columns)
        asked = await self.repo.topics(user_id)
        topics = [
            TopicResults(topic=topic, asked=total, good=good, okay=okay, poor=poor)
            for topic, total, good, okay, poor in asked
            if topic
        ]
        weak = [topic for topic in topics if weakness(topic)]
        return Insights(
            tracked=len(progress),
            total=Results(**count(applied)),
            unanswered=silent["applied"],
            withdrawn_early=silent["withdrawn"],
            funnel=[
                StageReached(stage=stage, count=sum(one.furthest >= RANK[stage] for one in progress)) for stage in PATH
            ],
            times=stage_times(progress, datetime.now(zone).date()),
            sources=source_rows(applied),
            resumes=resume_rows(applied, versions),
            questions=sum(row[1] for row in asked),
            without_topic=sum(row[1] for row in asked if not row[0]),
            most_asked=sorted(topics, key=lambda t: (-t.asked, t.topic))[:MAX_TOPICS],
            weakest=sorted(weak, key=lambda t: (-weakness(t), -t.poor, -t.okay, t.topic))[:MAX_TOPICS],
        )

    async def _progress(
        self, user_id: uuid.UUID, zone: ZoneInfo, versions: Mapping[uuid.UUID, Version]
    ) -> list[Progress]:
        history: defaultdict[uuid.UUID, list[StageEvent]] = defaultdict(list)
        for event in await self.repo.stage_events(user_id):
            history[event.application_id].append(event)
        rounds: defaultdict[uuid.UUID, int] = defaultdict(int)
        for application_id, kind in await self.repo.rounds(user_id):
            rounds[application_id] = max(rounds[application_id], RANK["screening" if kind == "hr" else "interview"])
        found: list[Progress] = []
        for row in await self.repo.applications(user_id):
            if len(found) % 500 == 499:
                # Thousands of applications take a while. Other people's requests get their turn in between.
                await asyncio.sleep(0)
            path = stays(history[row.id], row.stage, row.applied_at, zone)
            furthest = max(RANK.get(stay.stage, 0) for stay in path)
            columns = []
            if row.stage != "saved":
                furthest = max(furthest, rounds[row.id])
                columns = columns_of(row.stage, furthest)
            source, resume = " ".join((row.source or "").split()), resume_group(row.resume_version_id, versions)
            found.append(Progress(row.stage, path, furthest, columns, source, resume))
        return found

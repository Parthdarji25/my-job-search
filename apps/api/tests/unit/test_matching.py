import pytest

from app.core.config import Settings
from app.core.places import in_place
from app.models import Job, Profile
from app.services.job_links import parse_job_link
from app.services.matching import MatchingService

service = MatchingService(Settings())


def profile(**values: object) -> Profile:
    base = {"skills": [], "target_roles": [], "target_locations": [], "seniority": None, "remote_ok": False}
    return Profile(**{**base, **values})


def job(**values: object) -> Job:
    return Job(**{"title": "Backend Engineer", "skills": [], "location": None, "remote": None, **values})


def score(person: Profile, listing: Job, similarity: float | None = None) -> int:
    return service.score(service.wishes(person), listing, similarity).score


def test_full_fit_and_no_fit() -> None:
    person = profile(
        skills=["python", "Postgres", "FastAPI", "k8s"],
        target_roles=["Backend Developer"],
        target_locations=["Bangalore"],
    )
    skills = ["Python", "PostgreSQL", "FastAPI", "Kubernetes"]
    assert score(person, job(skills=skills, location="Bengaluru, India")) == 100
    assert score(person, job(title="Nurse", skills=["SAP", "Excel", "R", "Dart"], location="Oslo")) == 0


def test_matched_and_missing_skills_keep_the_listing_order() -> None:
    wishes = service.wishes(profile(skills=["golang", "SQL"]))
    match = service.score(wishes, job(skills=["Kafka", "Go", "SQL", "Redis"]))
    assert (match.matched_skills, match.missing_skills) == (["Go", "SQL"], ["Kafka", "Redis"])
    assert match.parts.model_dump() == {"meaning": None, "skills": 50, "fit": None}
    assert match.score == 50


def test_thin_evidence_is_not_a_full_match() -> None:
    person = profile(skills=["Python"], target_roles=["Backend Engineer"])
    assert score(profile(skills=["Python"]), job(skills=["Python"])) == 25
    assert score(person, job(skills=[])) == 50
    many = [f"Skill {n}" for n in range(8)]
    assert score(profile(skills=many), job(skills=[*many, *(f"Other {n}" for n in range(12))])) == 100


def test_a_score_can_be_worked_out_again_from_what_is_shown() -> None:
    person = profile(skills=["Python", "SQL", "Go"], target_roles=["Backend Engineer"])
    match = service.score(service.wishes(person), job(skills=["Python", "SQL", "Go", "Kafka", "Redis", "AWS", "Java"]))
    assert (match.parts.skills, match.shares.skills, match.skills_for_full) == (43, 70, 7)
    assert (match.parts.fit, match.shares.fit) == (100, 30)
    assert (match.parts.meaning, match.shares.meaning) == (None, None)
    assert match.score == 60 == round(0.43 * 70 + 1.00 * 30)
    assert not match.held_back


def test_a_profile_without_skills_and_roles_gets_no_score() -> None:
    wishes = service.wishes(profile(target_locations=["Pune"], seniority="senior", remote_ok=True))
    assert service.score(wishes, job(remote=True, location="Pune, India", seniority="senior")) is None


def test_a_score_that_was_held_back_says_so() -> None:
    wishes = service.wishes(profile(skills=["Python"], target_roles=["Backend Engineer"]))
    match = service.score(wishes, job(skills=[]))
    assert (match.score, match.parts.fit, match.shares.fit, match.held_back) == (50, 100, 100, True)
    assert not service.score(wishes, job(title="Chef", skills=[])).held_back


def test_meaning_has_the_weight_from_the_settings() -> None:
    person = profile(skills=["Python", "SQL", "Go", "Redis"], target_roles=["Backend Engineer"])
    listing = job(skills=["Python", "SQL", "Go", "Redis"])
    assert score(person, listing, similarity=0.0) == 50
    assert score(person, listing, similarity=0.6) == 80
    only_skills = MatchingService(Settings(match_weight_meaning=0, match_weight_fit=0))
    assert only_skills.score(only_skills.wishes(person), listing, 0.0).score == 100


@pytest.mark.parametrize(
    ("wanted", "listed", "expected"),
    [("senior", "senior", 100), ("senior", "lead", 50), ("junior", "director", 0), ("mid", "senior", 50)],
)
def test_level_counts_by_distance(wanted: str, listed: str, expected: int) -> None:
    wishes = service.wishes(profile(skills=["Python"], seniority=wanted))
    assert service.score(wishes, job(seniority=listed)).parts.fit == expected


def test_remote_fits_anyone_who_accepts_it() -> None:
    person = profile(skills=["Python"], target_locations=["Pune"], remote_ok=True)
    assert service.score(service.wishes(person), job(remote=True, location="USA")).parts.fit == 100
    assert service.score(service.wishes(person), job(location="USA")).parts.fit == 0
    assert service.score(service.wishes(person), job(location=None)).parts.fit is None


def test_an_empty_profile_has_nothing_to_score() -> None:
    wishes = service.wishes(profile())
    assert not wishes.ready
    assert service.score(wishes, job(skills=["Python"])) is None


def test_places_have_several_names() -> None:
    assert in_place("Bengaluru, Karnataka", "bangalore") and in_place("Gurgaon", "India")
    assert in_place("Remote - India", "INDIA") and in_place("London, UK", "United Kingdom")
    assert not in_place("Indiana, USA", "India") and not in_place("Austin", "us")
    assert in_place("St. John's (NL)", "st. john's") and not in_place("Pune", ".*")


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://boards.greenhouse.io/acme/jobs/123?gh_jid=123", ("greenhouse", "acme", "123")),
        ("https://job-boards.eu.greenhouse.io/groww/jobs/4970739101", ("greenhouse", "groww", "4970739101")),
        ("https://boards.greenhouse.io/embed/job_app?for=acme&token=9", ("greenhouse", "acme", "9")),
        ("https://jobs.lever.co/acme/d94595e4-4b11/apply", ("lever", "acme", "d94595e4-4b11")),
        ("https://jobs.ashbyhq.com/Acme%20Co/188f905e-3f6f/application", ("ashby", "Acme%20Co", "188f905e-3f6f")),
        ("https://jobs.lever.co/acme", None),
        ("https://jobs.lever.co/../v1/secrets", None),
        ("https://jobs.lever.co/a..b/1", None),
        ("https://jobs.lever.co.evil.example/acme/1", None),
        ("https://www.linkedin.com/jobs/view/1", None),
        ("https://boards.greenhouse.io/acme/jobs/1%2F..%2F..%2Fx", None),
        ("https://boards.greenhouse.io/embed/job_app?for=acme/../x&token=9", None),
    ],
)
def test_only_known_job_links_are_read(url: str, expected: tuple[str, str, str] | None) -> None:
    assert parse_job_link(url) == expected

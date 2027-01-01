"""Every source, its rules, and how a run builds its adapters."""

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.core.config import Settings
from app.sources.adzuna import Adzuna
from app.sources.arbeitnow import Arbeitnow
from app.sources.ashby import Ashby
from app.sources.base import Source, SourceInfo
from app.sources.greenhouse import Greenhouse
from app.sources.http import SourceClient
from app.sources.lever import Lever
from app.sources.remotive import Remotive

BOARDS: dict[str, type[Greenhouse] | type[Lever] | type[Ashby]] = {
    "greenhouse": Greenhouse,
    "lever": Lever,
    "ashby": Ashby,
}
SOURCES: dict[str, type[Source]] = {
    **BOARDS,
    "arbeitnow": Arbeitnow,
    "adzuna": Adzuna,
    "remotive": Remotive,
}
INFO: dict[str, SourceInfo] = {name: source.info for name, source in SOURCES.items()}
HOSTS = frozenset(host for info in INFO.values() for host in info.hosts)
# Lever asks for at most one request a second.
PAUSE = {"api.lever.co": 1.0}


@lru_cache
def companies() -> dict[str, list[dict[str, Any]]]:
    found: dict[str, list[dict[str, Any]]] = yaml.safe_load(
        (Path(__file__).parent / "companies.yaml").read_text(encoding="utf-8")
    )
    return found


def active_sources(settings: Settings) -> list[str]:
    """Sources that are switched on and have the key they need."""
    return [n for n, info in INFO.items() if info.enabled and (not info.requires_key or settings.adzuna_ready)]


def adapters(name: str, client: SourceClient, settings: Settings) -> list[Source]:
    """One adapter for each board, or one for a whole feed, so a broken board stops nothing else."""
    if name in BOARDS:
        return [BOARDS[name](client, str(c["token"]), company=c["name"]) for c in companies()[name]]
    if name == "adzuna":
        keys = {"app_id": settings.adzuna_app_id, "app_key": settings.adzuna_app_key.get_secret_value()}
        return [Adzuna(client, settings.adzuna_country, **keys)]
    return [SOURCES[name](client)]

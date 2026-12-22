"""Moment de la journee et meteo de Home Assistant.

Jour ou nuit : l'entite `sun.sun` de Home Assistant (below_horizon = nuit) quand
elle est disponible, sinon l'horloge locale du serveur (nuit de 20 h a 5 h 59).
Les fonctions de capture et d'evolution sont synchrones alors que la lecture de
HA est asynchrone : le poller rafraichit donc le cache (`refresh`) a chaque
passage, et ces fonctions le lisent ici.

Quand `now` est fourni explicitement, l'horloge est utilisee (tests, calculs a
une date donnee).
"""

from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import Any

from .config import settings

log = logging.getLogger(__name__)

# Repli sur l'horloge locale : nuit de 20 h a 5 h 59.
FALLBACK_NIGHT_START = 20
FALLBACK_NIGHT_END = 6

SUN_ENTITY = "sun.sun"
_SUN_VALUES = ("above_horizon", "below_horizon")
_WEATHER_ENTITY_RE = re.compile(r"^weather\.[a-z0-9_]+$")
_UNUSABLE = (None, "", "unavailable", "unknown")

# Dernieres valeurs lues par le poller (None = inconnue ou indisponible).
_sun_state: str | None = None
_weather_state: str | None = None


def valid_weather_entity(value: str | None) -> str | None:
    value = (value or "").strip()
    return value if _WEATHER_ENTITY_RE.match(value) else None


def weather_entity() -> str | None:
    return valid_weather_entity(settings.weather_entity)


def _clock_is_night(now: datetime | None) -> bool:
    hour = (now or datetime.now().astimezone()).hour
    return hour >= FALLBACK_NIGHT_START or hour < FALLBACK_NIGHT_END


def is_night(now: datetime | None = None) -> bool:
    if now is None and _sun_state is not None:
        return _sun_state == "below_horizon"
    return _clock_is_night(now)


def time_of_day(now: datetime | None = None) -> str:
    return "night" if is_night(now) else "day"


async def _read_state(client: Any, entity_id: str) -> str | None:
    try:
        state = await client.get_state(entity_id)
    except Exception as exc:  # noqa: BLE001 - une lecture ratee ne bloque pas le poll
        log.debug("Lecture de %s impossible: %s", entity_id, exc)
        return None
    value = (state or {}).get("state")
    return None if value in _UNUSABLE else value


async def refresh(client: Any) -> None:
    """Rafraichit le cache (appele par le poller a chaque passage)."""
    global _sun_state, _weather_state
    sun = await _read_state(client, SUN_ENTITY)
    _sun_state = sun if sun in _SUN_VALUES else None
    entity = weather_entity()
    _weather_state = await _read_state(client, entity) if entity else None


def status() -> dict[str, Any]:
    return {"sun": _sun_state, "weather_entity": weather_entity(), "weather": _weather_state}

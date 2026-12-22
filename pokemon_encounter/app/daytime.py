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
import random
import re
from datetime import datetime
from typing import Any

from .config import settings

log = logging.getLogger(__name__)

# Repli sur l'horloge locale : nuit de 20 h a 5 h 59.
FALLBACK_NIGHT_START = 20
FALLBACK_NIGHT_END = 6
# Evolutions (time_of_day) : nuit des 18 h, comme avant ce changement.
EVOLUTION_NIGHT_START = 18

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
    if now is None and _sun_state is not None:
        return "night" if _sun_state == "below_horizon" else "day"
    hour = (now or datetime.now().astimezone()).hour
    return "night" if hour >= EVOLUTION_NIGHT_START or hour < FALLBACK_NIGHT_END else "day"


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


# ------------------------------------------------------------ Meteo du jeu

WEATHER_KINDS = ("clear", "sun", "cloudy", "rain", "storm", "snow", "hail", "fog", "sand")
WEATHER_MODES = ("off", "ha", "random")
# Pas de soleil la nuit.
DAY_WEATHER = WEATHER_KINDS
NIGHT_WEATHER = tuple(kind for kind in WEATHER_KINDS if kind != "sun")

# Etats `weather.*` de Home Assistant -> meteo du jeu. Tout etat inconnu -> clear.
_HA_WEATHER = {
    "sunny": "sun",
    "clear-night": "clear",
    "cloudy": "cloudy",
    "partlycloudy": "cloudy",
    "windy": "cloudy",
    "windy-variant": "cloudy",
    "rainy": "rain",
    "pouring": "rain",
    "lightning": "storm",
    "lightning-rainy": "storm",
    "snowy": "snow",
    "snowy-rainy": "snow",
    "hail": "hail",
    "fog": "fog",
    "exceptional": "clear",
}


def game_weather_from_ha(state: str | None) -> str | None:
    """Meteo du jeu pour un etat HA ; None si l'entite est absente ou indisponible."""
    if state in _UNUSABLE:
        return None
    return _HA_WEATHER.get(state, "clear")


def random_weather(now: datetime | None = None, per_fight: bool = False) -> str:
    """Meteo tiree au hasard parmi les meteos du moment (jour ou nuit).

    Par defaut elle ne change qu'avec l'heure : le tirage est seede sur la date
    et l'heure locales, donc identique pendant toute l'heure, sans tache
    planifiee et sans rien stocker. `per_fight=True` tire a chaque appel."""
    pool = NIGHT_WEATHER if is_night(now) else DAY_WEATHER
    if per_fight:
        return random.choice(pool)
    moment = now or datetime.now().astimezone()
    return random.Random(f"{moment.date().isoformat()}-{moment.hour}").choice(pool)


def weather_for(mode: str, now: datetime | None = None, per_fight: bool = False) -> str | None:
    """Meteo active selon le mode (`off`, `ha`, `random`). None = aucune meteo."""
    if mode == "ha":
        return game_weather_from_ha(_weather_state)
    if mode == "random":
        return random_weather(now, per_fight)
    return None

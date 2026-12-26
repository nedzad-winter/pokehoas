"""Tests du moment de la journee (daytime.py) : horloge, sun.sun, repli, cache.

Aufruf:  py -X utf8 tests/test_daytime.py
"""

from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pokemon_encounter"))

TMP = tempfile.mkdtemp(prefix="pokemon-daytime-test-")
os.environ["POKEMON_DATA_DIR"] = TMP
os.environ["SUPERVISOR_TOKEN"] = "dummy"

from app import battle, daytime, evolution  # noqa: E402

failures: list[str] = []


def check(label, ok):
    print(f"[{'ok  ' if ok else 'FAIL'}] {label}")
    if not ok:
        failures.append(label)


class FakeClient:
    def __init__(self, states):
        self.states = states

    async def get_state(self, entity_id):
        if entity_id not in self.states:
            return None
        return {"entity_id": entity_id, "state": self.states[entity_id]}


class BrokenClient:
    async def get_state(self, entity_id):
        raise RuntimeError("HA indisponible")


NIGHT = datetime(2026, 1, 1, 22)
DAY = datetime(2026, 1, 1, 12)

# Horloge (repli)
check("horloge: 22 h = nuit", daytime.is_night(NIGHT))
check("horloge: 12 h = jour", not daytime.is_night(DAY))
check("horloge: 20 h = nuit", daytime.is_night(datetime(2026, 1, 1, 20)))
check("horloge: 5 h 59 = nuit", daytime.is_night(datetime(2026, 1, 1, 5, 59)))
check("horloge: 6 h = jour", not daytime.is_night(datetime(2026, 1, 1, 6)))
check("time_of_day: 23 h = night", daytime.time_of_day(datetime(2026, 1, 1, 23)) == "night")
check("time_of_day: 12 h = day", daytime.time_of_day(DAY) == "day")

# Cache sun.sun
daytime._sun_state = "below_horizon"
check("sun.sun below_horizon = nuit (sans heure fournie)", daytime.is_night() is True)
check("heure fournie : l'horloge l'emporte", daytime.is_night(DAY) is False)
daytime._sun_state = "above_horizon"
check("sun.sun above_horizon = jour (sans heure fournie)", daytime.is_night() is False)
daytime._sun_state = None
check("sans cache : repli horloge", daytime.is_night() == daytime._clock_is_night(None))

# Refresh
asyncio.run(daytime.refresh(FakeClient({"sun.sun": "below_horizon"})))
check("refresh lit sun.sun", daytime._sun_state == "below_horizon")
asyncio.run(daytime.refresh(FakeClient({})))
check("sun.sun absent -> repli", daytime._sun_state is None)
asyncio.run(daytime.refresh(FakeClient({"sun.sun": "unavailable"})))
check("sun.sun unavailable -> repli", daytime._sun_state is None)
asyncio.run(daytime.refresh(BrokenClient()))
check("erreur HA ne plante pas le refresh", daytime._sun_state is None)

# Entite meteo
check("entite meteo valide", daytime.valid_weather_entity(" weather.maison ") == "weather.maison")
check("entite non meteo rejetee", daytime.valid_weather_entity("sun.sun") is None)
check("valeur vide = aucune entite", daytime.valid_weather_entity("") is None)
daytime.weather_entity = lambda: "weather.maison"
asyncio.run(daytime.refresh(FakeClient({"sun.sun": "above_horizon", "weather.maison": "rainy"})))
check("refresh lit la meteo", daytime._weather_state == "rainy")
check("status expose la meteo", daytime.status()["weather"] == "rainy")
daytime.weather_entity = lambda: None

# Utilisation par la capture et les evolutions
daytime._sun_state = "below_horizon"
check("battle.is_night suit sun.sun", battle.is_night() is True)
check("evolution.current_time_of_day suit sun.sun",
      evolution.current_time_of_day() == "night")
daytime._sun_state = None

# Evolutions : 19 h = nuit (repli), captures : 19 h = jour
check("evolution: 19 h = night (repli 18 h)",
      daytime.time_of_day(datetime(2026, 1, 1, 19)) == "night")
check("capture: 19 h = jour (repli 20 h)", not daytime.is_night(datetime(2026, 1, 1, 19)))

print()
if failures:
    print(f"{len(failures)} echec(s) : {failures}")
    sys.exit(1)
print("Tous les tests de daytime passent.")

"""Tests meteo (lot 1): degats, precision, soins, sable/grele, duree.

Aufruf:  py -X utf8 tests/test_meteo_effets.py
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pokemon_encounter"))

TMP = tempfile.mkdtemp(prefix="pokemon-meteo-effets-test-")
os.environ["POKEMON_DATA_DIR"] = TMP
os.environ["SUPERVISOR_TOKEN"] = "dummy"

from app import battle, db  # noqa: E402

failures: list[str] = []


def check(label, ok):
    print(f"[{'ok  ' if ok else 'FAIL'}] {label}")
    if not ok:
        failures.append(label)


def mon(types):
    return SimpleNamespace(types=types)


def close(a, b):
    return abs(a - b) < 1e-9


M = battle._weather_damage_multiplier
A = battle._weather_accuracy
H = battle._weather_heal_fraction
FIRE = {"type": "fire", "category": "physical"}
WATER = {"type": "water", "category": "special"}
ELEC = {"type": "electric", "category": "special"}
NORMAL_SP = {"type": "normal", "category": "special"}
NORMAL_PH = {"type": "normal", "category": "physical"}
NONE = mon(["normal"])

check("Soleil: feu x1.5", close(M("sun", FIRE, NONE), 1.5))
check("Soleil: eau x0.5", close(M("sun", WATER, NONE), 0.5))
check("Pluie: eau x1.5", close(M("rain", WATER, NONE), 1.5))
check("Pluie: feu x0.5", close(M("rain", FIRE, NONE), 0.5))
check("Pluie: electrique inchange", close(M("rain", ELEC, NONE), 1.0))
check("Orage: electrique x1.5", close(M("storm", ELEC, NONE), 1.5))
check("Orage: eau x1.5 comme la pluie", close(M("storm", WATER, NONE), 1.5))
check("Sable: Roche en special x2/3", close(M("sand", NORMAL_SP, mon(["rock"])), 2 / 3))
check("Sable: physique inchange", close(M("sand", NORMAL_PH, mon(["rock"])), 1.0))
check("Neige: Glace en physique x2/3", close(M("snow", NORMAL_PH, mon(["ice"])), 2 / 3))
check("Aucune meteo: x1", close(M(None, FIRE, NONE), 1.0))
check("Nuageux: aucun effet", close(M("cloudy", FIRE, NONE), 1.0))
check("Ciel degage: aucun effet", close(M("clear", FIRE, NONE), 1.0))

check("Pluie: Fatal-Foudre ne rate jamais", A("rain", "thunder", 70) is None)
check("Orage: Vent Violent ne rate jamais", A("storm", "hurricane", 70) is None)
check("Soleil: Fatal-Foudre 50 %", A("sun", "thunder", 70) == 50)
check("Grele: Blizzard ne rate jamais", A("hail", "blizzard", 70) is None)
check("Brouillard: precision x0.9", close(A("fog", "tackle", 100), 90.0))
check("Ciel degage: precision inchangee", A("clear", "thunder", 70) == 70)
check("Pas de precision (None) reste None", A("fog", "swift", None) is None)

check("Synthese sous Soleil: 2/3", close(H("synthesis", "sun", 0.5), 2 / 3))
check("Lune sous Pluie: 1/4", close(H("moonlight", "rain", 0.5), 0.25))
check("Aurore sous Brouillard: 1/4", close(H("morning_sun", "fog", 0.5), 0.25))
check("Synthese sans meteo: defaut", close(H("synthesis", None, 0.5), 0.5))
check("Attaque sans soin: defaut", H("tackle", "sun", None) is None)

exempt = battle.WEATHER_DAMAGE_EXEMPT
check("Sable: Roche/Sol/Acier exemptes", {"rock", "ground", "steel"} <= exempt["sand"][0])
check("Grele: Glace exempte", "ice" in exempt["hail"][0])
check("Defaut duree = toute la bataille", db.DEFAULT_SETTINGS["weather_duration_turns"] == 0)

print()
if failures:
    print(f"{len(failures)} echec(s) : {failures}")
    sys.exit(1)
print("Tous les tests de meteo (lot 1) passent.")

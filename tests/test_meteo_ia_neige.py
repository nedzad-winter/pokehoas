"""Tests meteo IA et neige (parametres et helpers).

Aufruf:  py -X utf8 tests/test_meteo_ia_neige.py
"""

from __future__ import annotations

import inspect
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pokemon_encounter"))
TMP = tempfile.mkdtemp(prefix="pokemon-meteo-ia-test-")
os.environ["POKEMON_DATA_DIR"] = TMP
os.environ["SUPERVISOR_TOKEN"] = "dummy"

from app import battle  # noqa: E402

failures: list[str] = []


def check(label, ok):
    print(f"[{'ok  ' if ok else 'FAIL'}] {label}")
    if not ok:
        failures.append(label)


check("expected_damage accepte weather",
      "weather" in inspect.signature(battle.expected_damage).parameters)
check("ai_choose_move accepte weather",
      "weather" in inspect.signature(battle.ai_choose_move).parameters)
check("expected_damage weather defaut None",
      inspect.signature(battle.expected_damage).parameters["weather"].default is None)
src = inspect.getsource(battle.expected_damage)
check("expected_damage utilise _weather_damage_multiplier",
      "_weather_damage_multiplier(weather" in src)
check("expected_damage utilise _weather_accuracy",
      "_weather_accuracy(weather" in src)
check("gel sous neige : chance x1,5 dans use_move",
      "chance * 1.5" in inspect.getsource(battle.use_move))

print()
if failures:
    print(f"{len(failures)} echec(s) : {failures}")
    sys.exit(1)
print("Tous les tests meteo IA/neige passent.")

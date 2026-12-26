"""Tests des capacites de combat: Shell Armor, Mummy, Parental Bond.

Aufruf:  py -X utf8 tests/test_capacites_combat.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pokemon_encounter"))

TMP = tempfile.mkdtemp(prefix="pokemon-capacites-test-")
os.environ["POKEMON_DATA_DIR"] = TMP
os.environ["SUPERVISOR_TOKEN"] = "dummy"

from app import battle, battle_events as ev  # noqa: E402,F401

failures: list[str] = []


def check(label, ok):
    print(f"[{'ok  ' if ok else 'FAIL'}] {label}")
    if not ok:
        failures.append(label)


def mon(ability):
    return SimpleNamespace(ability=ability, fainted=False)


cat = json.loads((ROOT / "pokemon_encounter/app/data/abilities.json").read_text(encoding="utf-8"))
for name, effect in [("shell_armor", "crit_immune"), ("mummy", "mummy"), ("parental_bond", "parental_bond")]:
    check(f"{name}: effect={effect}, pas inactive",
          cat[name].get("effect") == effect and "inactive" not in cat[name])

check("Shell Armor: veto du coup critique",
      ev.emit(ev.Event.BEFORE_CRIT, mon("shell_armor"), mon(None)).cancelled is True)
check("sans Shell Armor: pas de veto",
      ev.emit(ev.Event.BEFORE_CRIT, mon(None), mon("shell_armor")).cancelled is False)

phys = {"category": "physical", "power": 40, "type": "normal"}
check("Parental Bond: un coup de plus",
      ev.emit(ev.Event.EXTRA_HITS, mon("parental_bond"), mon(None), move=phys, value=0).value == 1)
check("Parental Bond: pas sur attaque de statut",
      ev.emit(ev.Event.EXTRA_HITS, mon("parental_bond"), mon(None),
              move={"category": "status", "power": None}, value=0).value == 0)
check("Parental Bond: pas sur Coup Double (double_hit)",
      ev.emit(ev.Event.EXTRA_HITS, mon("parental_bond"), mon(None),
              move=phys, move_key="double_hit", value=0).value == 0)
check("Parental Bond: pas sur Double Coup multi-coups (twin_beam)",
      ev.emit(ev.Event.EXTRA_HITS, mon("parental_bond"), mon(None),
              move=phys, move_key="twin_beam", value=0).value == 0)
check("Parental Bond: attaque simple (tackle) reçoit un coup",
      ev.emit(ev.Event.EXTRA_HITS, mon("parental_bond"), mon(None),
              move=phys, move_key="tackle", value=0).value == 1)
check("Multi-coups: toutes les cles existent dans moves.json",
      all(k in json.loads((ROOT / "pokemon_encounter/app/data/moves.json").read_text(encoding="utf-8"))
          for k in ("double_hit", "twin_beam")))
check("sans Parental Bond: aucun coup de plus",
      ev.emit(ev.Event.EXTRA_HITS, mon(None), mon(None), move=phys, value=0).value == 0)

target = mon(None)
ev.emit(ev.Event.DAMAGE_TAKEN, mon("mummy"), target, move=phys, dealt=10)
check("Mummy: sans combat (dry run) rien ne change", target.ability is None)

print()
if failures:
    print(f"{len(failures)} echec(s) : {failures}")
    sys.exit(1)
print("Tous les tests de capacites passent.")

"""Tests for the living-Pokedex protection (app/living_dex_hold.py).

Run:  python3 tests/test_living_dex_hold.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pokemon_encounter"))

TMP = tempfile.mkdtemp(prefix="pokemon-living-dex-hold-test-")
os.environ["POKEMON_DATA_DIR"] = TMP
os.environ["SUPERVISOR_TOKEN"] = "dummy"

from app import db, evolution, i18n, living_dex_hold  # noqa: E402
from app.api import team as team_api  # noqa: E402
from app.economy import EconomyError  # noqa: E402

failures: list[str] = []


def check(label: str, condition: bool, detail: object = "") -> None:
    status = "ok  " if condition else "FAIL"
    print(f"[{status}] {label}{(' - ' + str(detail)) if detail != '' else ''}")
    if not condition:
        failures.append(label)


db.init_db()
NOW = datetime.now(timezone.utc).isoformat()
IVS = json.dumps({k: 10 for k in ("hp", "atk", "def", "spa", "spd", "spe")})
db.upsert_user("u1", "u1")
for sid, name in ((1, "bulbasaur"), (2, "ivysaur"), (3, "venusaur")):
    db.execute("INSERT INTO species (id, name, name_en, type1) VALUES (?,?,?,?)", (sid, name, name.title(), "grass"))
db.execute(
    "INSERT INTO evolution (from_species_id, to_species_id, trigger_kind, item_key, min_level, detail, source) "
    "VALUES (?,?,?,?,?,?,?)", (1, 2, "level-up", "", 16, "{}", "test"))


def add(species_id: int, level: int = 20) -> int:
    return db.execute(
        "INSERT INTO owned_pokemon (user_id, species_id, level, ivs, caught_at, party_slot, current_hp) "
        "VALUES (?,?,?,?,?,?,?)", ("u1", species_id, level, IVS, NOW, None, None))


def row_of(owned_id: int) -> dict:
    return db.query_one("SELECT * FROM owned_pokemon WHERE id = ?", (owned_id,))


def count_of(species_id: int) -> int:
    return db.query_one("SELECT COUNT(*) AS n FROM owned_pokemon WHERE species_id = ?", (species_id,))["n"]


a = add(1)
check("off by default: nothing is protected", not living_dex_hold.is_protected(row_of(a), living_dex_hold.context("u1")))
check("describe: setting off", living_dex_hold.describe(row_of(a))["living_dex_enabled"] is False)

db.set_user_living_dex_hold("u1", True)
ctx = living_dex_hold.context("u1")
check("a single Pokemon is protected", living_dex_hold.is_protected(row_of(a), ctx))
check("describe: protected", living_dex_hold.describe(row_of(a), ctx)["living_dex_protected"] is True)

b = add(1)
ctx = living_dex_hold.context("u1")
check("two of a species: none is protected",
      not living_dex_hold.is_protected(row_of(a), ctx) and not living_dex_hold.is_protected(row_of(b), ctx))

db.execute("DELETE FROM owned_pokemon WHERE id = ?", (b,))
db.execute("UPDATE owned_pokemon SET living_dex_hold_off = 1 WHERE id = ?", (a,))
check("the exception removes the protection", not living_dex_hold.is_protected(row_of(a), living_dex_hold.context("u1")))
db.execute("UPDATE owned_pokemon SET living_dex_hold_off = 0 WHERE id = ?", (a,))

check("evolving into a missing species is allowed", not living_dex_hold.blocks_evolution(row_of(a), 2))
c = add(2)
check("evolving into an owned species needs confirmation", living_dex_hold.blocks_evolution(row_of(a), 2))
check("describe: owned targets", living_dex_hold.describe(row_of(a))["living_dex_owned_targets"] == [2])

try:
    evolution.evolve_by_level("u1", a)
    check("evolve_by_level refuses without force", False, "no exception")
except EconomyError as exc:
    check("evolve_by_level refuses without force", exc.status_code == 409, exc.detail)
check("the Pokemon did not evolve", row_of(a)["species_id"] == 1)
try:
    result = evolution.evolve_by_level("u1", a, force=True)
    check("forced evolution works", result["to"]["id"] == 2, result.get("to"))
except EconomyError as exc:
    check("forced evolution works", False, exc.detail)

d = add(3)
try:
    team_api._release("u1", "en", [d])
    check("a protected Pokemon can't be released", False, "no exception")
except HTTPException as exc:
    check("a protected Pokemon can't be released",
          exc.status_code == 400 and exc.detail == i18n.t("en", "error.release_living_dex", name="Venusaur"), exc.detail)
check("the protected Pokemon is still there", count_of(3) == 1)

e = add(3)
try:
    team_api._release("u1", "en", [d, e])
    check("a bulk release can't take the last copy", False, "no exception")
except HTTPException as exc:
    check("a bulk release can't take the last copy", exc.status_code == 400, exc.detail)
check("nothing was released", count_of(3) == 2)
released = team_api._release("u1", "en", [e])
check("a spare copy can be released", len(released) == 1 and count_of(3) == 1)

db.execute("UPDATE owned_pokemon SET living_dex_hold_off = 1 WHERE id = ?", (d,))
check("with the exception, the last copy can be released", len(team_api._release("u1", "en", [d])) == 1)

html = (ROOT / "pokemon_encounter/www/index.html").read_text(encoding="utf-8")
check("page: protection mark", "const dexHoldMark" in html and "const lockOrHoldMark" in html)
check("page: setting and button", 'id="livingDexHoldPick"' in html and 'id="pokeDexHold"' in html)
for lang in ("en", "de", "es", "fr", "it", "ja", "ko", "pl"):
    strings = json.loads((ROOT / f"pokemon_encounter/app/data/i18n/{lang}.json").read_text(encoding="utf-8"))
    check(f"strings in {lang}", all(strings.get(k) for k in (
        "living_dex_hold.setting", "living_dex_hold.setting_hint", "living_dex_hold.protected_hint",
        "living_dex_hold.protect", "living_dex_hold.unprotect", "living_dex_hold.evolve_confirm",
        "living_dex_hold.evolve_many_confirm", "error.release_living_dex", "error.evolution_living_dex")))

if failures:
    print(f"\n{len(failures)} test(s) failed: {failures}")
    sys.exit(1)
print("\nAll living-dex hold tests passed.")

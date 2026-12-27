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
db.upsert_user("u1", "u1")
for sid, name in ((1, "bulbasaur"), (2, "ivysaur"), (3, "venusaur")):
    db.execute("INSERT INTO species (id, name, name_en, type1) VALUES (?,?,?,?)", (sid, name, name.title(), "grass"))
db.execute(
    "INSERT INTO evolution (from_species_id, to_species_id, trigger_kind, item_key, min_level, detail, source) "
    "VALUES (?,?,?,?,?,?,?)", (1, 2, "level-up", "", 16, "{}", "test"))


def add(species_id: int, level: int = 20, iv: int = 10) -> int:
    ivs = json.dumps({k: iv for k in ("hp", "atk", "def", "spa", "spd", "spe")})
    return db.execute(
        "INSERT INTO owned_pokemon (user_id, species_id, level, ivs, caught_at, party_slot, current_hp) "
        "VALUES (?,?,?,?,?,?,?)", ("u1", species_id, level, ivs, NOW, None, None))


def row_of(owned_id: int) -> dict:
    return db.query_one("SELECT * FROM owned_pokemon WHERE id = ?", (owned_id,))


def count_of(species_id: int) -> int:
    return db.query_one("SELECT COUNT(*) AS n FROM owned_pokemon WHERE species_id = ?", (species_id,))["n"]


def protected(owned_id: int) -> bool:
    return living_dex_hold.is_protected(row_of(owned_id), living_dex_hold.context("u1"))


a = add(1, iv=10)
check("off by default: nothing is protected", not protected(a))
check("describe: setting off", living_dex_hold.describe(row_of(a))["living_dex_enabled"] is False)

db.set_user_living_dex_hold("u1", True)
check("a single Pokemon is protected", protected(a))

b = add(1, iv=25)
check("two of a species: the best IVs are protected, not the other", protected(b) and not protected(a))
c = add(1, iv=25)
check("same IVs and level: the oldest is kept", protected(b) and not protected(c))
db.execute("UPDATE owned_pokemon SET level = 30 WHERE id = ?", (c,))
check("same IVs: the higher level is kept", protected(c) and not protected(b))
db.execute("UPDATE owned_pokemon SET level = 20 WHERE id = ?", (c,))
db.execute("UPDATE owned_pokemon SET living_dex_hold_off = 1 WHERE id = ?", (b,))
check("the exception hands the protection to the next best", not protected(b) and protected(c))
db.execute("UPDATE owned_pokemon SET living_dex_hold_off = 0 WHERE id = ?", (b,))
check("describe: protected", living_dex_hold.describe(row_of(b))["living_dex_protected"] is True)

d = add(2)
ctx = living_dex_hold.context("u1")
check("kept Pokemon: the owned evolution target is reported",
      living_dex_hold.owned_targets({"id": b, "species_id": 1}, ctx) == [2])
check("other copy: no target", living_dex_hold.owned_targets({"id": a, "species_id": 1}, ctx) == [])
check("only the kept one needs a confirmation",
      living_dex_hold.blocks_evolution(row_of(b), 2) and not living_dex_hold.blocks_evolution(row_of(a), 2))

result = evolution.evolve_many_by_level("u1", [b, a])
check("bulk evolution: the kept one is held back", result["held"] == [b], result)
check("bulk evolution: the other copy evolves", len(result["evolved"]) == 1 and row_of(a)["species_id"] == 2)

try:
    evolution.evolve_by_level("u1", b)
    check("evolve_by_level refuses without force", False, "no exception")
except EconomyError as exc:
    check("evolve_by_level refuses without force", exc.status_code == 409, exc.detail)
check("the kept Pokemon did not evolve", row_of(b)["species_id"] == 1)
try:
    forced = evolution.evolve_by_level("u1", b, force=True)
    check("forced evolution works", forced["to"]["id"] == 2, forced.get("to"))
except EconomyError as exc:
    check("forced evolution works", False, exc.detail)
check("after it, the last Bulbasaur is protected", protected(c))

e = add(3, iv=10)
f = add(3, iv=20)
g = add(3, iv=5)
try:
    team_api._release("u1", "en", [f])
    check("the best copy can't be released", False, "no exception")
except HTTPException as exc:
    check("the best copy can't be released",
          exc.status_code == 400 and exc.detail == i18n.t("en", "error.release_living_dex", name="Venusaur"), exc.detail)
try:
    team_api._release("u1", "en", [e, f])
    check("a bulk release with the best copy is refused", False, "no exception")
except HTTPException as exc:
    check("a bulk release with the best copy is refused", exc.status_code == 400, exc.detail)
check("nothing was released", count_of(3) == 3)
released = team_api._release("u1", "en", [e, g])
check("the other copies can be released", len(released) == 2 and count_of(3) == 1 and protected(f))
db.execute("UPDATE owned_pokemon SET living_dex_hold_off = 1 WHERE id = ?", (f,))
check("with the exception, the last copy can be released", len(team_api._release("u1", "en", [f])) == 1)

html = (ROOT / "pokemon_encounter/www/index.html").read_text(encoding="utf-8")
check("page: protection mark", "const dexHoldMark" in html and "const lockOrHoldMark" in html)
check("page: setting, button and bag confirmation", 'id="livingDexHoldPick"' in html and 'id="pokeDexHold"' in html
      and "bagForce" in html)
for lang in ("en", "de", "es", "fr", "it", "ja", "ko", "pl"):
    strings = json.loads((ROOT / f"pokemon_encounter/app/data/i18n/{lang}.json").read_text(encoding="utf-8"))
    check(f"strings in {lang}", all(strings.get(k) for k in (
        "living_dex_hold.setting", "living_dex_hold.setting_hint", "living_dex_hold.protected_hint",
        "living_dex_hold.protect", "living_dex_hold.unprotect", "living_dex_hold.evolve_confirm",
        "living_dex_hold.evolve_many_confirm", "error.release_living_dex", "error.evolution_living_dex")))
check("english hint describes the best copy",
      "best IVs" in json.loads((ROOT / "pokemon_encounter/app/data/i18n/en.json").read_text(encoding="utf-8"))["living_dex_hold.setting_hint"])

if failures:
    print(f"\n{len(failures)} test(s) failed: {failures}")
    sys.exit(1)
print("\nAll living-dex hold tests passed.")

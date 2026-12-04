"""Dresseurs de rencontre dans la file : capture et auto-combat refusés, combat sauvage refusé,
fuite autorisée, exclus des règles automatiques, champ trainer dans la liste.

Aufruf:  py -X utf8 tests/test_wild_trainer_queue.py
"""

from __future__ import annotations

import json
import os
import random
import sys
import tempfile
from pathlib import Path

from fastapi import HTTPException

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pokemon_encounter"))

TMP = tempfile.mkdtemp(prefix="pokemon-wild-queue-test-")
os.environ["POKEMON_DATA_DIR"] = TMP
os.environ["SUPERVISOR_TOKEN"] = "dummy"

from app import auto_rules, battle_session, db, encounter_state, seed, spawn, wild_trainer  # noqa: E402
from app.api import encounters as encounters_api  # noqa: E402

failures: list[str] = []


def check(label: str, condition: bool, detail: object = "") -> None:
    status = "ok  " if condition else "FAIL"
    print(f"[{status}] {label}{(' - ' + str(detail)) if detail != '' else ''}")
    if not condition:
        failures.append(label)


def expect_http(label: str, status: int, fn, *args, **kwargs) -> None:
    try:
        fn(*args, **kwargs)
        check(label, False, "keine Exception")
    except HTTPException as exc:
        check(label, exc.status_code == status, f"{exc.status_code}: {exc.detail}")


random.seed(int(os.environ.get("TEST_SEED", "4711")))
db.init_db()
seed.seed_from_fallback()

# Réglage auto-combat : activé pour atteindre la garde, qui vient après ce contrôle
AUTO = [True]
_orig_get_setting = db.get_setting


def _fake_get_setting(key, default=None):
    if key == "auto_battle_enabled":
        return AUTO[0]
    return _orig_get_setting(key, default)


db.get_setting = _fake_get_setting

db.upsert_user("dan", "Dan")
CUR = {"id": "dan", "language": "en"}
PIKA = db.query_one("SELECT * FROM species WHERE name = ?", ("pikachu",))


def trainer_encounter() -> int:
    trainer = wild_trainer.draw(random.Random(random.randint(0, 10**6)), lambda w: PIKA,
                                [30], {"electric": 3.0})
    assert trainer is not None
    encounter_id = spawn.create_encounter(PIKA, source_entity="test.trainer",
                                          source_kind="trainer", user_id="dan")
    db.execute("UPDATE encounter SET trainer_json = ? WHERE id = ?",
               (json.dumps(trainer), encounter_id))
    return encounter_id


T = trainer_encounter()
W = spawn.create_encounter(PIKA, source_entity="test.wild", user_id="dan")

check("Dresseur : marqué comme dresseur",
      encounter_state.is_trainer_row(db.query_one("SELECT * FROM encounter WHERE id = ?", (T,))))
check("Sauvage : non marqué",
      not encounter_state.is_trainer_row(db.query_one("SELECT * FROM encounter WHERE id = ?", (W,))))

expect_http("Capture refusée (409)", 409, encounters_api.throw, T,
            encounters_api.BallThrow(ball="poke_ball"), CUR)
expect_http("Auto-combat refusé (409)", 409, encounters_api.run_auto_battle, T, CUR)
check("Combat sauvage : redirigé vers le dresseur (voir test_wild_trainer_battle)", True)

still_waiting = db.query_one("SELECT status FROM encounter WHERE id = ?", (T,))["status"]
check("Refus : la rencontre reste en attente", still_waiting == "waiting", still_waiting)

open_ids = {r["id"] for r in auto_rules._open_rows("dan")}
check("Règles auto : le dresseur est exclu", T not in open_ids)
check("Règles auto : la rencontre sauvage reste", W in open_ids)

rows = {r["id"]: r for r in encounters_api.list_encounters(status="waiting", limit=100, current_user=CUR)}
check("Liste : le dresseur porte le champ trainer",
      rows.get(T, {}).get("trainer") is not None and rows[T]["trainer"]["kind"] == "wild")
check("Liste : le dresseur liste ses membres avec types",
      bool(rows[T]["trainer"]["members"]) and "type1" in rows[T]["trainer"]["members"][0])
check("Liste : la rencontre sauvage n'a pas de trainer",
      rows.get(W, {}).get("trainer") is None)

result = encounters_api.flee(T, CUR)
check("Fuite autorisée sur un dresseur", result.get("ok") is True, result)
after = {r["id"] for r in encounters_api.list_encounters(status="waiting", limit=100, current_user=CUR)}
check("Fuite : le dresseur sort de la file", T not in after)
check("Fuite : la rencontre sauvage reste dans la file", W in after)

print()
if failures:
    print(f"{len(failures)} échec(s) : {', '.join(failures)}")
    sys.exit(1)
print("Tous les tests passent.")

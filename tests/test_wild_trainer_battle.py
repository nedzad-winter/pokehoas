"""Combat contre un dresseur de rencontre : démarrage par battle_session.start, reprise,
fuite, fin de rencontre, pas de combat sauvage résiduel.

Aufruf:  py -X utf8 tests/test_wild_trainer_battle.py
"""

from __future__ import annotations

import json
import os
import random
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from fastapi import HTTPException

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pokemon_encounter"))

TMP = tempfile.mkdtemp(prefix="pokemon-wild-battle-test-")
os.environ["POKEMON_DATA_DIR"] = TMP
os.environ["SUPERVISOR_TOKEN"] = "dummy"

from app import battle, battle_session, db, encounter_state, seed, spawn, trainer_battle  # noqa: E402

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

CHANCE = [1.0]
_orig_get_setting = db.get_setting


def _fake_get_setting(key, default=None):
    if key == "trainer_encounter_chance":
        return CHANCE[0]
    if key in ("global_cooldown_minutes", "max_spawns_per_day"):
        return 0
    return _orig_get_setting(key, default)


db.get_setting = _fake_get_setting

IVS = {k: 15 for k in spawn.STAT_KEYS}
NOW = datetime.now().astimezone()
db.upsert_user("eva", "Eva")
db.set_user_wild_trainers("eva", True)
PIKA = db.query_one("SELECT * FROM species WHERE name = ?", ("pikachu",))
db.execute(
    "INSERT INTO owned_pokemon (user_id, species_id, level, exp, shiny, ivs, nature, "
    "current_hp, party_slot, caught_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
    ("eva", PIKA["id"], 30, battle.exp_for_level(30, PIKA["growth_rate"]), 0,
     json.dumps(IVS), "hardy", None, 1, NOW.isoformat()),
)

TRIGGER = {"entity_id": "light.test_flur", "trigger_states": '["on"]', "spawn_chance": 1.0,
           "type_weights": '{"electric": 3.0}', "cooldown_minutes": 0, "last_spawn_at": None}
spawn.process_events([{"entity_id": TRIGGER["entity_id"], "state": "on"}], [dict(TRIGGER)],
                     now=NOW, force=True)

row = db.query_one("SELECT * FROM encounter WHERE user_id = ? AND trainer_json IS NOT NULL", ("eva",))
check("Rencontre dresseur créée pour Eva", row is not None)
raw = json.loads(row["trainer_json"])

view = battle_session.start(row["id"], "eva")
check("Démarrage : la vue est un combat de dresseur", view["kind"] == "trainer", view["kind"])
check("Démarrage : autant d'adversaires que de membres dans l'équipe",
      len(view["opponents"]) == len(raw["team"]), len(view["opponents"]))
check("Titre : la classe est traduite (pas la clé brute)",
      view["trainer"]["title"] and "trainer.class" not in view["trainer"]["title"], view["trainer"]["title"])
check("Nom : le prénom de la pool", view["trainer"]["name"] == raw["name"], view["trainer"]["name"])
check("Pas de prix d'argent pour un dresseur de rencontre", view["trainer"]["prize"] == 0)
check("Rencontre : statut 'active' pendant le combat",
      db.query_one("SELECT status FROM encounter WHERE id = ?", (row["id"],))["status"] == "active")

again = battle_session.start(row["id"], "eva")
check("Reprise : même combat renvoyé", again["id"] == view["id"], again["id"])


result = trainer_battle.act(view["id"], "eva", {"action": "run"})
check("Fuite : le combat est terminé", result["over"] is True, result.get("status"))
check("Fuite : aucun combat de dresseur en cours",
      trainer_battle.ongoing_for_user("eva") is None)
check("Fuite : la rencontre est finie pour Eva", encounter_state.is_done(row["id"], "eva"))
outcome = db.query_one("SELECT outcome FROM encounter_user WHERE encounter_id = ? AND user_id = ?",
                       (row["id"], "eva"))
check("Fuite : issue 'fled' enregistrée", outcome is not None and outcome["outcome"] == "fled",
      outcome)
expect_http("Rencontre finie : plus de combat", 409, battle_session.start, row["id"], "eva")

# --- Victoire : combat gagné par des attaques, récompense et cooldown ---
db.upsert_user("gina", "Gina")
db.set_user_wild_trainers("gina", True)
for slot in range(1, 7):
    sp = db.query_one("SELECT * FROM species WHERE id = ?", (PIKA["id"],))
    db.execute(
        "INSERT INTO owned_pokemon (user_id, species_id, level, exp, shiny, ivs, nature, "
        "current_hp, party_slot, caught_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
        ("gina", sp["id"], 100, battle.exp_for_level(100, sp["growth_rate"]), 0,
         json.dumps({k: 31 for k in spawn.STAT_KEYS}), "hardy", None, slot, NOW.isoformat()))
spawn.process_events([{"entity_id": TRIGGER["entity_id"], "state": "on"}], [dict(TRIGGER)],
                     now=NOW, force=True)
grow = db.query_one("SELECT * FROM encounter WHERE user_id = ? AND trainer_json IS NOT NULL ORDER BY id DESC",
                    ("gina",))
gid = battle_session.start(grow["id"], "gina")["id"]

def next_alive(view):
    """owned_id du premier membre vivant, qui n'est pas le Pokémon actif."""
    for m in view["team"]:
        if not m.get("fainted") and not m.get("active"):
            return m["owned_id"]
    return None

def best_move(view):
    """Attaque utilisable de plus forte puissance du Pokémon actif."""
    active = next(m for m in view["team"] if m.get("active"))
    usable = [m for m in active["moves"] if m.get("usable") and (m.get("power") or 0) > 0]
    pool = usable or [m for m in active["moves"] if m.get("usable")]
    return max(pool, key=lambda m: m.get("power") or 0)["key"] if pool else None

turns = 0
cur = trainer_battle.get_view(gid, "gina")
while not cur["over"] and turns < 400:
    if cur.get("needs_switch"):
        target = next_alive(cur)
        if target is None:
            break
        trainer_battle.act(gid, "gina", {"action": "switch", "target": target})
    else:
        move = best_move(cur)
        if move is None:
            break
        trainer_battle.act(gid, "gina", {"action": "move", "move": move})
    cur = trainer_battle.get_view(gid, "gina")
    turns += 1
final = cur
check("Victoire : combat terminé", final["over"] is True, f"{turns} tours")
check("Victoire : issue 'won'", final.get("outcome") == "won", final.get("outcome"))
ou = db.query_one("SELECT outcome FROM encounter_user WHERE encounter_id = ? AND user_id = ?",
                  (grow["id"], "gina"))
check("Victoire : rencontre 'defeated' pour le joueur", ou is not None and ou["outcome"] == "defeated", ou)
log_text = " ".join(final.get("log", []))
check("Victoire : battlelog mentionne la récompense", "Récompense" in log_text or "Reward" in log_text,
      log_text[-160:])
reward = json.loads(grow["trainer_json"])["reward"]
inv = {r["item_key"]: r["quantity"] for r in db.query("SELECT item_key, quantity FROM inventory WHERE user_id = ?",
                                                    ("gina",))}
check("Victoire : objets crédités à l'inventaire",
      all(inv.get(it["key"], 0) >= it["quantity"] for it in reward), inv)

used = spawn._trainer_identities_today("gina", NOW)
won = json.loads(grow["trainer_json"])
check("Cooldown : le dresseur vaincu est exclu pour Gina",
      (won["name"], won["class_key"]) in used, (won["name"], won["class_key"]))

print()
if failures:
    print(f"{len(failures)} échec(s) : {', '.join(failures)}")
    sys.exit(1)
print("Tous les tests passent.")

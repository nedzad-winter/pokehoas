"""Tests de l'integration des dresseurs de rencontre dans spawn.process_events.

Aufruf:  py -X utf8 tests/test_wild_trainer_spawn.py
"""

from __future__ import annotations

import json
import os
import random
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pokemon_encounter"))

TMP = tempfile.mkdtemp(prefix="pokemon-wild-spawn-test-")
os.environ["POKEMON_DATA_DIR"] = TMP
os.environ["SUPERVISOR_TOKEN"] = "dummy"

from app import battle, db, seed, spawn  # noqa: E402

failures: list[str] = []


def check(label: str, condition: bool, detail: object = "") -> None:
    status = "ok  " if condition else "FAIL"
    print(f"[{status}] {label}{(' - ' + str(detail)) if detail != '' else ''}")
    if not condition:
        failures.append(label)


random.seed(int(os.environ.get("TEST_SEED", "4711")))
db.init_db()
seed.seed_from_fallback()

# Réglages simulés : chance contrôlée par le test, cooldown global et plafond
# désactivés pour que plusieurs rondes puissent se succéder dans le test.
CHANCE = [0.0]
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


def species(name: str) -> dict:
    return db.query_one("SELECT * FROM species WHERE name = ?", (name,))


PIKA, KARP = species("pikachu"), species("magikarp")


def make_owned(user_id: str, sp: dict, level: int, slot: int | None = 1) -> int:
    return db.execute(
        "INSERT INTO owned_pokemon (user_id, species_id, level, exp, shiny, ivs, nature, "
        "current_hp, party_slot, caught_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (user_id, sp["id"], level, battle.exp_for_level(level, sp["growth_rate"]), 0,
         json.dumps(IVS), "hardy", None, slot, NOW.isoformat()),
    )


carla = db.upsert_user("carla", "Carla")
dan = db.upsert_user("dan", "Dan")
erin = db.upsert_user("erin", "Erin")
db.set_user_wild_trainers("carla", True)
db.set_user_wild_trainers("dan", True)
db.upsert_user("fred", "Fred")
make_owned("fred", PIKA, 30, slot=1)
make_owned("carla", PIKA, 30, slot=1)
make_owned("dan", PIKA, 30, slot=1)
make_owned("dan", KARP, 34, slot=2)
# erin : aucun Pokémon dans l'équipe

TRIGGER = {"entity_id": "light.test_wohnzimmer", "trigger_states": '["on"]', "spawn_chance": 1.0,
           "type_weights": '{"electric": 3.0}', "cooldown_minutes": 0, "last_spawn_at": None}
EVENT = {"entity_id": TRIGGER["entity_id"], "state": "on"}


def run_round() -> int:
    return spawn.process_events([EVENT], [dict(TRIGGER)], now=NOW, force=True)


def trainer_rows(user_id: str) -> list[dict]:
    return db.query("SELECT * FROM encounter WHERE user_id = ? AND trainer_json IS NOT NULL ORDER BY id",
                    (user_id,))


# Ronde 1 : chance à 0, aucun dresseur
CHANCE[0] = 0.0
run_round()
check("Chance 0 : aucun dresseur pour Carla", len(trainer_rows("carla")) == 0)
check("Chance 0 : aucun dresseur pour Dan", len(trainer_rows("dan")) == 0)

# Rondes 2 et 3 : chance à 1
CHANCE[0] = 1.0
run_round()
run_round()

check("Chance 1 : Carla a un dresseur par ronde", len(trainer_rows("carla")) == 2,
      len(trainer_rows("carla")))
check("Chance 1 : Dan a un dresseur par ronde", len(trainer_rows("dan")) == 2,
      len(trainer_rows("dan")))
check("Sans équipe : aucun dresseur pour Erin", len(trainer_rows("erin")) == 0)
check("Option désactivée : aucun dresseur pour Fred",
      len(trainer_rows("fred")) == 0 and not db.user_wild_trainers("fred"))

for row in trainer_rows("dan"):
    trainer = json.loads(row["trainer_json"])
    team_ids = [m["species_id"] for m in trainer["team"]]
    check("Ligne : source_kind = 'trainer'", row["source_kind"] == "trainer", row["source_kind"])
    check("Ligne : niveau = moyenne de l'équipe (dans 30..34)",
          30 <= row["level"] <= 34 and row["level"] == round(sum(m["level"] for m in trainer["team"]) / len(trainer["team"])),
          row["level"])
    check("Ligne : jamais shiny", row["shiny"] == 0)
    check("Ligne : espèce de référence = premier membre de l'équipe",
          row["species_id"] == team_ids[0])
    check("Type favori = type du déclencheur", trainer["favored_type"] == "electric",
          trainer["favored_type"])
    gens = {db.query_one("SELECT generation FROM species WHERE id = ?", (sid,))["generation"]
            for sid in team_ids}
    check("Verrouillage : toute l'équipe vient de la génération 1 (Kanto)", gens == {1}, gens)
    check("Taille d'équipe 2 à 6", 2 <= len(trainer["team"]) <= 6, len(trainer["team"]))

# Exclusion : deux dresseurs du même jour ne portent pas la même identité
identities = spawn._trainer_identities_today("dan", NOW)
check("Exclusion : Dan a deux identités enregistrées pour le jour", len(identities) == 2, identities)
check("Exclusion : les deux identités sont différentes", len(set(identities)) == 2, identities)

print()
if failures:
    print(f"{len(failures)} échec(s) : {', '.join(failures)}")
    sys.exit(1)
print("Tous les tests passent.")

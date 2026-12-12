"""Tests du tirage des dresseurs de rencontre (app/wild_trainer.py), sans serveur.

Aufruf:  py -X utf8 tests/test_wild_trainer.py
"""

from __future__ import annotations

import os
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pokemon_encounter"))

TMP = tempfile.mkdtemp(prefix="pokemon-wild-trainer-test-")
os.environ["POKEMON_DATA_DIR"] = TMP
os.environ["SUPERVISOR_TOKEN"] = "dummy"

from app import economy, wild_trainer  # noqa: E402

failures: list[str] = []


def check(label: str, condition: bool, detail: object = "") -> None:
    status = "ok  " if condition else "FAIL"
    print(f"[{status}] {label}{(' - ' + str(detail)) if detail != '' else ''}")
    if not condition:
        failures.append(label)


SPECIES = [{"id": i, "name": f"espece{i}"} for i in range(1, 6)]


def make_picker(rng: random.Random, log: list[dict[str, float]] | None = None):
    def picker(weights: dict[str, float]):
        if log is not None:
            log.append(dict(weights))
        return rng.choice(SPECIES)
    return picker


# Pool et données
data = wild_trainer.pool()
check("Pool : prénoms sans doublon", len((data["female"] + data["male"])) == len(set((data["female"] + data["male"]))))
check("Pool : au moins 10 prénoms et 2 classes", len((data["female"] + data["male"])) >= 10 and len(data["classes"]) >= 2)
check("Pool : clés de classe au format trainer.class.*",
      all(c.startswith("trainer.class.") for c in data["classes"]))

catalog = economy.catalog_by_key()
reward_keys = {r["key"] for r in wild_trainer.reward_table()}
check("Récompenses : toutes les clés existent dans la boutique", reward_keys <= set(catalog),
      sorted(reward_keys - set(catalog)))
check("Récompenses : quantités min <= max, >= 1",
      all(1 <= r["quantity"][0] <= r["quantity"][1] for r in wild_trainer.reward_table()))

# Tirage
rng = random.Random(1)
hits = [wild_trainer.draw(rng, make_picker(rng), [30, 40], {"electric": 3.0}) for _ in range(200)]
check("Tirage : toujours un dresseur avec une équipe", all(h is not None for h in hits))
check("Tirage : taille d'équipe dans les bornes",
      all(wild_trainer.TEAM_SIZE[0] <= len(h["team"]) <= wild_trainer.TEAM_SIZE[1] for h in hits))
check("Tirage : niveaux calés sur la moyenne (35) +/- la marge",
      all(35 - wild_trainer.LEVEL_MARGIN <= m["level"] <= 35 + wild_trainer.LEVEL_MARGIN
          for h in hits for m in h["team"]))
check("Tirage : type favori = type dominant du déclencheur",
      all(h["favored_type"] == "electric" for h in hits))
check("Tirage : identifiant au format wt:*", all(h["id"].startswith(wild_trainer.ID_PREFIX) for h in hits))
check("Tirage : une seule récompense, clé valide",
      all(len(h["reward"]) == 1 and h["reward"][0]["key"] in catalog for h in hits))

rng2 = random.Random(7)
sizes = [len(wild_trainer.draw(rng2, make_picker(rng2), [30], {"fire": 2.0})["team"]) for _ in range(3000)]
counts = {n: sizes.count(n) for n in range(2, 7)}
check("Taille : 2 à 6 apparaissent toutes", all(counts[n] > 0 for n in counts), counts)
check("Taille : 4 est la plus fréquente", max(counts, key=counts.get) == 4, counts)
check("Taille : 3 et 5 plus fréquentes que 2 et 6",
      min(counts[3], counts[5]) > max(counts[2], counts[6]), counts)
check("Pas de groupe sans niveau moyen (party vide) : None",
      wild_trainer.draw(random.Random(2), make_picker(random.Random(2)), [], {"electric": 3.0}) is None)
check("Picker qui ne trouve rien : None",
      wild_trainer.draw(random.Random(3), lambda w: None, [30], {"electric": 3.0}) is None)

log: list[dict[str, float]] = []
wild_trainer.draw(random.Random(4), make_picker(random.Random(4), log), [30], {"electric": 3.0})
check("Type favori : poids renforcé transmis au picker",
      log and log[0].get("electric") == 3.0 * wild_trainer.FAVORED_TYPE_WEIGHT, log[:1])

check("Genre : forme féminine seulement pour un prénom féminin",
      all((h["title_key"].endswith("_f") or h["title_key"] == "trainer.class.lass") if h["f"]
          else not h["title_key"].endswith("_f") for h in hits))
check("Genre : aucun garçon en Demoiselle",
      all(not (h["title_key"] == "trainer.class.lass" and not h["f"]) for h in hits))
fem = wild_trainer.female_names()
check("Genre : Demoiselle seulement avec un prénom féminin",
      all(n in fem for n, c in wild_trainer.identities() if c == "trainer.class.lass"))
check("Genre : Camille féminine, Sami masculin", "Camille" in fem and "Sami" not in fem)
identities = wild_trainer.identities()
only = identities[7]
pick = wild_trainer.pick_identity(random.Random(5), excluded=[i for i in identities if i != only])
check("Exclusion : seule identité restante renvoyée", pick == only, pick)
check("Exclusion : tout exclu renvoie None",
      wild_trainer.pick_identity(random.Random(6), excluded=identities) is None)

a = wild_trainer.draw(random.Random(42), make_picker(random.Random(42)), [30, 40], {"fire": 2.0})
b = wild_trainer.draw(random.Random(42), make_picker(random.Random(42)), [30, 40], {"fire": 2.0})
check("Déterminisme : même graine, même dresseur", a == b)

print()
if failures:
    print(f"{len(failures)} échec(s) : {', '.join(failures)}")
    sys.exit(1)
print("Tous les tests passent.")

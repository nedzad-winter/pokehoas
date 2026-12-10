"""Dresseurs de rencontre : tirage pur, sans base de données ni combat.

Un dresseur de rencontre est généré quand un déclencheur spawn (étape 3). Ce
module ne fait que tirer : prénom et classe, type favori, équipe, récompense.
Les dépendances externes sont passées en paramètres (picker d'espèces, niveaux
de l'équipe du joueur, rng), ce qui permet de les tester sans serveur.

Le picker doit renvoyer une espèce du pool DU joueur (spawn.pick_species avec
user_id) : déjà filtré par les générations débloquées, donc aucune espèce
verrouillée ne peut entrer dans l'équipe.
"""

from __future__ import annotations

import json
import random
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Iterable

DATA_DIR = Path(__file__).parent / "data"
KIND = "wild"
ID_PREFIX = "wt:"
TEAM_SIZE = (2, 6)          # bornes incluses
LEVEL_MARGIN = 2            # écart maximal autour de la moyenne de l'équipe du joueur
FAVORED_TYPE_WEIGHT = 2.0   # multiplicateur du type favori dans le tirage d'espèces

# Poids par taille : 2 et 6 existent, un peu moins que 3 et 5 ; 4 est le plus commun.
TEAM_SIZE_WEIGHTS = {2: 12, 3: 18, 4: 36, 5: 20, 6: 14}
Picker = Callable[[dict[str, float]], dict[str, Any] | None]
Identity = tuple[str, str]  # (prénom, clé de classe)


@lru_cache(maxsize=None)
def pool() -> dict[str, Any]:
    return json.loads((DATA_DIR / "trainers_pool.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def reward_table() -> list[dict[str, Any]]:
    return json.loads((DATA_DIR / "wild_trainer_rewards.json").read_text(encoding="utf-8"))["rewards"]


FEMALE_ONLY = {"trainer.class.lass"}  # Demoiselle : seulement avec un prénom féminin


def female_names() -> set[str]:
    return set(pool()["female"])


def names() -> list[str]:
    return pool()["female"] + pool()["male"]


def identities() -> list[Identity]:
    """Couples (prénom, classe de base) compatibles avec le genre du prénom."""
    feminine = female_names()
    return [(name, cls) for name in names() for cls in pool()["classes"]
            if name in feminine or cls not in FEMALE_ONLY]


def title_key_for(class_key: str, feminine: bool) -> str:
    """Clé de titre : forme féminine <classe>_f si le prénom est féminin."""
    if feminine and class_key not in FEMALE_ONLY:
        return class_key + "_f"
    return class_key


def pick_identity(rng: random.Random, excluded: Iterable[Identity] = ()) -> Identity | None:
    blocked = set(excluded)
    available = [ident for ident in identities() if ident not in blocked]
    return rng.choice(available) if available else None


def favored_type(type_weights: dict[str, float], rng: random.Random) -> str | None:
    """Type dominant du déclencheur (poids le plus élevé, > 0)."""
    positive = {t: w for t, w in type_weights.items() if w > 0}
    if not positive:
        return None
    best = max(positive.values())
    return rng.choice(sorted(t for t, w in positive.items() if w == best))


def party_average(party_levels: list[int]) -> int | None:
    if not party_levels:
        return None
    return round(sum(party_levels) / len(party_levels))


def draw_size(rng: random.Random) -> int:
    sizes = sorted(TEAM_SIZE_WEIGHTS)
    return rng.choices(sizes, weights=[TEAM_SIZE_WEIGHTS[n] for n in sizes], k=1)[0]


def draw_team(rng: random.Random, picker: Picker, size: int, average: int,
              favored: str | None, type_weights: dict[str, float]) -> list[dict[str, Any]] | None:
    weights = dict(type_weights)
    if favored:
        weights[favored] = weights.get(favored, 1.0) * FAVORED_TYPE_WEIGHT
    team = []
    for _ in range(size):
        species = picker(weights)
        if species is None:
            return None
        team.append({
            "species_id": species["id"],
            "name": species["name"],
            "level": max(1, average + rng.randint(-LEVEL_MARGIN, LEVEL_MARGIN)),
        })
    return team


def draw_reward(rng: random.Random) -> list[dict[str, Any]]:
    table = reward_table()
    entry = rng.choices(table, weights=[e["weight"] for e in table], k=1)[0]
    return [{"key": entry["key"], "quantity": rng.randint(*entry["quantity"])}]


def draw(rng: random.Random, picker: Picker, party_levels: list[int],
         type_weights: dict[str, float], excluded: Iterable[Identity] = ()) -> dict[str, Any] | None:
    """Un dresseur de rencontre complet, ou None (pas d'équipe, pas d'espèce disponible)."""
    average = party_average(party_levels)
    if average is None:
        return None
    identity = pick_identity(rng, excluded)
    if identity is None:
        return None
    name, class_key = identity
    feminine = name in female_names()
    favored = favored_type(type_weights, rng)
    team = draw_team(rng, picker, draw_size(rng), average, favored, type_weights)
    if team is None:
        return None
    return {
        "kind": KIND,
        "id": f"{ID_PREFIX}{rng.getrandbits(48):012x}",
        "name": name,
        "class_key": class_key,
        "title_key": title_key_for(class_key, feminine),
        "f": feminine,
        "favored_type": favored,
        "team": team,
        "reward": draw_reward(rng),
    }

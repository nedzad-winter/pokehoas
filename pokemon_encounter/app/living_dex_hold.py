"""Living-Pokedex protection (opt-in, see `app_user.living_dex_hold`).

With the option on, the player's best Pokemon of each species (team and box) is "protected": the one with the highest IV
total, then the highest level, then the oldest. A protected Pokemon can't be released, and evolving it into a species the
player already owns needs a confirmation (it would give up the Pokemon kept for the living Pokedex without adding anything
to it). The other copies of the species are free to be released or evolved. The protection is computed on the fly - the
only thing stored is the per-Pokemon exception `owned_pokemon.living_dex_hold_off` (set from the Pokemon's page), which
hands the protection over to the next best copy - and it is separate from the lock (`owned_pokemon.locked`,
`auto_lock_living_dex`), which keeps working as before.
Eggs are not counted: they are not Pokemon yet.
"""

from __future__ import annotations

import json
from typing import Any

from . import db, i18n


def enabled(user_id: str) -> bool:
    return db.user_living_dex_hold(user_id)


def owned_counts(user_id: str) -> dict[int, int]:
    """species_id -> how many of them the user owns (team and box)."""
    rows = db.query(
        "SELECT species_id, COUNT(*) AS n FROM owned_pokemon WHERE user_id = ? GROUP BY species_id", (user_id,))
    return {int(row["species_id"]): int(row["n"]) for row in rows}


def _iv_total(raw: Any) -> int:
    try:
        ivs = json.loads(raw) if isinstance(raw, str) else (raw or {})
    except ValueError:
        return 0
    return sum(int(value or 0) for value in ivs.values()) if isinstance(ivs, dict) else 0


def kept_ids(user_id: str) -> set[int]:
    """Per species, the id of the Pokemon the living Pokedex keeps: best IV total, then level, then the oldest.
    Pokemon the player took out of the protection (`living_dex_hold_off`) are not candidates."""
    rows = db.query(
        "SELECT id, species_id, level, ivs FROM owned_pokemon WHERE user_id = ? AND living_dex_hold_off = 0", (user_id,))
    best: dict[int, tuple[tuple[int, int, int], int]] = {}
    for row in rows:
        key = (-_iv_total(row["ivs"]), -int(row["level"] or 0), int(row["id"]))
        sid = int(row["species_id"])
        if sid not in best or key < best[sid][0]:
            best[sid] = (key, int(row["id"]))
    return {entry[1] for entry in best.values()}


def context(user_id: str) -> dict[str, Any]:
    """The setting, the owned counts and the kept Pokemon, computed once for a whole list of Pokemon."""
    on = enabled(user_id)
    return {"enabled": on, "counts": owned_counts(user_id) if on else {}, "kept": kept_ids(user_id) if on else set()}


def is_protected(row: dict[str, Any], ctx: dict[str, Any]) -> bool:
    if not ctx["enabled"] or int(row.get("living_dex_hold_off") or 0):
        return False
    return int(row["id"]) in ctx["kept"]


def _targets_of(species_id: int, ctx: dict[str, Any]) -> list[int]:
    cache = ctx.setdefault("_targets", {})
    if species_id not in cache:
        rows = db.query("SELECT DISTINCT to_species_id FROM evolution WHERE from_species_id = ?", (species_id,))
        cache[species_id] = [int(row["to_species_id"]) for row in rows]
    return cache[species_id]


def owned_targets(row: dict[str, Any], ctx: dict[str, Any]) -> list[int]:
    """Species this protected Pokemon could evolve into that the user already owns."""
    if not is_protected(row, ctx):
        return []
    return sorted(sid for sid in _targets_of(int(row["species_id"]), ctx) if ctx["counts"].get(sid, 0) > 0)


def describe(row: dict[str, Any], ctx: dict[str, Any] | None = None) -> dict[str, Any]:
    """Fields added to the Pokemon sent to the frontend."""
    if ctx is None:
        ctx = context(row.get("user_id") or "")
    return {
        "living_dex_enabled": bool(ctx["enabled"]),
        "living_dex_protected": is_protected(row, ctx),
        "living_dex_hold_off": bool(row.get("living_dex_hold_off")),
        "living_dex_owned_targets": owned_targets(row, ctx),
    }


def blocks_evolution(owned: dict[str, Any], to_species_id: int) -> bool:
    """True when evolving this Pokemon into `to_species_id` needs the player's confirmation."""
    ctx = context(owned["user_id"])
    return int(to_species_id) in owned_targets(owned, ctx)


def _name(species_id: int, lang: str) -> str:
    species = db.query_one("SELECT * FROM species WHERE id = ?", (species_id,))
    return db.species_display_name(species, lang) if species else str(species_id)


def evolution_message(owned: dict[str, Any], to_species_id: int, lang: str) -> str:
    name = owned.get("nickname") or _name(owned["species_id"], lang)
    return i18n.t(lang, "error.evolution_living_dex", name=name, to=_name(to_species_id, lang))

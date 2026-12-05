"""Living-Pokedex protection (opt-in, see `app_user.living_dex_hold`).

With the option on, a Pokemon that is the ONLY one of its species in the player's team and box is "protected": it can't be
released, and evolving it into a species the player already owns needs a confirmation (that evolution would add nothing
to the living Pokedex but would remove the species it comes from). The protection is computed on the fly - the only thing
stored is the per-Pokemon exception `owned_pokemon.living_dex_hold_off`, set from the Pokemon's page - and it is separate
from the lock (`owned_pokemon.locked`, `auto_lock_living_dex`), which keeps working as before.
Eggs are not counted: they are not Pokemon yet.
"""

from __future__ import annotations

from typing import Any

from . import db, i18n


def enabled(user_id: str) -> bool:
    return db.user_living_dex_hold(user_id)


def owned_counts(user_id: str) -> dict[int, int]:
    """species_id -> how many of them the user owns (team and box)."""
    rows = db.query(
        "SELECT species_id, COUNT(*) AS n FROM owned_pokemon WHERE user_id = ? GROUP BY species_id", (user_id,))
    return {int(row["species_id"]): int(row["n"]) for row in rows}


def context(user_id: str) -> dict[str, Any]:
    """The setting and the owned counts, computed once for a whole list of Pokemon."""
    on = enabled(user_id)
    return {"enabled": on, "counts": owned_counts(user_id) if on else {}}


def is_protected(row: dict[str, Any], ctx: dict[str, Any], counts: dict[int, int] | None = None) -> bool:
    """`counts` lets a bulk release pass its own running tally (Pokemon already taken out of the list)."""
    if not ctx["enabled"] or int(row.get("living_dex_hold_off") or 0):
        return False
    counts = ctx["counts"] if counts is None else counts
    return counts.get(int(row["species_id"]), 0) == 1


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

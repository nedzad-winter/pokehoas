"""Ajoute le champ `generation` (génération d'introduction) à chaque attaque de
pokemon_encounter/app/data/moves.json, d'après PokeAPI (/move/{nom}), et ajoute
Faux-Chage (false_swipe) si elle manque.

Le fichier n'est PAS réécrit par json.dumps : on insère seulement les lignes
nécessaires, pour que le diff ne montre que les vraies modifications.

Usage (depuis la racine du dépôt) :
    py -X utf8 scripts/build_move_generations.py
"""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOVES = ROOT / "pokemon_encounter" / "app" / "data" / "moves.json"
POKEAPI = "https://pokeapi.co/api/v2/move"
ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9}
ENTRY_OPEN = re.compile(r'^ "([a-z0-9_]+)": \{$')
FALSE_SWIPE = {
    "name": "False Swipe", "name_de": "Trugschlag", "type": "normal",
    "power": 40, "accuracy": 100, "category": "physical", "min_level": 1,
    "leaves_1hp": True,
}


def fetch_generation(key: str) -> int | None:
    name = key.replace("_", "-")
    request = urllib.request.Request(f"{POKEAPI}/{name}", headers={"User-Agent": "PokeHOAS"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            data = json.loads(response.read().decode("utf-8"))
    except Exception as exc:  # noqa: BLE001 - on signale et on continue
        print(f"  erreur : {key} ({exc})")
        return None
    match = re.fullmatch(r"generation-([ivx]+)", data["generation"]["name"])
    return ROMAN[match.group(1)] if match else None


def main() -> int:
    raw = MOVES.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    moves = json.loads(text)
    keys = list(moves) + ([] if "false_swipe" in moves else ["false_swipe"])

    gens: dict[str, int] = {}
    missing: list[str] = []
    for index, key in enumerate(keys, 1):
        gen = fetch_generation(key)
        if gen is None:
            missing.append(key)
        else:
            gens[key] = gen
        time.sleep(0.05)
        if index % 40 == 0:
            print(f"  {index}/{len(keys)}")
    if missing:
        print(f"ECHEC : {len(missing)} attaque(s) sans génération : {missing}")
        print("Rien n'a été écrit.")
        return 1

    out: list[str] = []
    current = None
    for line in text.split("\n"):
        match = ENTRY_OPEN.match(line)
        if match:
            current = match.group(1)
            out.append(line)
            continue
        if current is not None and line in (" }", " },"):
            if not out[-1].endswith(","):
                out[-1] += ","
            out.append(f'  "generation": {gens[current]}')
            out.append(line)
            current = None
            continue
        out.append(line)

    if "false_swipe" not in moves:
        close = len(out) - 1 - out[::-1].index("}")
        assert out[close - 1] == " }", f"fin de fichier inattendue : {out[close - 1]!r}"
        out[close - 1] = " },"
        fields = dict(FALSE_SWIPE, generation=gens["false_swipe"])
        items = list(fields.items())
        block = [' "false_swipe": {']
        for n, (name, value) in enumerate(items):
            comma = "," if n < len(items) - 1 else ""
            block.append(f"  {json.dumps(name)}: {json.dumps(value, ensure_ascii=False)}{comma}")
        block.append(" }")
        out[close:close] = block

    new_text = "\n".join(out)
    data = json.loads(new_text)
    assert len(data) == len(keys), f"{len(data)} attaques au lieu de {len(keys)}"
    for key, move in moves.items():
        for field, value in move.items():
            assert data[key][field] == value, f"valeur modifiée : {key}.{field}"
    for key, gen in gens.items():
        assert data[key]["generation"] == gen, f"génération incohérente : {key}"

    if crlf:
        new_text = new_text.replace("\n", "\r\n")
    MOVES.write_bytes(new_text.encode("utf-8"))

    by_gen: dict[int, int] = {}
    for gen in gens.values():
        by_gen[gen] = by_gen.get(gen, 0) + 1
    print(f"ok : {len(gens)} attaques, par génération : {dict(sorted(by_gen.items()))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

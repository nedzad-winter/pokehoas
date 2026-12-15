from pathlib import Path

html = Path("pokemon_encounter/www/index.html").read_text(encoding="utf-8")


def test_living_dex_hold_ui():
    assert "(!view.locked || p.locked || p.living_dex_protected)" in html
    assert "living_dex_hold.evolve_confirm', { name: p.name" not in html
    assert "living_dex_hold.evolve_confirm', { name: monName(p)" in html
    assert ".dex-hold-mark { cursor: default; position: relative;" in html
    assert ".box-slot .dex-hold-mark { position: absolute;" in html
    assert "strong .dex-hold-mark" not in html


if __name__ == "__main__":
    test_living_dex_hold_ui()
    print("ok")

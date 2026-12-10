from pathlib import Path

html = Path("pokemon_encounter/www/index.html").read_text(encoding="utf-8")


def test_box_search_debounce():
    assert "let boxSearchTimer" in html and "boxSearchToken" in html
    assert "setSelectionRange(keep[0], keep[1])" not in html


if __name__ == "__main__":
    test_box_search_debounce()
    print("ok")

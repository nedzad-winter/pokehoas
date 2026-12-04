from pathlib import Path

html = Path("pokemon_encounter/www/index.html").read_text(encoding="utf-8")


def test_lock_icon_top():
    assert ".box-slot img.lock-mark { position: absolute; top: 4px; left: 4px;" in html
    assert ".box-slot .box-sel ~ img.lock-mark { left: 26px; }" in html
    assert ".box-slot img.lock-mark { position: absolute; bottom:" not in html


if __name__ == "__main__":
    test_lock_icon_top()
    print("ok")

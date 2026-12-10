import json
import re
from pathlib import Path

html = Path("pokemon_encounter/www/index.html").read_text(encoding="utf-8")
I18N = Path("pokemon_encounter/app/data/i18n")


def test_sticky_header():
    assert "function applyStickyHeader(" in html and "STICKY_HEADER_KEY" in html
    assert "body.sticky-header header" in html and "body.sticky-header nav" in html
    assert "id=\"stickyHeaderPick\"" in html
    for lang in ("en", "de", "es", "fr", "it", "ja", "ko", "pl"):
        text = (I18N / f"{lang}.json").read_text(encoding="utf-8")
        strings = json.loads(text)
        assert strings["sticky_header.setting"] and strings["sticky_header.setting_hint"], lang
        keys = re.findall(r'^  "([^"]+)":', text, re.M)
        assert keys == sorted(keys), f"{lang}: keys not sorted"


if __name__ == "__main__":
    test_sticky_header()
    print("ok")

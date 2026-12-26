"""Tests de la meteo du jeu (daytime.py) : correspondance HA, tirage, modes.

Aufruf:  py -X utf8 tests/test_weather.py
"""

from __future__ import annotations

import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pokemon_encounter"))

TMP = tempfile.mkdtemp(prefix="pokemon-weather-test-")
os.environ["POKEMON_DATA_DIR"] = TMP
os.environ["SUPERVISOR_TOKEN"] = "dummy"

from app import daytime  # noqa: E402

failures: list[str] = []


def check(label, ok):
    print(f"[{'ok  ' if ok else 'FAIL'}] {label}")
    if not ok:
        failures.append(label)


NIGHT = datetime(2026, 1, 1, 22)
DAY = datetime(2026, 1, 1, 12)

# Correspondance HA
check("HA sunny -> sun", daytime.game_weather_from_ha("sunny") == "sun")
check("HA clear-night -> clear", daytime.game_weather_from_ha("clear-night") == "clear")
check("HA pouring -> rain", daytime.game_weather_from_ha("pouring") == "rain")
check("HA lightning-rainy -> storm", daytime.game_weather_from_ha("lightning-rainy") == "storm")
check("HA snowy-rainy -> snow", daytime.game_weather_from_ha("snowy-rainy") == "snow")
check("HA partlycloudy -> cloudy", daytime.game_weather_from_ha("partlycloudy") == "cloudy")
check("HA etat inconnu -> clear", daytime.game_weather_from_ha("tornado") == "clear")
check("HA unavailable -> None", daytime.game_weather_from_ha("unavailable") is None)
check("HA absent (None) -> None", daytime.game_weather_from_ha(None) is None)

# Pool jour / nuit
check("nuit : jamais de soleil", all(
    daytime.random_weather(NIGHT) != "sun" for _ in range(200)))
check("nuit : pool sans sun", "sun" not in daytime.NIGHT_WEATHER)
check("jour : sun possible", "sun" in daytime.DAY_WEATHER)

# Tirage par heure : stable pendant l'heure, deterministe
a = daytime.random_weather(datetime(2026, 1, 1, 12, 5))
b = daytime.random_weather(datetime(2026, 1, 1, 12, 55))
check(f"meme heure -> meme meteo ({a} / {b})", a == b)
check("tirage deterministe (appels repetes)", all(
    daytime.random_weather(DAY) == daytime.random_weather(DAY) for _ in range(20)))
check("tirage valide", daytime.random_weather(DAY) in daytime.DAY_WEATHER)

# Tirage par combat : toujours dans le pool
check("par combat : jour dans le pool", all(
    daytime.random_weather(DAY, per_fight=True) in daytime.DAY_WEATHER for _ in range(200)))
check("par combat : nuit sans sun", all(
    daytime.random_weather(NIGHT, per_fight=True) != "sun" for _ in range(200)))

# Modes
check("mode off -> None", daytime.weather_for("off", DAY) is None)
check("mode inconnu -> None", daytime.weather_for("", DAY) is None)
check("mode random -> meteo valide", daytime.weather_for("random", DAY) in daytime.WEATHER_KINDS)
daytime._weather_state = "rainy"
check("mode ha -> lit l'etat en cache", daytime.weather_for("ha") == "rain")
daytime._weather_state = None
check("mode ha sans entite -> None", daytime.weather_for("ha") is None)

from app import db  # noqa: E402
check("weather_mode par defaut off", db.DEFAULT_SETTINGS["weather_mode"] == "off")
check("weather_per_fight par defaut faux", db.DEFAULT_SETTINGS["weather_per_fight"] is False)
check("weather_mode: choix valides", db.SETTING_CHOICES["weather_mode"] == ("off", "ha", "random"))

print()
if failures:
    print(f"{len(failures)} echec(s) : {failures}")
    sys.exit(1)
print("Tous les tests de weather passent.")

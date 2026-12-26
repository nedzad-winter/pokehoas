# Changelog

## 1.5.5-beta

Day/night from Home Assistant, game weather, three new battle abilities and faster browsing, all by **@vicdilou** – thank you!

- Day and night now follow Home Assistant's `sun.sun` entity (Dusk Ball, day/night evolutions);
  without it the local clock is used as before.
- New game weather setting (Admin > Game settings): off, from a Home Assistant `weather.*` entity
  (new add-on option `weather_entity`) or random. Off by default; the weather has no effect on
  battles yet.
- Abilities: Shell Armor blocks critical hits, Mummy passes to physical attackers, Parental Bond
  adds a second, weaker hit.
- Pokémon and Pokédex windows: previous/next arrows (also with the ← and → keys), following the
  displayed order.
- Fix: the search field in the battle team picker keeps its focus while typing.
- Fix: French ability descriptions no longer show a literal "\n".

## 1.5.4-beta

Attack lock, TM generation filter and evolution card improvements, all by **@vicdilou** – thank you!

- New "Attack lock" setting (under region lock): restrict which move generations can be used.
  Off by default, so nothing changes for existing players. Admins can edit it per account.
- TMs: locked by the move's generation (buying and teaching); the shop hides locked TMs and
  offers a generation filter.
- Fix: False Swipe never knocks out the target (leaves 1 HP); its TM costs 20000.
- AttackDex: search matches the displayed (translated) move name.
- Evolution card: centered names, "owned" badge, translated time of day, items and use-move,
  French label spacing.

## 1.5.3-beta

Interface improvements and a fix, all by **@vicdilou** – thank you!

- Settings > General: new option "Keep the header visible when scrolling". The header with your
  name and money stays at the top, with the tabs right below it; on the battle team screens the
  title row with its buttons stays visible too. Off by default, saved per device.
- Box: typing fast in the search field no longer scrambles the letters.
- Box: the lock mark moved to the top-left corner of the card, so it no longer covers the HP bar.

## 1.5.2-beta

Interface improvements, all by **@vicdilou** – thank you!

- Box: a search field filters by name, and the yes/no filters (shiny, favorites, locked,
  duplicates, can evolve) are grouped in one "Filters" menu that shows how many are active.
  The same menu is used when picking a battle team.
- Box: new sort orders "Newest first" and "Oldest first" (order of arrival in your collection).
- Battle team screens: the "Fight" and "Use this team" buttons sit in the header row, so you no
  longer have to scroll down to start the battle, also on phones.
- League list: trainers no longer repeat the title their group heading already shows
  (e.g. "Gym Leader"), and the group headings are bold.
- French: shorter filter labels and further translation fixes.

## 1.5.1-beta

- Gym difficulty "Generation limit" and "Same generation" no longer lock you out of rematches:
  once you have cleared a region (champion beaten), its trainers are open to any team again.
  Regions you have not cleared yet keep the limit. The setting's description says so.

## 1.5-beta

Level-up evolutions that the games tie to something other than a level now work.

- Evolutions that showed only "Level up" (no level) can now be triggered: Lickitung needs to know
  Rollout, Tangela/Yanma/Piloswine Ancient Power, Mime Jr./Bonsly Mimic, Aipom Double Hit,
  Girafarig Twin Beam, Dunsparce Hyper Drill, Steenee Stomp, Poipole Dragon Pulse, Dipplin Dragon
  Cheer and Clobbopus Taunt. Mantyke needs a Remoraid in the party. Happiny (Oval Stone, day),
  Gligar (Razor Fang, night) and Sneasel (Razor Claw, night) need to hold their item, which is
  used up. Pawmo, Bramblin and Rellor (1,000 steps) evolve at a fixed level. The requirement is
  shown in the evolution line.
- New moves: Rollout, Mimic, Double Hit, Twin Beam, Hyper Drill, Taunt and Dragon Cheer, with the
  real Gen 9 learnsets. Taunt blocks status moves for 3 turns, Mimic uses the target's last move
  and Dragon Cheer raises the critical-hit stage.
- New items: Oval Stone, Razor Fang and Razor Claw (shop and held item), TMs for Taunt and Dragon
  Cheer. Everything is translated into all 8 languages.
- The evolution data is reloaded from PokeAPI once on the first start after the update.

## 1.4.1-beta

Another big thank you to **@vicdilou** for the item and battle translations. Merci !

- Translations (by @vicdilou): item names and descriptions in es, fr, it, ja and ko, also in the
  battle log, rewards and error messages. The battle window shows species names in your language.
- Team codes (by @vicdilou): codes now accept level-up and egg moves, and their error messages
  are translated.
- Every supported language now gets the full game: text that was still English or German only
  (admin and settings messages, login errors, achievement titles, trigger categories, HP and IV
  labels) follows the player's language.
- Trainers have their official names in es, fr, it, ja and ko. Polish keeps the English game
  names, as the games have no Polish release.
- Item and ability descriptions are complete in every language, including Polish.
- Mega and Primal forms, region names and prize money follow the player's language in battle
  logs and rewards.
- Fix: five German Paldea trainer names now match the games (Ronah, Kombu, Cay, Sinius, Sagaria).

## 1.4-beta

A big thank you to **@vicdilou**, who contributed most of this release: PokeHOAS now speaks
your language far beyond the menus. Merci beaucoup!

- Translations (by @vicdilou): species, ability, move, type, nature and biome names, plus
  ability descriptions, now appear in the player's language (es, fr, it, ja, ko, and German
  nature names). This covers team and box cards, the Pokémon detail sheet, search filters,
  the zone form and the battle log. Search ignores accents and upper/lower case.
- Header (by @vicdilou): a globe language picker on the right that lists every language in
  its own language. **Poll now** shows a short toast instead of a blocking message.
- Queue (by @vicdilou): the auto-rules now sit in a slim full-width bar above the encounter cards.
- Box (by @vicdilou): new **Duplicates only** filter.
- Fix: a battle left behind by a dropped connection or a closed tab no longer blocks starting
  a different battle type (gym/league, PvP, wild) until it times out.
- Fix: hatched Pokémon follow the same auto-lock rules as caught ones (living dex, first
  catch, shiny, legendary), so a hatchling the living dex still needs can't be released by
  accident.
- Fix: catches thrown straight from the queue now show up in the History tab.
- Fix: locked Pokémon show the lock badge in the Team tab's party list too.
- Fix: the Pokédex sprite-style picker only offers games from the species' own generation
  onward.
- Fix: the standalone Docker image builds for armv7 again.

## 1.3-beta

- PokeHOAS now also runs **without Supervisor** (Home Assistant Container): a standalone
  Docker image (`ghcr.io/nedzad-winter/pokehoas`) configured with environment variables,
  see [DOCKER.md](DOCKER.md). Users log in with their Home Assistant account; a reverse
  proxy with forward auth (Authelia, Authentik, …) is supported as well.
- Admins can download a consistent backup of the database (**Settings → Admin → Download
  backup**). The standalone image additionally keeps daily snapshots.
- Security: the identity source is now an explicit auth mode. Ingress headers are only
  trusted in the add-on, and the no-login dev mode is never picked by accident.
- Pokédex: the status filter has a new option **Not in team or box**, which lists the species
  you don't own a copy of right now. Handy for spotting gaps in the living Pokédex.
- Poké Mart: you can buy up to 999 of an item at once (was 99).
- Fix: confirmations and messages now use the app's own dialog instead of the browser's.
  A browser that blocks pop-ups ("don't let this site prompt you again") or the Home
  Assistant companion app could suppress them, so buttons such as **Accept trade**,
  release or evolve silently did nothing.
- Fix: the Training card now follows the **Dojo Master** achievement, so an achievement
  granted by an admin unlocks it right away.

## 1.2-beta

- New setting **Auto-lock catches the living Pokédex needs** (Settings → General, off by
  default): a catch starts locked while its evolution line still needs it to be owned
  complete at the same time in team or box. The line is worked out per evolution tree –
  Pokémon only evolve forward, gender-bound evolutions (Kirlia → Gallade) count per gender –
  so with two Eevee, a Flareon and an Umbreon another Eevee locks (five still needed),
  while a second Flareon stays unlocked.
- Auto rules: new condition **Needed for the living Pokédex**, new action **Lock the catch**
  (as in my settings / always / if the living Pokédex needs it) and a new template
  **Fill the living Pokédex**.
- Fix: the Admin tab under Settings stayed blank (Triggers and Zones & Biomes views were
  missing from the build).

## 1.1-beta – first public release

- Home Assistant events (motion, door/window, lights & switches, zones, …) spawn wild
  Pokémon into each Home Assistant user's own queue.
- Turn-based battles and catching in a web app (Ingress): type chart, STAB, status effects,
  abilities, moves, held items, Mega Evolution, auto-battle and per-player auto rules.
- Pokédex for Generations 1–9 with rarity tiers, shinies, IVs/EVs, breeding and eggs.
- Gyms & League for nine regions, fought in order (gym 1 → Elite Four → champion), with
  badges, TMs and per-player difficulty settings; clearing a region unlocks new spawns.
- Multi-user: separate team, bag, Pokédex and money per HA user; trading and PvP against
  an AI copy of another player's team.
- Poké Mart, daily challenges, achievements, battle history.
- Admin panel for trigger management, player editing and game settings.
- UI in English, Deutsch, Español, Français, Italiano, 日本語, 한국어 and Polski.

# LAST ECHO

A neon arena wave-survival game in a single Python file (`main.py`), built with
pygame-ce. Runs on desktop (Windows/macOS/Linux) and in the browser via
[pygbag](https://pygbag.readthedocs.io/) (WebAssembly).

## Features

- Endless waves with a threat-budget Director; THE ECHO boss (waves 5/15) and
  THE ARCHITECT boss (waves 10/20) with three phases and a defensive segment.
- Six weapons (Pistol, Scatter, Beam, Arc, Railgun, Ricochet), each upgradeable
  MK1–MK3 in the between-wave shop.
- Enemies: Stalker, Ranger, Brute, Bomber, Ravager, Splitter, Shielder,
  Phantom, Marksman, Mine Layer, plus elites and two bosses.
- Player abilities: dash (upgradeable), Echo ghost replay (E), four stacking
  passives (Resonance, Phase Dash, Momentum, Second Wind).
- Four themed arenas with cover, destructibles and hazards; flow-field enemy
  navigation; generated sound and music (no asset files).
- Online leaderboard (Neon) with local fallback; mouse/keyboard settings,
  key rebinding, 1280x720 logical resolution with letterboxed 16:9 scaling.

## Run (desktop)

```bat
git clone https://github.com/Salem-Awata/last-echo.git
cd last-echo
python -m venv .venv
.venv\Scripts\activate        # Windows (source .venv/bin/activate elsewhere)
pip install pygame-ce
python main.py
```

## Run (browser)

```bat
pip install pygbag
python -m pygbag --build      # output in build/web; serve that folder
```

## Controls (defaults)

WASD move · mouse aim · hold left click fire · Space dash · E Echo ·
1–6 / Q / mouse wheel weapons · P or Esc pause · F11 fullscreen ·
M mute · +/- volume · F3 debug stats · F9 jump to wave 10 (debug) ·
F10 monster viewer (disabled in release; set `MONSTER_VIEWER_ENABLED = True`).

## Tests

Headless with real pygame-ce:

```bat
set SDL_VIDEODRIVER=dummy && set SDL_AUDIODRIVER=dummy
python test_b.py          & python test_input.py   & python test_auto_s1.py
python test_auto_s5.py    & python test_auto_s6.py & python test_release.py
```

See `CONTRIBUTING.md` for the full list and the project rules for editing
`main.py`; see `HANDOFF.md` and `docs/ARCHITECTURE.md` for how the game is put
together, and `docs/BALANCE.md` for tuning values and measured data.

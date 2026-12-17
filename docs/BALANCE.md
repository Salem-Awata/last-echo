# BALANCE

All tuning values live in `main.py` CONFIG/DATA (`BAL_*`, `ENEMY_DEFS`,
`WEAPONS`, `ENEMY_SPEED_CAP`, `ELITE_FAST_CAP`, `BAL_WAVE_BUDGETS`, `CARDS`).
Ordinary enemy HP is at the main-branch baseline; weapon damage untouched;
bosses unchanged (Echo 420, Architect 620).

## Player and enemies

| Value | Setting |
|---|---|
| Player HP / speed | 100 / 235 px/s |
| Ordinary pursuit cap | 75% of player speed (`ENEMY_SPEED_CAP`) |
| Fast elite cap | 88% (`ELITE_FAST_CAP`) |
| Wave budgets 1–9 | 6, 8, 12, 15, 12, 20, 24, 28, 20 (5 and 9 breathers, 10 boss) |
| Costs | Stalker 1, Ranger 2, Bomber 2, Ravager 2, Splitter 2, Phantom 3, Marksman 3, Mine Layer 3, Brute 4, Shielder 4 |
| First waves | Stalker 1, Ranger 3, Ravager 4, Bomber 5, Brute/Splitter/Mine Layer 6, Phantom 7, Shielder 8, Marksman 11 |

## Measured data (headless bot, pygame-ce 2.5.8, `bot_s8.py`)

- Pistol time-to-kill, single Stalker (hp 14, dmg 10/hit): 2 hits; the bot
  registered kills at 1.65 s against a moving target. Hit registration
  verified: with a static target and clear LOS every shot that reaches the
  target lands (an earlier "0 hits" reading was a bot aim bug, not the game).
- Invulnerable bot, real input path, per-wave (waves 1–4): 12.6 s / 0 dmg,
  25.1 s / 20 dmg, 30.1 s / 6.6 dmg, 36.2 s / 75 dmg. A mortal bot (3 lives,
  no dodging skill) died on waves 2–4 — early waves punish standing still;
  enemies hit hard in melee (Stalker 10 per contact).
- Frame time (headless, `perf_s8.py`, 240 frames): 10 enemies 4.99 ms mean /
  6.41 p95 · 30 enemies 5.65 / 6.39 · 60 enemies 7.30 / 8.53 ·
  Architect boss 3.33 / 3.63 · Echo 3.13 / 3.35. 40-enemy heavy-FX profile
  (`perf_profile.py`): 7.85 ms mean / 8.82 p95. Target 16.67 ms: met headless.

## What a bot cannot judge (owner playtest)

- Feel of wave 4 (Ravager introduction) and wave 8 (elites) difficulty spikes.
- Whether early melee damage (10/contact) plus knockback feels fair.
- Boss phase pacing on wave 10 and the P2 defensive segment window.
- Fun of the Ricochet rifle and Mine Layer; shop prices (base 12–22).

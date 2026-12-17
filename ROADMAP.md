# LAST ECHO — ROADMAP

## Current state

Stage R resolution refactor COMPLETE as of ENTRY 43: the game runs on ONE central
resolution setting — `LOGICAL_W, LOGICAL_H = 1280, 720` (1.5x letterboxed upscale to
a 1920x1080 window; native 1920x1080 works by changing only that constant but is NOT
the default because its frame time is 11.07 ms mean / 12.48 ms p95 vs 7.65/8.87 at
1280x720). Layout scale S = W/960 (SY = H/640) drives the wider 16:9 arena, UI
panels, fonts, sprites, caches and FX; gameplay distances stay in world units.
Stage M gameplay-core rebuild (S1-S7) remains complete as of ENTRY 40. The old
snapshot copies (`main_backup_R.py`, `main_stage_R_1.py` ... `main_stage_R_4.py`)
were removed from the repository; recover them from git history if needed. All twenty test
suites (incl. new `test_r.py`) pass headless with real pygame-ce 2.5.8; pygbag
0.9.3 --build packs a clean main.py-only folder (server never started). Real
visible-window, browser and itch checks remain owner-side (NOT RUN in sandbox).

## Stage plan

- S1 Collision and line-of-sight core — coordinate convention, obstacle taxonomy,
  raycast primitives, swept projectile sub-steps, swept movement with slide,
  fire-origin raycast, LOS-gated explosions.
- S2 Navigation — 20 px grid with SMALL/LARGE clearance, Dijkstra flow field
  (recompute <= 0.25 s, staggered), A* queue (<= 2 requests/frame, 400-node cap),
  spatial-hash separation, whisker avoidance, stuck rescue, attack tokens,
  validated spawn gates.
- S3 Enemy state machine and roster — shared state enum with enter/update/exit,
  detection + memory + reaction delay, per-kind behaviours (STALKER/BRUTE/RAVAGER/
  RANGER/MARKSMAN/PHANTOM/SHIELDER), elites and mini-boss.
- S4 Arena redesign — four industrial layouts with lanes, chokepoints, cover,
  destructible clusters, hazards; connectivity asserted at LARGE clearance.
- S5 Boss rebuild — THE ARCHITECT on waves 10/20: entrance, data-driven state
  machine, six attacks with telegraphs, three phases, P2 defensive segment,
  defeat sequence and rewards.
- S6 Wave progression and feel — documented wave schedule 1-12, combat feedback,
  new generated sounds, reduce-flash/colorblind respect.
- S7 Performance, tests, docs — frame-time budgets, extended headless test suite,
  pygbag build check, doc updates.

## Architecture (Stage M result)

- Collision: ground-plane convention (z visual only); obstacle taxonomy SOLID /
  COVER / DESTRUCTIBLE (crates hp30, barrels hp12 explosive) / DECORATIVE;
  `raycast(x0,y0,x1,y1,radius,mask)` masks move/shot/los; projectiles sub-step at
  PROJ_SUBSTEP 9 px with swept segment tests; movement is swept with slide.
- Navigation: NavGrid 20 px cells, clearance S=14/L=30, dirty-flag rebuild
  (<2 ms), Dijkstra flow fields to the player (<= 0.25 s, staggered per class),
  A* queue (<= 2 requests/frame), 64 px spatial-hash separation, attack tokens
  (melee cap 3+min(3,wave//6), ranged cap 3), stuck rescue, nav-validated gates.
- Enemies: shared EST_* state layer (idle/detect/pursue/attack/reposition/stun,
  2 s memory, 0.18-0.42 s reaction) over a per-kind BEHAVIOURS table; roster
  STALKER/BRUTE/RANGER/MARKSMAN/PHANTOM/RAVAGER/SPLITTER/SHIELDER/BOMBER/ECHO.
- Boss: THE ARCHITECT (waves 10/20) — BOSS_ATTACKS table (HEAVY STRIKE, SHOCKWAVE,
  BARRAGE, CHARGE, DENIAL, SUMMON), BSM states INTRO/SEARCH/ATTACK/DEFENSIVE/
  ENRAGED/STAGGERED/DEFEATED, phases 66%/33%, P2 conduit defensive segment,
  3 s defeat sequence with rewards; Echo stays on waves 5/15.
- Waves: documented 1-12 introduction schedule in build_wave; Director threat
  budget retained (budget 6+wave*4).

## Files

- `main.py` — the game (single file, see the MAP comment for section lines).
- `le_harness.py` — shared headless loader (real pygame-ce, SDL dummy).
- Tests (20 suites, all green headless): `test_b.py`, `test_release.py`,
  `test_stage_a.py`, `test_stage_bc.py`, `test_step1.py`, `test_step2.py`,
  `test_r.py`, `test_s1.py` ... `test_s5.py`, `test_s7.py`,
  `test_input.py`, `test_auto_s1.py` ... `test_auto_s6.py` — see
  CONTRIBUTING.md for the coverage table.
- Tools: `perf_profile.py`, `perf_s8.py`, `bot_s8.py` — performance profiles
  and the balance/TTK probe bot.
- Docs: `README.md`, `CONTRIBUTING.md`, `HANDOFF.md`, `PROGRESS.md`,
  `docs/ARCHITECTURE.md`, `docs/BALANCE.md`.
- Assets in repo: `audit/` (gameplay screenshots), `mockups/` (UI mockups A1/A2/A3).

## Done milestones (see AI HANDOFF LOG in main.py for detail)

Entries 1-32: core game, weapons/monsters, Neon leaderboard, audio, settings,
performance passes, fake-3D arenas, sprite caches, release engineering.

## Known issues

- Neon schema migration not applied; online score writes fall back locally.
- Browser audio audibility and itch embedding unverified.
- Frame budget: 40-enemy heavy-FX profile ~6.4-6.6 ms mean / 6.7-8.3 ms p95
  headless desktop; browser target is 16.7 ms and runs ~3-8x slower, so the
  adaptive FX scaler still carries the low-end case. AI+nav costs are inside
  budget (nav rebuild <2 ms); the bulk of frame time is cached-surface blitting.
- Boss adds and conduits count toward MAX_ENEMIES/MAX_OBSTACLES caps as designed;
  denial zones cap at 12 dynamic hazards.

## What to test by hand

See HANDOFF.md.

## Overhaul status (2026-12-16)

Steps 1-5 of the audit/balance/visual overhaul are DONE and pushed to PR #1
(branch vibe/stage-r-16x9-73bcff); Step 6 verification complete headless.
Balance now lives in the BAL_* block above ENEMY_DEFS (percent-of-player table,
BAL_WAVE_BUDGETS). Boss arena is index 4 (waves 10/20). Tuning telemetry:
[LE-TUNE] lines on stdout per wave clear/death. Known risk: trash-mob TTK rose
with the percent table while weapon damage is unchanged - retune weapons after
a playtest. Browser runtime and visible-window checks remain owner-side.

## Autonomous session (S0–S9) — COMPLETE as of ENTRY 58

Branch `auto/s1-stabilize` (from `vibe/aim-speed-wheel-73bcff` @ ec2a24c).
Stage table with per-stage commits in `PROGRESS.md`; verification labels are
honest: everything below is headless-tested with real pygame-ce 2.5.8; no
visible-window, browser or itch check was possible in this sandbox (NOT RUN).

- S0 audit + baseline: all suites green, feature table in PROGRESS.md.
- S1 stabilize: aim invariant (16 angles x 3 ranges x stand/move/dash) +
  10,000-frame random-input soak — passed without game changes.
- S2 UI system: session palette + PAD/GAP/RADIUS, shop rebuilt to mockup A3
  with one shared card rect for draw and click.
- S3 combat feel: directional damage edge flash; telegraph floors asserted.
- S4 Echo ghost ability (E, 4 s replay, 50% dmg, 12 s cooldown, taunt).
- S5 Ricochet rifle (2 wall bounces), HUD 6-slot fit.
- S6 passives (Resonance/Phase Dash/Momentum/Second Wind, stack cap 2) +
  Mine Layer monster and Mine entity (MAX_MINES 24).
- S7 seeded arenas: SKIPPED (could-stage, time budget).
- S8 balance/perf: `bot_s8.py` TTK + per-wave telemetry, `perf_s8.py`
  10/30/60-enemy + boss + Echo profiles (all under 16.67 ms headless); no
  balance change needed (HP already at baseline, weapons untouched).
- S9 release: `MONSTER_VIEWER_ENABLED = False`, debug text off by default,
  README/CONTRIBUTING/docs/ created, pygbag build verified, suite green.

# LAST ECHO — HANDOFF

Read this file, ROADMAP.md, and the AI HANDOFF LOG at the top of main.py
(ENTRY 33 is the latest; there is no ENTRY 4) before touching main.py.

## PROJECT RULES

1. Everything stays in ONE file: main.py.
2. NEVER remove a working feature. Extend, don't rewrite.
3. Every AI that touches the file ADDS an entry to the log (never edits old ones).
4. Keep: async main loop with `await asyncio.sleep(0)`, `asyncio.run(main())` as the
   LAST line, no numpy, no threads, no input(), no image files (shapes only).
5. Keep enemies / particles / bullets capped (MAX_* constants) for web performance.
6. Do NOT touch NetLeaderboard or any leaderboard / networking / storage code.

## RUNNING TESTS

Owner machine: `C:\Dev\last_echo\.venv\Scripts\python.exe` (real pygame-ce required).
Headless: set `SDL_VIDEODRIVER=dummy` and `SDL_AUDIODRIVER=dummy`.

- `python test_b.py` — broad regression, waves through 14+.
- `python test_release.py` — AST contract checks (async tail, no numpy/threading/input).
- `python test_stage_a.py` — Stage A anchors, aim, muzzle contract.
- `python test_stage_bc.py` — Stage B/C movement feel and world contracts.

Packaging: run `python -m pygbag --build` from a clean folder containing only main.py
(do NOT start the server).

## SOURCE MAP (approximate line ranges, check the MAP comment in main.py)

- CONFIG 248-380, HELPERS 381-515, DATA 516-943, AUDIO 944-1182,
  ENTITIES 1183-2024, WORLD/LEVEL 2025-2475, GAME+UI 2476-4279, MAIN 4280-4405.

## ARCHITECTURE NOTES (for the Stage M rebuild)

- Coordinate convention: entities live on the ground plane (x, y); z (height) is
  visual only (BULLET_Z, SPRITE_FOOT). All collision uses ground footprints.
- Obstacles: SOLID (blocks movement + projectiles + LOS), COVER, DESTRUCTIBLE,
  DECORATIVE; hazards are floor zones.
- `raycast(x0, y0, x1, y1, radius, mask)` returns the earliest hit + normal.
- Navigation: 20 px grid, clearance classes SMALL/LARGE, Dijkstra flow field to the
  player recomputed at most every 0.25 s, A* queue for targeted paths, spatial-hash
  separation, attack tokens.
- Boss (wave 10/20): data-driven state machine, phases at 66%/33%, attack table with
  telegraph/windup/active/recovery, defensive segment in P2, defeat rewards.

## KNOWN ISSUES / LIMITS

- Neon table migration not applied; online writes fall back to local scores.
- Browser audio audibility and itch embedding not fully verified.
- pygbag runtime needs the loader patch (tools/patch_pygbag_loader.py on owner machine).

## WHAT TO TEST BY HAND

- Shooting a wall from touching distance — no shots through the wall.
- Enemies navigating around obstacles instead of hugging walls.
- Ranged enemies never firing without line of sight.
- Wave 10 boss: all three phases, defensive segment, defeat rewards, wave 11 start.
- Online leaderboard still working in the browser build.

## Stage M rebuild progress (sandbox session, 2026-12-16)
- S1 collision/LOS core: DONE (ENTRY 34). Ground-plane convention, raycast masks, sub-stepped
  projectiles, destructibles/barrels, LOS-gated blasts, muzzle-origin clamping. test_s1.py.
- S2 navigation: DONE (ENTRY 35). NavGrid 20 px, clearance S/L, flow fields (staggered 0.25 s),
  A* queue, spatial-hash separation, attack tokens, nav-validated spawn gates, stuck rescue.
  Fixed raycast AABB inflation bug + Dijkstra corner-check sign. test_s2.py.
- S3 enemy state machine + roster: DONE (ENTRY 36). Shared EST_* states with detection/memory/
  reaction, per-kind BEHAVIOURS table, STALKER/BRUTE/RANGER/MARKSMAN/PHANTOM upgrades, new
  RAVAGER, wave 7/13 mini-boss brute with breakable armor plate. test_s3.py.
- S4 arena redesign: DONE (ENTRY 37). Four readable battlefield layouts (lane structure,
  flanks, chokepoints, cover, destructible clusters incl. explosive barrels, hazard zones),
  keepout-aware and flood-fill-verified connected at both nav clearances; industrial cached
  floor decals, back-wall machinery, capped steam vents. Root fixes: A* diagonal corner
  indices + node cap 400->900, flow_dir nearest-walkable fallback, destructibles wiped on
  new_run (crates/barrels indestructible after retry). test_s4.py; all 8 suites pass.
- S5 Architect boss rebuild: DONE (ENTRY 38). Data-driven BOSS_ATTACKS table (6 attacks,
  telegraph/windup/active/recovery/cd/min_phase/weight), full BSM state machine, phases at
  66%/33%, P2 defensive segment (shield + 2 destructible conduits, 10 s -> stagger x2 dmg or
  enrage 6 s), P3 shorter telegraphs (0.45 s floor) + combos, charge stagger on wall/border,
  2.5 s letterbox intro with frozen enemies and boss HP bar with phase ticks, 3 s defeat
  sequence (slow-mo, white flash, coin/heart/power rewards + 1500xmult bonus), dynamic
  denial-hazard zones in hazard_at. test_s5.py; all 9 suites pass. Snapshot main_stage_M_S5.py.
- S6 wave schedule + feedback: DONE (ENTRY 39). Documented wave 1-12 schedule, softer
  early budget (6+wave*4), telegraph/boss_death/barrel cues, LOS throttle root fix
  (per-enemy est_t instead of frozen global game.t).
- S7 performance/tests/docs: DONE (ENTRY 40). test_s7.py (wave-20 thresholds, defeat ->
  shop progression, nav rebuild <2 ms, melee token cap); pygbag 0.9.3 --build packs a
  clean main.py-only folder (server never started); perf re-measured; ROADMAP.md +
  HANDOFF.md refreshed. All 10 suites pass headless with real pygame-ce 2.5.8.
- R1/R2 constants + art (ENTRY 41): central resolution block LOGICAL_W/H=1280x720
  (S=W/960, SY=H/640, sx()/sy()); arena + sector layouts derived/re-mapped by proportion;
  SPRITE_*/SHOULDER_DY/GUN_LEN scale from BASE_*; HUD/shop/title/pause/dead/settings/
  crosshair/vignette/floor caches/glow/pool/shadow/fonts all scale with S. Root fix: boss
  CHARGE border trigger now trapezoid-aware (clamp_arena displacement) instead of AX0+r.
- R3 window + web (ENTRY 42): desktop opens 1920x1080 clamped to desktop, letterboxed;
  pygbag canvas CSS 3:2 -> 16:9; viewport_for/logical_point_for are module-level and tested.
- R4 tests/perf (ENTRY 43): new test_r.py (11 checks: both resolutions, mouse round trip,
  anchors, connectivity, native run, UI text bounds). Native 1920x1080 profile 11.07/12.48 ms
  vs 7.65/8.87 at 1280x720 -> default stays 1280x720. pygbag --build clean pack OK. All 11
  suites pass headless. Owner hand-checks: window size/fullscreen, text size, aim accuracy,
  arena looks, browser canvas fit.
- Environment note: real pygame-ce 2.5.8 headless (SDL dummy) in this sandbox. Visible-window
  runs, browser/pygbag runtime checks and the owner's C:\Dev paths are NOT RUN / not reachable
  here; the owner must copy main.py to C:\Dev\last_echo\ and C:\Dev\web\last_echo\ manually.

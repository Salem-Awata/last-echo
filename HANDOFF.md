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

There are now 20 test suites. The full run list and the per-file coverage table
live in CONTRIBUTING.md; the fast smoke set is:

- `python test_release.py` — AST contract checks (async tail, no numpy/threading/input).
- `python test_b.py` — broad regression, waves through 14+.
- `python test_input.py` — polled input, aim invariant, F3/F9/F10.
- `python test_auto_s1.py` — aim invariant + 10k-frame soak.

Balance/perf tools: `perf_profile.py` (40 enemies heavy FX), `perf_s8.py`
(10/30/60 enemies, bosses), `bot_s8.py` (TTK probe).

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

## Overhaul: audit, balance and visual rework (Steps 1-6, ENTRY 44-47, 2026-12-16)

- Step 1 bugs/collision/controls: DONE (commit 0e2f0b3-era, test_step1.py 5 checks:
  dash-barrage in-bounds at dt cap, 40-enemy crowd bounds, bullet tunnelling sweep,
  Q cycles owned weapons, remapped dash). No open bugs found.
- Step 2 AI: DONE (ENTRY 44). F3 AI overlay (grid dots, flow arrows, A* paths, state
  labels, green/red sight lines); F9 debug-jump to wave-10 Architect; Ravager shared
  flank claims (190-250 px ~90 deg, released on approach/stun); perf 10/30/60 enemies
  4.21/5.17/6.88 ms mean.
- Step 3 UI/UX: DONE (ENTRY 45). ui_button hover/pressed/selected states wired into
  title + pause; HUD per spec (HP top-left, wave cluster beside it, coins top-right,
  weapon tiles bottom-right). Screenshots audit/15..16 committed.
- Step 4 map: DONE (ENTRY 46). Fifth red boss arena "THE FOUNDRY - ARCHITECT" on waves
  10/20: open center, symmetric diagonal cover, twin pillars, destructible clusters,
  no static hazards. Flood fill connected at both clearance classes. audit/17 screenshot.
- Step 5 balance: DONE (ENTRY 47). Percent-of-player table (see BAL_* block in main.py);
  wave budgets 6/8/12/15/12/20/24/28/20, boss on 10, 11+ cycles +5; costs STALKER1
  RANGER2 RAVAGER2 BRUTE4 PHANTOM3; [LE-TUNE] stdout telemetry logs wave time, damage
  taken and death cause; clamp_arena top margin radius-aware.
- Step 6 verification: all 13 suites pass headless (real pygame-ce 2.5.8, SDL dummy);
  40-enemy heavy-FX profile 7.45 ms mean / 8.65 ms p95 at 1280x720; pygbag --build packs
  a clean main.py-only folder (no server started). Browser runtime, visible desktop
  window and the owner's C:\Dev sync remain NOT RUN here.
- Known balance risk (log honestly): with the percent table, trash HP rose ~7x
  (crawler 14 -> 100) while weapon damage is unchanged, so TTK is much longer; tune
  weapon damage after a playtest using the [LE-TUNE] wave times.

## Gameplay recovery (2026-12-16, branch vibe/gameplay-recovery-73bcff)

- Root cause of "tests pass, play is broken": the Step-5 percent table raised
  trash HP ~7x with unchanged weapon damage; measured pistol-vs-Stalker TTK
  3.9 s isolated, 7-13 s in waves; wave 1 killed a best-play bot in 17 s.
  No hit-registration bug was found (dmg/hit exactly 10.0, 62% hit rate).
- Ordinary enemy HP restored to the main-branch baseline; Step-5 speeds,
  damages, costs, budgets and telegraphs retained; bosses unchanged.
- test_input.py added: polled keyboard/mouse through the real loop, no
  auto-kill, no healing; wave 1 must be clearable by a best-play bot.
- Boss balance (separate, needs human playtest): echo 420 HP / architect 620 HP
  are unchanged from main; a no-dodge bot cleared waves 1-4 (12-26 s each,
  12-60 dmg taken on 3-4) and died to the wave-5 Echo.

## Step 1 follow-up: aim, speed cap, wheel (2026-12-16, vibe/aim-speed-wheel-73bcff)

- Aim: projectiles now spawn at the visible muzzle and travel to the cursor
  (1 px convergence at 300 px; previously ~120 px low). Close-than-muzzle
  cursor falls back to shoulder->cursor; wall-hug still blocks.
- Speed: ordinary pursuit capped at 75% of player speed after the wave
  multiplier (cause: speed_mult up to x1.9 on 0.85-1.05x bases). Charges,
  Ravager bursts and the fast elite may exceed the cap by design.
- Wheel: up=previous / down=next owned weapon, wraps, one notch per step.
- Boss balance unchanged (echo 420 / architect 620); a no-dodge bot cleared
  waves 1-4 in 21/24/31/29 s and died to the wave-5 Echo.

## Part A playtest fixes (2026-12-16, vibe/aim-speed-wheel-73bcff)

- Laser sight: rebuilt on Game.aim_ray(); drawn from the visible muzzle,
  ends exactly at the crosshair (or the first wall, with an impact glow).
  Bullets consume the same ray, so line and bullets share origin+direction.
  Pixel-diff verified in 5 aim directions (77-93 px on-line, 0 px beyond).
- Pause menu was never drawn (draw_pause existed but was not called from
  Game.draw) and only showed 3 of 5 labels; both fixed and pixel-verified.
  Settings and shop verified visible.
- F10 debug monster viewer: panel with all 11 kinds (HP/SPD/DMG),
  UP/DOWN or W/S to select, ENTER/SPACE to spawn (safe offset, caps
  respected), F10/ESC to close; player invulnerable while open.
- Screenshots in audit/ (18-24). Rendered-frame checks were pixel-metric
  only; this session cannot display images.
- All 14 suites pass (test_input.py now 21 checks). 40-enemy profile:
  7.25 ms mean / 8.92 p95. pygbag --build packs clean. Visible window,
  fullscreen and browser NOT RUN in this environment.

## Part B Stage 1: HUD rebuild (2026-12-17, vibe/aim-speed-wheel-73bcff)

- HUD implemented to mockups/A1_hud.png: integrity panel top-left, wave +
  live ENEMIES count + labeled tick progress top-center, score/streak/coins
  grouped top-right, weapon card bottom-right (name+MK, ammo, cooldown ring,
  numbered slots), dash (with bound key) and rail (hold LMB) bottom-left,
  pulsing cyan ground ring under the Warden.
- Aim fix: the laser/bullet ray now starts at the DRAWN gun tip (shoulder
  frame) instead of the ground muzzle, so steep-down aims no longer start at
  the feet; wall reach is probed along the visual path and capped at the
  crosshair, so the line stops exactly at the cursor or the first wall.
- HUD ENEMIES = alive + pending (old "LEFT x" label removed).
- Separation: hard solve at 0.95x radii + soft repel to 1.45x so packs spread.
- All 14 suites pass (test_input.py 25 checks). Profile 7.88 ms mean /
  8.57 p95. pygbag --build packs clean. Visible window / browser NOT RUN.
- Screenshots: audit/25_hud_wave1.png, audit/26_hud_boss.png.

## AUTONOMOUS SESSION ADDENDUM (2026-12-17, branch auto/s1-stabilize)

- AI HANDOFF LOG entries 51-58 cover the S0-S9 stages (see PROGRESS.md for the
  stage/commit table and honest verification labels).
- New since the Stage M notes above: Echo ghost player ability (E), Ricochet
  weapon, stacking passives, Mine Layer + Mine entity, directional damage
  indicator, session UI palette, bot and multi-scenario profilers
  (`bot_s8.py`, `perf_s8.py`).
- Release flags: `MONSTER_VIEWER_ENABLED = False`, `self.debug = False` (F3
  toggles), debug text hidden by default. `test_input.py` re-enables the
  viewer flag locally to test the mechanism.
- Tests: 20 suites total, all green headless (pygame-ce 2.5.8). Frame time at
  40 enemies heavy FX: 7.85 ms mean / 8.82 ms p95 (headless; browser is
  ~3-8x slower). 10/30/60-enemy, boss and Echo numbers in docs/BALANCE.md.
- Build: pygbag --build from a clean main.py-only folder verified (server not
  started). Vercel preview steps in PROGRESS.md (no CLI login in sandbox).
- Still owner-side (NOT RUN in sandbox): visible-window play, browser/itch,
  Neon online leaderboard live check.

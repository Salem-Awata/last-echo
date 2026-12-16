# LAST ECHO — ROADMAP

## Current state

Stage M gameplay-core rebuild (S1-S7) COMPLETE as of ENTRY 40: collision/LOS core
(S1), navigation (S2), enemy state machines + roster (S3), arena redesign (S4),
THE ARCHITECT boss rebuild (S5), wave schedule + combat feedback (S6), performance/
tests/docs (S7). Snapshots per stage: `main_backup_M.py`, `main_stage_M_S1.py` ...
`main_stage_M_S6.py`. All ten test suites pass headless with real pygame-ce 2.5.8;
pygbag 0.9.3 --build packs a clean main.py-only folder (server never started).
Visible-window and browser checks remain owner-side (NOT RUN in this sandbox).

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
- `main_backup_M.py` — pre-rebuild backup; `main_stage_M_S1..S6.py` stage snapshots.
- `le_harness.py` — shared headless loader (real pygame-ce, SDL dummy).
- `test_b.py`, `test_release.py`, `test_stage_a.py`, `test_stage_bc.py`,
  `test_s1.py` ... `test_s5.py`, `test_s7.py`, `perf_profile.py` — checks.
- `HANDOFF.md` — collaboration rules and run instructions.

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

# Contributing to LAST ECHO

## The one rule that governs everything

All game code lives in **`main.py`** (single file, ~6900 lines). It is organized
into marked sections (CONFIG, HELPERS, DATA, AUDIO, ENTITIES, WORLD, LEVEL,
UI, GAME, MAIN) — search by section, do not reorganize.

### Hard rules for `main.py`

1. Never remove a working feature; extend instead of rewriting.
2. The async contract is mandatory: `await asyncio.sleep(0)` in the frame loop
   and `asyncio.run(main())` as the **last line** (pygbag requires both).
3. No numpy, no threads, no `input()`, no image/audio files — everything is
   generated in code.
4. Keep the `MAX_*` caps (enemies, particles, bullets, pickups, texts, mines)
   — the browser build depends on them.
5. Do not touch `NetLeaderboard` or any leaderboard/networking/storage code.
6. Every change appends an entry to the AI HANDOFF LOG at the top of `main.py`
   (append only — never edit old entries).

## Workflow

1. Branch from the current default branch; keep changes focused.
2. Run the test suite headless before and after:
   ```bat
   set SDL_VIDEODRIVER=dummy && set SDL_AUDIODRIVER=dummy
   python test_release.py && python test_b.py && python test_input.py
   python test_auto_s1.py && python test_auto_s2.py && python test_auto_s3.py
   python test_auto_s4.py && python test_auto_s5.py && python test_auto_s6.py
   python test_stage_a.py && python test_stage_bc.py && python test_r.py
   python test_s1.py && python test_s2.py && python test_s3.py
   python test_s4.py && python test_s5.py && python test_s7.py
   python test_step1.py && python test_step2.py
   ```
3. Never weaken, skip or delete a test to make it pass. When behavior changes
   legitimately, update the test deliberately and say so.
4. `python -m py_compile main.py` after every edit.
5. Performance check: `python perf_profile.py` (40 enemies, heavy effects) —
   keep mean under ~12 ms headless; `python perf_s8.py` for 10/30/60 enemies,
   boss and Echo scenarios.
6. Verify the pygbag build from a clean folder containing only `main.py`:
   `python -m pygbag --build` (never start the server in CI).

## Test files

| File | Covers |
|---|---|
| `test_release.py` | AST contract: async tail, no numpy/threading/input |
| `test_b.py` | broad regression, waves to 14+, weapons, shop, audio |
| `test_input.py` | polled keyboard/mouse input, aim invariant, F3/F9/F10 |
| `test_auto_s1.py` | aim invariant (16 angles x 3 ranges) + 10k-frame soak |
| `test_auto_s2.py` | UI design system, shop/pause/title rects |
| `test_auto_s3.py` | directional damage indicator, telegraph floors |
| `test_auto_s4.py` | Echo ghost ability (FPS parity, walls, cooldown) |
| `test_auto_s5.py` | Ricochet weapon (bounce, caps, HUD slots) |
| `test_auto_s6.py` | passives + Mine Layer |
| `test_r.py` | 16:9 resolution/scaling/mouse mapping |
| `test_stage_a/bc.py`, `test_s1..s5, s7` | Stage M collision/nav/roster/arena/boss |
| `test_step1/2.py` | input-driven regression from the recovery phase |
| `le_harness.py` | loads `main.py` under a namespace for tests |
| `perf_profile.py`, `perf_s8.py`, `bot_s8.py` | performance + balance bot |

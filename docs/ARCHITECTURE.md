# ARCHITECTURE

One file, `main.py`, section-marked. Everything below describes what exists in
the code today.

## Frame loop

- `main()` is an async coroutine: one `await asyncio.sleep(0)` per frame,
  `asyncio.run(main())` as the last line (pygbag compatibility).
- Per frame: `poll()` (keys/mouse/down) → state machine (`title/play/pause/
  shop/dead`) → `update(dt)` → `draw()`. All timers are delta-time based; dt is
  clamped (0.05) and hit-stop/slow-motion scale it.

## Resolution

- `LOGICAL_W, LOGICAL_H = 1280, 720`; `S = W/960` (and `SY = H/640`) scale
  layout, fonts, sprites and caches; the window letterboxes to any size,
  fullscreen F11. Gameplay distances stay in world units.

## Collision

- Ground-plane convention: entities live on (x, y); z is visual (BULLET_Z,
  SPRITE_FOOT). All collision uses ground footprints.
- Obstacle kinds: SOLID (`wall`/`barrier`/`pillar`), `cover`, `destructible`
  (crates, explosive barrels), decorative (no collision), hazards (floor zones).
- `raycast(x0, y0, x1, y1, radius, mask)` returns the earliest hit with point
  and normal; masks: `move`, `shot` (all blockers), `los` (solids + destructibles).
- Projectiles sub-step so no step exceeds PROJ_SUBSTEP; swept segment tests
  prevent tunnelling at dash/knockback speeds. Movement is swept with slide;
  `recover_player`/`nearest_free` are safety nets.
- Explosions (`blast`) are LOS-gated from the blast center.
- Ricochet bullets reflect off SOLID obstacles about the hit normal (2 bounces).

## Navigation and enemy AI

- NavGrid: 20 px cells, clearance classes SMALL(14)/LARGE(30), dirty-flag
  rebuild. Dijkstra flow fields to the player per class (recompute ≤ 0.25 s,
  staggered); A* queue (≤ 2 requests/frame, 400-node cap) for targeted goals;
  64 px spatial-hash separation; whisker wall avoidance; stuck rescue.
- Shared enemy state layer: EST_IDLE/DETECT/PURSUE/ATTACK/REPOS/STUN/DEAD with
  detection, 2 s memory, reaction delay, over a per-kind `BEHAVIOURS` table
  (`_bh_<kind>` methods): stalker intercept/flank, brute charge, ravager
  serpentine + combo, ranger ring + LOS spots, phantom blink, marksman lanes,
  shielder facing, minelayer mine deployment.
- Enemy speed caps: ordinary ≤ 75% of player speed, fast elites < 90%
  (after wave multipliers); telegraphed charges may exceed.
- Spawn: nav-validated gates, ≥ 260 px from the player, telegraphed.

## Waves and bosses

- Threat-budget Director composes waves from per-kind costs/weights with a
  documented wave 1–12 schedule; wave 5/9 breathers; wave 10 boss.
- THE ECHO (waves 5/15) replays capped player history. THE ARCHITECT
  (waves 10/20): data-driven attack table (telegraph/windup/active/recovery),
  phases at 66%/33%, P2 defensive conduits, defeat sequence with rewards.

## Entities

- `Bullet` (sub-stepped, pierce, optional bounces), `EnemyShot`, `Mine`
  (arm/fuse, LOS-gated `blast`), pickups, particles, floating texts — all
  capped by `MAX_*` constants.
- Player: dash (charges/blast/phase-damage), Echo ghost replay (time-based
  `Playback`, 50% damage + Resonance), weapon MK levels, passives with
  `PASSIVE_MAX` stack caps.

## Audio and FX

- `SoundBank` generates all SFX (16-bit PCM) and three music loops at startup;
  no audio files. Mute (M), volume (+/-), unlock on first input.
- Cached surfaces: floors per theme, extruded obstacle blocks, actor sprites
  (upright, 2 facings x 3 frames, scaled once), glow/pool/shadow caches.
- Depth: painter's algorithm with y-sort buckets; hitscan beams, telegraphs,
  mine blink and elite auras stay readable; reduce-flash and colorblind
  settings respected.

## Persistence and networking

- Settings: desktop JSON (`last_echo_settings.json`) or browser localStorage.
- Leaderboard: `NetLeaderboard` bridges browser fetch promises through
  `window.eval`; Python polls a JSON result each frame; anonymous Neon token
  auth; local-score fallback on any failure. Do not modify without care.

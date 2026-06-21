# Saucer Patrol - Agent Context

## Project
Single-file 3D game (`index.html`, ~6.5k lines) — UFO saucer abduction + FBI humvee defense mode. WebGL/Three.js, procedural audio, no external assets.
> Line numbers in this doc are **approximate and drift** — grep by function/identifier name, not by line.

## Dev workflow / verifying changes
- **No `package.json`, no build step, no test framework, no headless browser here.** One HTML file loaded directly; Three.js + addons via the unpkg importmap (`three@0.161.0`, `mergeGeometries`, `FullScreenQuad`).
- **Syntax-check after every edit** (fast, catches most breakage — you can't run the game here): extract the module script and `node --check`:
  ```
  awk '/<script type="module">/{f=1;next} /<\/script>/{if(f){f=0}} f' index.html > /tmp/sp.mjs && node --check /tmp/sp.mjs
  ```
  `node --check` validates ESM **syntax** even though the bare `three` import won't resolve — it does NOT catch runtime/TDZ errors (a real TDZ bug shipped this way once: assigning a `let` before its declaration).
- **Deploy**: commit to `master` → Cloudflare Pages auto-deploys. Single-developer working tree on `master`; commit directly (no PR flow) when asked.

## Core helpers & gotchas
- `heightAt(x,z)` — THE terrain height fn. **It already returns the graded road-deck height when on/near a road** (`onRoadDeck`→`roadDeckY`), not raw terrain. `onLand(x,z)` = above water; `onRoadDeck(x,z)` = `nearRoad(x,z,6)`.
- Materials: `mat(color,opts)`→`MeshStandardMaterial` (`opts {r,m,e,ei,flat,...}` = roughness/metalness/emissive/emissiveIntensity/flatShading); `std(...)` for the saucer. `shade(hex,amt)` lightens/darkens via HSL.
- `Particles.burst(p, color, n=18, spread=6, up=3, lifeMin=0.5, lifeMax=1.1, gravityScale=1)` — one pooled additive-points system (MAX 600). `Audio.tone(freq, dur, type='sine', vol=0.3, glideTo=null, delay=0)`. `fade(opacity, ms)` = `#fade` black overlay; `toast(text, color)`.
- **`disposeObj(o)` frees geometry + material but NOT textures** (shared/cached). So cache procedural TEXTURES at module scope (`asphaltTex`, pre-built `FaceTex`, `_cornSoilTex`), but build per-instance GEOMETRY **fresh each biome** — a cached geometry handed to a decor mesh gets disposed on the next `genBiome` and dangles (this bit the corn-tuft cache).

## Object lifecycle & userData flags
- `genBiome(idx)` builds the world (terrain mesh → water → `buildRoadsAndPower` → structures → foliage → targets/people → traffic → fish → FARMLANDS corn+crows → `renderer.compile`); it first disposes+clears `targets`, `decor`, `_fishes`, ground/water and resets `mtPeaks/lakes/_roadPts/_roadPaths/_intersections/_buildingFootprints/_ringBlockers/_lampHalos`. **Push per-biome scenery to `decor[]`** for auto-disposal.
- Per-frame dispatch in `frame()`: `updatePlay` (PLAY+TRANSITION), `updateMenu`, `updateClear`, `updateDefense`, `updateFade`, plus `updateFish/updateBirds/updateTraffic/updateReturning`. **Wrap new per-frame fns in `DBG.guard`** (list near the bottom) so a throw is caught and the RAF loop survives.
- Target `userData`: `kind,size,points,face,beamed,absorb,alive,groundY,wobble` + behaviour flags `walker/fleeing/tremble/wander/watching/traffic/chaser/staticPose/fallen`.
- Footprint/decor flags: `struct`+`structKind`, `folKind`+`collR`, `noBlock` (excluded from ring-blockers), `isBox/w/d/rotY`, `isBldg/isDecor/isRail`.

## Constants / world
- `BASE_WORLD=220`, `WORLD` (per-biome, grows with tier up to 2×), `WATER_LEVEL=0`, `ROAD_HALF=5.6`.
- Beam: `LOCK_R=13` (abduct radius), `BEAM_MAX=23` (max alt to reach ground). Crow/townsfolk scare radii `CROW_R={APPROACH:26,BEAM:46,DRIVE:22,EXPL:30}`.
- Humvee: `HUMVEE_R=2.4`, `HUMVEE_WHEEL_R=0.55`, `RAM_MIN=20`, `HUMVEE_ZOOM=[12,16,20]`.
- `BIOMES[]` entry: `{key, ground, accent, sky, day, structures[], vehicle, animals[], people, houseSmall, waterbed, waterColor, waterOpacity, water?}`. Progression state: `curBiomeIdx, level, quota, abducted, enabledModes{saucer,fbi}, enabledBiomes[], enabledTimes`.

## Debug / QA
- `DBG.log/warn/err` → console (`[DBG]`) + on-screen `#dbgPanel` (toggle **Tab** in-game). `?dbg=1` URL exposes `window.__dbg` (`ST, startGame, startDefense, genBiome, state/level setters, scene, camera, renderer`) to jump to a biome/mode.
- Grep these log tags when debugging: `HUMSIT` (suspension `wheelErr≈0`), `HUMRAM`, `HUMZOOM`, `BEAMFX`, `CORN`, `TOWNSHIP wanderers`, `PRELOAD`, `FISH`, `SPAWN`/`SCATTER`.

## Key Architecture
- Everything in `index.html` — HTML/CSS/JS in one file
- Three.js 0.161 from CDN (unpkg)
- Web Audio API for all sound (no audio files)
- `Audio` module at line ~419, `Saucer` at ~849, `Humvee` at ~2367
- State machine: `ST.MENU, ST.PLAY, ST.TRANSITION, ST.FADE, ST.PAUSE, ST.DEFENSE, ST.CLEAR`
- World gen: terrain, roads, structures, foliage, water bodies per biome
- 6 biomes: FARMLANDS, TOWNSHIP, VILLAGE, ISLES, METROPOLIS, PYRAMIDS
- Day cycle: `curWeather` = 'day', 'sunset', 'night'
- **GitHub**: `akilluminati47/saucer-patrol` (private) — Cloudflare Pages auto-deploys from `master`

## Audio System (lines ~419-620)
- Saucer engine: `engineOsc` (sawtooth, 55Hz), `engineGain` → `musicGain`
- Diesel engine: `dieselOsc`, `dieselSub`, `dieselFilter`, `dieselGain` — 4-gear churn, blocks saucer to 0 during defense
- Ambient pad: 3 sines (220/277/329Hz) via `ambientGain` — muted during FBI defense
- `setHumveeEngine(speed)` — diesel with rumbly idle, saucer blocked
- `restoreSaucerEngine()` — fades diesel out, saucer back to idle 0.04
- `setAmbientActive(on)` — mutes/restores hologram pad
- `Audio.resume()` — called every frame in `frame()`, `updatePlay()`, `updateDefense()` for mobile audio context persistence; restarts oscillators after resume
- Slider SFX: low sawtooth `tone(80+val*60, 0.1, 'sawtooth', 0.06, 100+val*40)` on every `oninput`
- Checkbox SFX: `Audio.sfx.ui()` on invert toggle
- Car alarm volume: 0.017 (66% reduced)

## Touch Controls (~5600-5860)
- **Detection**: `ontouchstart`, `maxTouchPoints>0`, `matchMedia('(pointer:coarse)')` → `_isTouchDevice=true` + `body.touch` class
- **Overlay**: `#touchOverlay` at `z-index:200`, `pointer-events:none`, shown during `ST.PLAY|ST.TRANSITION|ST.DEFENSE`
- **Left joystick** (`#tMove`): 180px circle, 72px nub, radius 90px. Floating — anchors under thumb on touch, returns to `left:65px;bottom:65px` (default) or `left:10px;bottom:10px` (touch portrait/landscape)
  - Active zone: left 40% + bottom 50% of screen on portrait; left 40% full height on landscape
- **Right side**: swipe-aim zone (60% of screen). `_touchAimDx/_touchAimDy` feed `camYaw/camPitch` in frame loop
- **Four button grid** (bottom-right): 2×2 layout at `right:105/25, bottom:105/25`. Saucer: ▲▼ BEAM BOOST. FBI: ◀▶ BRAKE RELOAD. ROCKET on 3rd row above right column (`bottom:185px`)
- **Multi-touch boost**: both strafe buttons held + forward on joystick → `_boostCharge` ramps. The dual-strafe boost condition (`bothStrafe`) folds in `_isTouchDevice&&_touchStrafeLHeld&&_touchStrafeRHeld` (don't assign `boosting` before its `let` — that was a TDZ bug)
- **3rd L-thumb zone (saucer)**: a 2nd finger in the left zone while the joystick is held = a hard left/right strafe (`_tStrafeId`/`_touchSideStrafe`, dir = finger vs `_tMoveCX`); added to `inp.mx`. Saucer-mode-gated, isolated from the FBI strafe buttons
- **Pinch-to-zoom**: two-finger pinch adjusts `camDistTarget` (saucer) / `_humveeCamDist` (defense), cancels single-finger tracking AND snaps the joystick home (`_setNub(0,0)` + CSS reset) so it can't drag
- **Tap-to-pause**: `pointerdown` on `#questBox` (saucer) and `#fbiCenter` (FBI)
- **Settings sliders**: `stopPropagation()` on touch, `user-select:auto` override, `touch-action:pan-x`, `pointer-events:auto`
- **Chips/dynamic buttons**: event delegation on `document` for `pointerdown/pointerup` on `.btn, .chip`
- **`_showTouchMode(mode)`**: toggles saucer vs FBI button visibility
- **Portrait touch**: buttons at `right:105/25, bottom:105/25`, joystick at `left:10px;bottom:10px`
- **Landscape touch**: buttons same positions, joystick at `left:10px;bottom:10px`

## Mobile UI Scaling
- **`applyViewport()`**: locks horizontal FOV on narrow screens (portrait), caps at 102°. `--uiScale` CSS variable = `max(0.38, min(1, min(w/600, h/960)))`
- **`body.touch` CSS**: direct sizing (not transform — preserves hit detection). Cards `max-width:96vw`, smaller fonts, tighter padding
- **Portrait `@media`**: stat badges 9px/18px/8px, questBox `min-width:auto`, FBI center 18px big/8px sub
- **Landscape `@media`**: stat badges 12px/26px/10px, cards `padding:6px 14px`, overlays `gap:2px`, `safe-area-inset-bottom`
- **Topbar scaling**: `transform:scale(1)` on touch (overrides `--uiScale` for readability)
- **Beam hint**: portrait `top:130px`, landscape `bottom:14px`
- **Toasts**: portrait `bottom:185px` (ROCKET level), landscape `bottom:14px` (ammo-badge-equivalent)
- **Clear screen landscape**: `padding-top:6vh`, hides topbar badges dynamically via `updateClear()` orientation check
- **QuestBox landscape**: quota text hidden, 4px padding, tapPause shown at 7px, quota bar 6px height
- **`#levels` screen**: `min-width:auto`, chips `gap:3px`, levelSel 22px num
- **Start screen hint**: `#gateHint` 9px on portrait touch
- **Toggle Fullscreen checkbox**: in settings, syncs via `fullscreenchange` event

## Favicons (root, `?v=16`)
- `favicon.ico` — multi-res ICO: 16, 32, 64, 128, 256 (PNG-packed), 5 images
- `favicon-16.png` through `favicon-512.png` — all sizes, centered drop shadow, `padding:blur*3` for full Gaussian fade
- `favicon-512.ico` — single-entry 512px ICO for desktop shortcut
- Generated from `favicon-180x180.png` via Python/Pillow

## OG / Social Embeds (`<head>`)
- `fb:app_id = 1641487750269303` (Saucer Patrol Facebook App)
- `og:image` / `twitter:image` → `embed-banner.png?v=16` (1200×630, two alien heads tilted inward)
- `og:title` = `SAUCER ABDUCTION PATROL!`, `og:description` = `🛸`
- Generated via `banner.html` → auto-downloads `embed-banner.png`

## Fishing System (lines ~1594-1674 building, ~3100-3250 update)
- Fishermen on bridge decks with rod, bobber, cooler, line mesh
- Fish: wander then approach→staredown→dash→hooked via bobber targeting
- `_totalFishCaught` biome-wide counter, triggers `_fishermenLeaving` at ≥12
- On catch: 2 new fish spawn at random lake edges (85% radius), not bobber position
- New fish: `edgeIn` phase (swim to center) → `diveToFisher` → clear `_spawnPhase`, `catchMeT` 5-15s
- Fishermen pack up: shrink rod/cooler/bob to 0 over 1.2s, walk to nearest road toward edge
- Fish edge avoidance: rise to near-surface + U-turn when stepping onto land
- Abduction detaches gear (cooler/rod/bobber) to scene with `startPos`, cleaned up on release

## Collision System
- `footprintDist(px, pz, f)` — unified distance for circle/box/diamond footprints (box returns dist from the WALL, 0 inside; do NOT add `f.r` for box collision)
- `structDims(kind)` matches the built BODY (not roof/canopy): barn 6×8, house 5×5, shop 5.5×5, palmhut 3.5×3.5, tower 7×7, tower2 6×6, dock 3×7 (boxes); silo/hut/well/obelisk are round (circle `r`); pyramid is a diamond
- `collideBuildings` resolves boxes as a true rotated AABB-vs-circle (axis of least penetration, no fling); circles/pyramids push radially with taper
- Steering (chaser/humvee AI) + rockets + pedestrians use `effR = isBox?0:f.r*taper` (box dist is already from the wall). Rockets hit boxes at `reach 0.4`
- `_ringBlockers`: buildings flagged `isBldg` (box-tested elsewhere → skipped by `humveeSolidPush`/ram/rocket, kept only for the beam-ring climb). Foliage carries `userData.collR` (tight trunk/base radius × instance scale, not the canopy bbox). `userData.noBlock` (crows/corn) is excluded entirely

## Traffic
- `spawnTraffic()`: positions immediately on road, uses actual segment-summed `actLen`
- Speed: 18-26 units/sec, no grade modulation
- Stops when `chasersSpawned`

## FBI Defense
- Humvee drives on roads, AI paths toward saucer with building/LOS avoidance
- Dual-strafe boost: Q+E or LB+RB + forward → `_boostCharge` 0→1 over ~2s, 2x top speed, 4th diesel gear
- Brake (RMB/LT): skips ALL AI pathing, holds `_manualDriveT` at 2.0
- Touch auto-fire: hold ROCKET button, 0.35s cadence, auto-reload when empty, `_touchAutoFireT` waits full reload time after trigger
- `_strafeInput` wired before assignment (touch strafe fix)
- Toasts: "MISSION START!" and "RELOAD COMPLETE!" (no emoji)
- `humveeSit(dt)` (runs after `humveeDrive`): per-wheel suspension — samples ground under all 4 wheels (`Humvee.wheels`), tilts the chassis to the contact plane, sits at mean ground (never below → no map clipping), drops each tyre onto its exact ground point. Skipped while `_tumble.active`. Logs `HUMSIT … wheelErr` (≈0 = touching)
- Ram tumble: `humveeRamCheck` (head-on solid at `_hspeed>RAM_MIN=20`) → `startHumveeTumble` kicks/spins the rig (scaled by impact) with a front-end impact burst; `updateHumveeTumble` lands it and snaps upright fast so it can drive. Logs `HUMRAM`
- Tyre marks (in `humveeSit`): off-road, all 4 wheels drop fading `TireStreaks` quads (pool of 180, ~2.5s fade, `.update` each defense frame, `.clear()` per biome). Dust PUFFS off the rear tyres only when `boosting||strafing` (biome-shaded via `shade(hex,amt)`, seabeds throw `B.waterbed`, turbo erupts a rooster-tail)
- Chase-cam distance: `HUMVEE_ZOOM=[12,16,20]` (12 closest, small range) via scroll/pinch/Select; `_humveeCamDist` feeds `_brakeZoom`. Logs `HUMZOOM`
- Beam FX: `beamFx(dt,on,charge,alt)` expands/intensifies/precesses with the throttle (`_beamThrottle`). The player beam fires over EMPTY space too: `on = beaming||pressed`; throttle is `-0.45` weak(empty) · `0` auto/stable · `+1` turbo. `Audio.beamCharge` spans `[-0.5,1]`

## Rendering / Performance
- **Draw distance**: `settings.drawDist` (slider `#drawDist`, default 1) → `applyDrawDist()` clamps `camera.far` (2200→440), thickens `scene.fog.density` (base captured as `_baseFogDen` in `setTimeOfDay`), and scales `skyDome` to fit. Sun/moon discs are pulled inside the far plane only when `camera.far<560` (`d.userData.skyDir`) so they don't clip. `setTimeOfDay` calls `applyDrawDist` each weather; persisted in settings
- **Biome-change loading / no-stutter resume**: `genBiome` runs only once the screen is fully black; then `warmRender()` frames the WHOLE map from overhead with a temporarily UN-clamped far plane and double-renders, so every shader links + every texture uploads under the black. Fade-in is deferred 2 `rAF` (≈1 swap) so the warmed frame presents first → ~0% asset stutter. (Minimum hold = 1 frame, NOT 1s — warmRender is synchronous. For a fixed beat, swap the rAF chain for `setTimeout(...,250|1000)`.) `genBiome` disposes all prior decor/targets/fishes/ground/water; lamp arrays cleared in `buildRoadsAndPower`; `TireStreaks.clear()`; warm-up cars disposed
- **Saucer→saucer cutscene**: `flyToNextBiome(escape=false)` (FBI disabled) plays a cockpit cruise (`updateFade` `_cruising` branch: nose-down warp dash, `shipLocal` cockpit cam, `CRUISE_MS=2200`) that keeps animating THROUGH the fade-to-black, loads at black, then resumes via `ST.TRANSITION`. `escape=true` = the humvee→next-biome departure cinematic. `ST.FLYNEXT`/`updateFlyNext` were dead and removed
- **Worn paths**: `buildWornPaths(routes)` — one instanced mesh of tan ground patches along NPC routes (TOWNSHIP wanderer routes + VILLAGE building→nearest-road). `userData.noBlock`, in `decor`
- **Corn soil**: `cornSoilTex()` squircle alpha uses exponent 14 (sharp/tight corners so the corn rows sit fully on the yellow)

## Focus / Pause
- `autoPauseOnFocusLoss()` on window `blur` + `visibilitychange` hidden → pauses from `ST.PLAY`/`ST.DEFENSE` (resume stays manual)

## Save System
- `markSaveDirty()` — replaces old `showProgressSaved()` text toasts
- Green dot (`.termhead .dot`) blinks orange 6x rapid via CSS `@keyframes dotDirty` when changes stack
- Auto-saves after 800ms idle via `setTimeout`
- `saveGame()` calls directly on level clear (immediate, no blink)
- Settings persistence: `saveGame` stores `settings:{volMaster,volMusic,shake,sway,mblur,drawDist,invertY}`; `loadGame` → `_savedSettings`; `centerSettings()` applies them (or midpoint defaults). Fullscreen is NEVER persisted → always boots windowed; volume re-applied in `enterFromGate`. (Biome-change loading detail is under Rendering / Performance.)

## Mode toggles / resume safety
- Mode chips (`buildModeChips`, in the `#levels` screen) won't disable the mode an in-progress game is in (`$('#resumeGameBtn')` shown or `state===ST.PAUSE` + `_wasDefense`) → toasts instead. This prevents the resume from desyncing into a disabled mode. `updatePlay` also force-hides the FBI badges (saucer states only) as a backstop

## Splash / Branding
- `© 2026 • AK & Co.` on `#audioGate`
- `NAV-CTRL v4.7` (easter egg for akilluminati47)
- Start hint: `click · press SPACE · ENTER · or any controller button`

## Key Global Variables
- `_hspeed` — humvee ground speed, `_humveeBrake` — brake state
- `_boostCharge` — dual-strafe boost accumulator (0→1)
- `_totalFishCaught`, `_fishermenLeaving` — fishing quota
- `_isTouchDevice` — touch detection flag
- `_touchMoveX/_touchMoveY` — joystick output (-1..1)
- `_touchAimDx/_touchAimDy` — camera look deltas
- `_touchBeam/_touchShoot/_touchRise/_touchDive` — saucer button states
- `_touchStrafe/_touchBrake/_touchFireR/_touchReload` — FBI button states
- `_touchAutoFireT` — auto-fire timer (0.35s cadence)
- `_tModeShown` — tracks saucer/fbi button set state
- `_saveDirty` / `_saveBlinkT` — deferred save with dot blink
- `_tPinchId1/_tPinchId2/_tPinchDist/_tPinchBase` — pinch-to-zoom tracking
- `focusIndex` — starts at -1 (no pre-highlight), keyboard/gamepad nav sets it

## Favicon Generation
- Python script at `_gen.py` (not committed): reads source PNG, generates all sizes with centered drop shadow, builds multi-res ICO. Delete after use.
- `banner.html` (not committed): generates `embed-banner.png` from `favicon-180x180.png`

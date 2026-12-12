# Current checkpoint — World visual detail pass

## Building sprites and compact town

Vila Coral now renders distinct illustrated facades for all eleven buildings and an illustrated Praça das Águas. A separate scenery atlas adds flowering trees, lamps, benches, planters, shop props and a small residential garden. The existing place names remain text labels in Phaser.

The frontend projects the original 1240×720 map to 1120×640, narrowing unused space between districts. Locations, agent positions and destinations use the same horizontal projection. The authoritative map, movement and persisted state retain their original coordinates. The art is loaded from local assets and the procedural scene remains available as an asset fallback.

## Animated resident sprites — 2026-11-22

Added `frontend/public/sprites/residents-v1.png`: ten fixed character identities, four front-facing walking frames each, generated offline. `residentSprites.ts` registers alpha-trimmed Phaser frames once per texture; `visuals.ts` selects the identity and walking frame. Characters stay 48 world pixels high and align by their feet. `AquariumScene` displays the new sprites and retains existing action motion plus eating/purchase props. The original procedural render is an asset-load fallback. No building transparency was restored. Simulation, decisions, Director, Capture and Short Factory remain unchanged.

Validation: 56 frontend tests, ESLint, TypeScript and Vite build passed. Real Chromium smoke test loaded one canvas with no page errors; overview and close-up screenshots were inspected. The existing Phaser bundle warning remains. Limitations: front-facing art only, action poses use the neutral frame with motion rather than dedicated action sheets; UI portraits remain palette-based. Generated asset specification lives beside the PNG. No commit created; prior README, portfolio assets and visual polish are preserved.

Date: 2026-09-15

User-requested visual polish, not a new simulation milestone. `AquariumScene.ts` adds static pavement, sidewalk joints, crossings, entrance steps, facade trim, glazing, integrated existing business-name signs, market produce, café terrace furniture, planters, street lamps, and park details. Character colors, hair, accessories, scale, action poses, and stable ID catalog remain intact; only small clothing/hand/shoe finishes were added.

All scenery is drawn once during scene creation. There are no new recurring timers, tweens, listeners, simulated entities, locations, events, collision rules, or random inputs. Backend state, world layout, Utility AI, Scorer, Director, visual communication policy, Capture and Short Factory are unchanged. The visual details are native Phaser objects and therefore appear naturally in future canvas captures; existing raws and Shorts are untouched.

Validation: all 55 frontend tests, ESLint, TypeScript strict, Vite build, and diff whitespace checks pass. Real browser review covers desktop overview/agent focus and a 390×844 mobile viewport, with no console errors or warnings. The existing Phaser bundle-size build warning remains. A seed-independence assertion protects the fixed character catalog. No long simulation/media rerun was needed because authoritative behavior and media policies are unchanged.

The pre-existing README and `docs/assets/` changes remain preserved and uncommitted. This visual pass has not been committed; previous milestone checkpoints follow unchanged.

---

# Checkpoint — Milestone 5C5 Temporal Framing Polish

Date: 2026-09-07

Implementation base: `d8f266c957c05676ed284ecad35dcf10e4f8dc83` (`feat: harden pilot operations`).

Scope status: Milestone 5C5 is complete as a deterministic offline framing refinement. Milestone 5D operations and every simulation, Utility AI, personality, social, mood, goal, economy, housing, romance, scoring, Story Thread, Director, gameplay-camera, capture-admission, HTTP/WebSocket world, and SQLite behavior remain unchanged.

## Temporal contract

- The existing bounded Phaser focus sampler now keeps both `first_sampled_at` and last `sampled_at`. Capture derives a complete temporal group containing absolute event/focus timestamps and raw-relative offsets from actual pre-roll. It does not change the Director window or MediaRecorder lifecycle.
- Capture schema 1.1 remains additive. The backend accepts unchanged schema 1.0 and older schema 1.1 sidecars, but when any temporal field is present it requires the whole group and cross-validates ordering, focus samples, event/pre-roll reconciliation, and raw-duration bounds.
- Short Factory/manifest 1.3 converts raw-relative evidence into trim-aware output offsets. Safe complete evidence selects `TEMPORAL_FOCUS`/`AUTHORITATIVE_WINDOW`; old 1.1 geometry without the group remains `FOCUS_CROP`/`LEGACY_STATIC`; schema 1.0 or unsafe, inconsistent, vertical, too-short, or out-of-trim evidence records an explained `FULL_SCENE`.
- FFmpeg creates the unchanged full-scene presentation and the unchanged 5C4 focal crop from one source, then blends complete frames with `A*(1-w)+B*w`. Symmetric entry/exit transitions are capped at 0.45 seconds and require at least 1.2 seconds of usable focus evidence. No tracking, inferred coordinates, gameplay-camera command, or simulation feedback exists.

## Real media validation

The three immutable 5C4 VP9 raws were reused; no capture or simulation was repeated. The corrected temporal outputs all probe as 1080×1920 H.264/yuv420p at 30 FPS, pass full FFmpeg decode, and were reproduced continuously to their natural end.

| Case | Raw duration/bytes | Short duration/bytes | Output focus window | Transition | Render time |
| --- | ---: | ---: | ---: | ---: | ---: |
| Social | 26.991 s / 3,049,755 | 26.533 s / 1,693,202 | 7.558–9.058 s | 0.45 s | 68.171 s |
| Romance | 26.556 s / 2,992,837 | 26.267 s / 1,740,416 | 7.127–8.627 s | 0.45 s | 68.520 s |
| Goal | 26.757 s / 2,666,037 | 25.900 s / 1,648,821 | 7.318–8.818 s | 0.45 s | 64.409 s |

Frame sheets and complete playback compared all three policies. `FULL_SCENE` retained spatial context but made the subjects small; static 5C4 `FOCUS_CROP` kept the event legible but cropped pre-roll and closing indiscriminately; 5C5 retained the broad beginning/end and moved close only through the authoritative event interval. Both people and social/romantic bubbles remained visible in pair cases; Ana and `Meta alcançada!` remained visible in the goal case. No head, primary participant, overlay, or safe area was cut.

One real defect was found and corrected: the initial FFmpeg blend expression used only the scalar weight as output pixels, causing dark/green frames. The graph now combines both complete inputs, the three outputs were rerendered and reinspected, and a regression test asserts the complete-frame expression.

## Validation and continuation

- Focused validation: 46 backend capture/factory tests and 55 frontend tests pass.
- Final validation: 248 backend tests and 55 frontend tests pass. Ruff, mypy strict over 30 backend source modules, ESLint, TypeScript strict, Vite production build, ffprobe, nine full decodes (`FULL_SCENE`, static focus, temporal focus across three cases), and complete playback of the three temporal MP4s pass.
- Inherited notices remain the Starlette/httpx deprecation and Vite's Phaser chunk-size warning. Temporal framing increases offline render cost because it maintains full and focused branches; jobs remain sequential, bounded, timeout-protected, retryable, and raw-preserving.
- The pre-existing README rewrite and `docs/assets/` portfolio image remain deliberately uncommitted and are excluded from the 5C5 commit.

Resume from the dedicated Milestone 5C5 commit recorded by `git log -1`. Do not begin subject tracking, capture redesign, audio/TTS, LLM, publication automation, platform APIs, gameplay-camera changes, or new simulation/content systems without explicit scope.

---

# Previous checkpoint — Milestone 5D Pilot Hardening

Date: 2026-09-06

Implementation base: `922fa6b9d0cdd9c1f46146c00d262e4f0deb266c` (`feat: add authoritative short framing`).

Scope status: Milestone 5D is complete as local operational hardening around the existing pipeline. No Utility AI, personality, mood, goal, economy, housing, social, romance, Event Scoring, Story Thread, Director, Visual Communication, capture admission/timing, or authoritative framing rule changed. Snapshot v0.10 and capture schemas 1.0/1.1 remain compatible.

## Health and readiness

- `operations.py` owns one process-local `SimulationMonitor`. It records a monotonic last-tick/last-save instant, UTC display timestamps, last save duration, and bounded latest exception/traceback plus persistence error. It is never persisted or used by the world.
- `OK` means runner alive, ticks inside the configured ten-second window, saves inside thirty seconds, and no recent/fatal operational error. `DEGRADED` identifies first-tick wait, stale tick/save, recent recovered error, or storage warning. `FAILED` identifies stopped/dead runner, fatal loop/persistence exception, or critical storage.
- `_run` catches and logs fatal exceptions, preserves evidence, and ends without silent restart. Shutdown deliberately skips a post-failure save because memory may have been partially mutated. A new process reloads the last durable SQLite state and begins with fresh health evidence.
- `_save` shields and drains its `to_thread` persistence task during cancellation, preventing repository close while SQLite work is still active. Last successful save and duration are updated only after completion.
- `/api/health` remains a live HTTP-process response while exposing nested real simulation state. `/api/readiness` returns 200 only for `OK`; degraded/failed returns 503. `/api/storage` provides the storage-only view. Debug polls readiness every two seconds independently of WebSocket; Spectator has no operations panel.

## Media subprocesses

- Every direct native invocation now calls `_run_process` with a finite timeout: 60 seconds for ffprobe/version and 900 seconds for FFmpeg render by default. Settings and CLI overrides are separate.
- Python `subprocess.run` kills and waits for the direct child on timeout. No shell/wrapper is used. The error states timeout, preservation, and retry semantics.
- The current ShortJob becomes `FAILED`; partial temporary output is removed, raw/sidecar are unchanged, later batch jobs continue, and an ordinary retry replaces the same deterministic manifest identity. A real sleeping child process test confirms it is reaped.

## Storage, publication and recovery

- Cached `StorageMonitor` reports raw/quarantine and Short bytes, complete raw/Short counts, SQLite plus journal bytes/growth, volume free space, warning/critical reasons and the fixed `WARN_ONLY` policy. Defaults are 10 GiB raw, 20 GiB Shorts, 5 GiB minimum free space, 80% warning and 1 GiB SQLite warning. Scans are off the simulation tick and warnings are rate-limited.
- New uploads write a unique WebM/JSON pair under `captures/raw/.pending/<capture-id>`, flush and fsync both, validate the pair, rename both into the legacy flat directory, then remove the transaction barrier. The two renames are intentionally not described as jointly atomic. Readers admit the pair only after its matching barrier disappears.
- Short Factory still accepts old complete schema 1.0/1.1 flat pairs. Batch and explicit processing reject incomplete, pending, linked, quarantined, and outside-directory inputs.
- Explicit offline recovery defaults to dry-run and a one-hour age gate. It detects WebM-only, JSON-only, abandoned `.tmp`, pending/interrupted upload and invalid pair evidence. Apply mode moves a safe group into a unique `captures/quarantine/<id>/` with `reason.json`; it never silently deletes. A filesystem lease prevents recovery during an active upload. Repeated recovery ignores already quarantined evidence.
- The real project scan reported four complete raws, eight Shorts, 8,069,881 raw bytes, 9,132,793 Short bytes, 18,640,896 SQLite bytes, zero quarantine bytes, about 325 GB free and status `OK`. Dry-run recovery found four valid pairs and zero residues.

## Validation and continuation

- Baseline before edits: 213 backend tests, 51 frontend tests, Ruff, mypy strict, ESLint, TypeScript strict and Vite build passed. The moved checkout required an isolated pytest `--basetemp` because the default Windows temporary directory retained unrelated sandbox ACLs; this was environmental, not a product failure.
- Final automated validation: 233 backend tests and 54 frontend tests pass, including controlled fatal loop/restart, failed and in-flight saves, HTTP FAILED/readiness, real child timeout/reap, ffprobe/FFmpeg job isolation, four-job batch continuation/retry, budget warning/critical, failed scan, schemas 1.0/1.1, active lease, orphan/temp/pending recovery, interrupted upload, process death after each publication rename, idempotence and data preservation. Ruff, mypy strict over 30 backend source modules, ESLint, TypeScript strict and Vite build pass.
- `git diff` confirms no change to domain action/decision/personality/mood/goal/economy/social/romance/scoring modules or frontend Director/communication/framing policy. Existing long-run behavioral results remain the causal baseline; no 100-day simulation was repeated for operational-only instrumentation.
- Inherited notices remain: Starlette/httpx deprecation and the Phaser bundle-size warning. Deliberately deferred work remains the MediaRecorder watchdog, multiple retry payloads, SQLite purge/foreign-key mode, manifest multiprocess locking, temporal Focus Crop, protocol deltas/runtime validation, code splitting and publication.
- See `docs/PILOT_OPERATIONS.md` for local startup, health/readiness, disk status, recovery, batch/retry, SQLite and shutdown.

Resume from the dedicated Milestone 5D commit recorded by `git log -1`. Keep the backend/capture endpoint on loopback. Do not begin publication automation, MediaRecorder redesign, behavioral calibration, new content features, or another milestone without explicit scope.

---

# Previous checkpoint — Milestone 5C4 Authoritative Character Framing / Capture Metadata

Date: 2026-09-04

Implementation base: `a6a5711c4c17b252986277240350d8289418668a` (`feat: add visual agent communication`).

Scope status: Milestone 5C4 is complete as a presentation-only geometry bridge from the existing Director/Phaser scene to capture schema 1.1 and Short Factory 1.2. The Milestone 4C2 simulation, 5A1 scoring/story threads, 5A2 attention policy, 5C3 communication meaning, API/WebSocket world contract, and SQLite persistence remain unchanged. No image detection, subject inference, hidden fixed-resolution renderer, new camera authority, LLM, audio, publication, or simulation feedback was added.

## Final framing contract

- `focusFraming.ts` waits 480 ms for an already selected Director FOCUS/HIGHLIGHT camera move, then samples real participant containers and visible Phaser communication every 100 ms for up to 1.65 seconds. A pure deterministic merge forms one clamped envelope using centralized participant/communication margins. Missing participants, unsafe width, degenerate geometry, or a resize remain ineligible instead of forcing a crop.
- `AquariumScene` supplies actual world/screen/normalized bounds plus current camera scroll, zoom, and viewport. Moment identity uses stable event/level/focus/participant scalars, preventing immutable WebSocket snapshot replacement from restarting the camera tween or the sample window. The Debug rectangle is DOM-only and is not recorded.
- `RollingCaptureController` attaches only an exact event/level/ordered-participant match to the immutable primary trigger and bounds pending regions at 24. Capture OFF/dispose clears them. Metadata schema 1.1 records authoritative source/confidence, event and participants, world/screen/normalized bounds, real canvas resolution, camera state, Director level, simulated/sample timestamps, sample count, eligibility, and reason. Existing schema 1.0 remains valid.
- The backend cross-validates every nested and summary field before atomically publishing a same-stem pair. Short Factory 1.2 rechecks geometry against ffprobe and requires every primary participant. It does not add a second margin to already padded schema 1.1 regions; the older optional editorial region retains its original factory padding. Unsafe/missing/legacy evidence records an explained `FULL_SCENE`; a safe region records `FOCUS_CROP` with the existing 1.045× maximum zoom.
- Capture remains the actual adaptive Phaser canvas. A fixed 1280×720 offscreen source was rejected because it would duplicate rendering or upscale a view the user did not see. Offline normalization remains 1080×1920 H.264/yuv420p at 30 FPS.

## Real end-to-end evidence

An isolated SQLite/backend and the real browser produced three final schema 1.1 VP9 raws at 831×620. Their measured rate stayed approximately 0.10–0.11 MiB/s, far below the unchanged 32 MiB/64-chunk capture bounds.

| Scene | Raw | Duration / size | Final crop | Short result |
| --- | --- | ---: | --- | --- |
| social (`AFFINITY_CHANGED`) | `clip-20260904T151828-c9f0ff2c8adb` | 27.09 s / 2.91 MiB | 254,0 348×620 | `short-c31daa07390127c87a196610`, 26.53 s / 1,807,308 bytes |
| romance (`ROMANTIC_RELATIONSHIP_STARTED`) | `clip-20260904T151924-b5b87f7f6a69` | 26.64 s / 2.85 MiB | 258,0 348×620 | `short-bc358d9bd615a5054417a10b`, 26.27 s / 1,825,828 bytes |
| goal (`GOAL_COMPLETED`) | `clip-20260904T152308-d012fa780d48` | 26.84 s / 2.54 MiB | 224,0 348×620 | `short-907d4c74266e7021a892aa94`, 25.90 s / 1,665,146 bytes |

Every final MP4 probes as 1080×1920 H.264/yuv420p/30 FPS. Frames extracted at the same instant from `FULL_SCENE` and `FOCUS_CROP` were inspected for all three scenes. Full Scene retained more environment but reduced agents/bubbles; Focus Crop made the supported event readable from the scene itself, retained every primary participant and relevant bubble, and introduced no stretching or clipping. The goal crop also retains a nearby bystander, which is acceptable because it does not hide the primary agent or invent a tighter subject.

A retained schema 1.0 social raw (`clip-20260902T164031-4b8b118f9c2e`) was processed unchanged by the new factory and correctly selected `FULL_SCENE`; it produced a valid 1080×1920 H.264/yuv420p/30 FPS, 32.27-second Short. Short Factory never writes to or deletes source WebM/JSON pairs.

Viewport validation covered 1440×810 (992×620 canvas), 1366×768 (918×620), and 390×844 (334×520, no horizontal overflow). Desktop/notebook produced safe Focus Crop regions. Mobile deliberately fell back to Full Scene because a 309-pixel two-person envelope inside a 334-pixel canvas left no safe crop; both agents and their communication remained visible. Fresh real-browser console inspection had no errors or warnings. HTTP world snapshots, WebSocket live updates/reconnection, SQLite `integrity_check=ok`, and zero foreign-key violations were confirmed.

## Corrections, validation, and continuation

Two real integration issues were corrected. First, React effect dependencies used the `DirectedMoment` object identity, so each immutable snapshot replacement restarted camera movement and geometry sampling; stable scalar identity now preserves the settled window. Second, the first Short Factory path added its legacy margin to an already padded schema 1.1 region and rejected a valid pair; padding is now source-specific. No Director threshold, capture timing, visual phrase, score, or simulation behavior changed.

Focused coverage includes deterministic central/single/pair/moving envelopes, communication inclusion, edge clamping, unsafe distant fallback, exact capture attachment, schema 1.0/1.1 validation, dimension/summary rejection, typical authoritative crop, unsafe fallback, and legacy behavior. Final gates passed with 213 backend tests, Ruff over source/tests/scripts, mypy strict over 27 source files, 51 frontend tests, ESLint, TypeScript strict, and the Vite production build. The only messages remain the inherited Starlette/httpx deprecation and Phaser bundle-size warning. Generated raws, MP4s, frames, isolated SQLite, and fixture scripts remain under ignored `.tmp/` and do not enter Git.

Current limitations are deliberate: geometry is sampled only for real automatic FOCUS/HIGHLIGHT moments; resize or narrow scenes prefer Full Scene; there is no face/character detection, persistent tracking, authored focal point, offscreen renderer, or crop for CARD/manual captures. Native canvas resolution varies with the viewport, while output normalization remains offline.

Resume from the dedicated Milestone 5C4 commit recorded by `git log -1`. Confirm a clean tree and read `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this checkpoint before any later slice. Do not begin LLM, dialogue, audio, publication, tracking/detection, or new simulation systems without explicit scope.

---

# Previous checkpoint — Milestone 5C3 Social Readability / Visual Communication Pass

Date: 2026-09-02

Implementation base: `27aa684d72dcfb55088dcc3dfdee86b77f46051c` (`feat: polish automatic short content`).

Scope status: Milestone 5C3 is complete as a frontend-only presentation observer. It turns existing immutable action/event/state evidence into finite visual communication inside the Phaser canvas. The Milestone 4C2 simulation, 5A1 scoring/story threads, 5A2 Director decisions/camera policy, 5B rolling capture/upload boundary, 5C2 editorial pipeline, HTTP/WebSocket schema, persistence, and SQLite are unchanged. There is no LLM, free dialogue, text memory, voice/TTS, audio/music, lip sync, new behavior, advanced crop, or publication.

## Visual communication contract

- `visualCommunication.ts` owns pure deterministic policy. A centralized PT-BR catalog provides multiple short variants for positive/neutral/negative conversations, directional interest, friendship, rivalry, mutual interest, relationship start/end, completed goals, housing change, missed expense, and supported thoughts. An FNV-style stable hash over seed/event identity, participants, timestamp, and semantic context chooses variants; it never uses `Math.random()` or wall-clock randomness.
- Brief structured-start icons cover `EAT`, `WORK`, `BUY_FOOD`, `REST`, `SLEEP`, and `SOCIALIZE`; they are no longer persistent for an action lasting hours. Conversation symbols use the real `affinity_delta`: `💬🙂` above +0.25, `💬😠` below −0.25, and `💬` otherwise. Only significant, relationship/romance-related, Director-framed, or deterministically sampled conversations receive text. Two-speaker snippets run sequentially for 1.85 seconds each instead of stacking.
- Directional `INTERESTED` communication is anchored only to the source agent. `MUTUAL_ROMANTIC_INTEREST_FORMED` uses `💕` and explicitly says the interest is mutual without implying dating. `ROMANTIC_RELATIONSHIP_STARTED` uses `♥` and an unambiguous namoro phrase; friendship and rivalry use `🤝` and `⚔`. Mood may select only a more restrained semantically equivalent phrase and cannot change classification or outcome.
- Thoughts are occasional windows into explicit snapshot state, not invented telemetry. Hunger at least 75, energy at most 30, low financial reserve, imminent work, an active goal, or real directional interest while socializing with that same target can qualify. Admission is deterministically sparse per 90 simulated-minute window and each agent has a 180 simulated-minute thought cooldown. Normal hunger does not produce a hunger thought.
- Central limits allow at most two textual bubbles and five icon bubbles, with at most one text bubble per involved agent. Formal romance (500), mutual interest (480), directional interest (455), bonds (440), significant goal/economy/housing events (410+), relevant conversation (330), thought (210–265), and routine action start (100) form the replacement order. Text lasts 3.2–4.2 seconds; icons last 1.6–1.9 seconds. An existing Director `FOCUS` adds 25 and `HIGHLIGHT` adds 35 only to admission priority.
- `VisualCommunicationRenderer.ts` owns a fixed seven-container Phaser pool. Rounded high-contrast bubbles follow the real interpolated agent position or pair midpoint, inverse-scale against camera zoom, clamp inside `worldView`, offset simply near edges/other text, and show sequential speaker anchors. It creates no per-frame textures, timers, tweens, listeners, or DOM nodes; shutdown destroys the pool and bounded policy state.
- Debug DOM exposes active template ID, source, priority, duration, reason, presented/dropped/replaced counters. Spectator communication itself is exclusively Phaser content. The unchanged `RollingCaptureController.attachCanvas` still calls the one real `HTMLCanvasElement.captureStream(30)`, so bubbles/icons/snippets enter WebM while HUD, cards, daylight overlay, controls, and diagnostics remain outside.

## Controlled browser and replay validation

- Requested scenarios were exercised in the real app: high-hunger thought, eat, work, positive and negative conversation, friendship, rivalry, unilateral interest, mutual interest, and dating. Positive/negative symbols followed real deltas; one unilateral-interest bubble appeared only over Ana; mutual interest and dating were visibly distinct; all PT-BR accents and emoji/symbol glyphs rendered without empty boxes.
- 1440×810, 1366×768, and 390×844 were inspected. Bubbles stayed attached to the framed agents, pair messages used the midpoint, text remained inside the canvas at camera zoom/borders, and the mobile world remained first and unobscured. Director FOCUS/HIGHLIGHT framed the pair without any communication-layer camera command.
- A 12-second live sample stayed at exactly one canvas and 450 DOM nodes before/after. The renderer is additionally bounded by its seven-object pool and the policy cleanup test. The browser presented no application error, warning, clipped bubble, or runaway object symptom.
- The focused replay test feeds identical snapshots/events through fresh layers and gets identical templates, symbols, anchors, and logical ordering. Other tests prove bounded seen IDs/messages/thought windows and cleanup. No simulation replay was needed because `git diff 27aa684 -- backend` is empty and the new code cannot feed back into authoritative state.

## Real canvas captures and 5C2 outputs

All sources were produced by the real browser/MediaRecorder against an isolated backend and fixed raw directory. Same-stem JSON contains the real primary trigger and capture evidence. The unchanged 5C2 factory accepted every pair and used `FULL_SCENE`, preserving the Director camera and in-scene communication.

| Evidence | Raw VP9 WebM | Raw size / duration | 5C2 H.264 output | Output size / duration |
| --- | --- | ---: | --- | ---: |
| social conflict (`AFFINITY_CHANGED`, HIGHLIGHT) | `clip-20260902T164031-4b8b118f9c2e.webm` | 4,465,553 bytes / 32.35 s | `short-b472122140a779a0511d1070.mp4` | 1,842,482 bytes / 32.27 s |
| reciprocal interest (`MUTUAL_ROMANTIC_INTEREST_FORMED`, HIGHLIGHT) | `clip-20260902T164116-c9d1103d5cd1.webm` | 4,230,398 bytes / 29.56 s | `short-d5856883cb69b7aa3e24a3aa.mp4` | 1,752,834 bytes / 29.50 s |
| formal namoro (`ROMANTIC_RELATIONSHIP_STARTED`, HIGHLIGHT) | `clip-20260902T204042-ad7f2e6d32e3.webm` | 3,304,269 bytes / 26.25 s | `short-3e5a0e72da17a340f11c1def.mp4` | 1,638,380 bytes / 26.17 s |

The three final outputs probe as 1080×1920 H.264/yuv420p at 30 FPS and full FFmpeg decode returns zero errors. Event-frame inspection answers the milestone's primary question without reading the upper hook: the social scene shows `💬😠 Não estamos nos entendendo.`, the romance scene shows `💕 O interesse é recíproco`, and the formal scene shows `♥ O namoro começou` over the two framed participants. The 5C2 event reinforcement remains complementary below the scene.

Two concrete presentation issues were corrected. First, scene updates initially compared Phaser's global update timestamp with message creation from the scene clock, causing premature expiry after reload/reconnect; all communication lifecycle operations now use `this.time.now`. Second, the first formal raw selected `Agora estão namorando`, duplicating the 5C2 reinforcement almost exactly. Only that canvas template variant changed to `O namoro começou`; a new real 817×620 raw and Short confirmed the correction. Short Factory templates/timeline, Capture, and Director were not changed. The superseded validation artifact remains ignored and is not product state.

## Final gates and limitations

- Backend: 205 tests pass; Ruff passes source/tests/scripts; mypy strict passes 27 source files. The inherited Starlette/httpx deprecation warning remains the sole backend warning.
- Frontend: 45 tests pass (12 new communication cases); ESLint passes; TypeScript strict passes; Vite production build passes. The bundle is 1,495.15 kB / 410.44 kB gzip JavaScript and 31.67 kB / 7.16 kB gzip CSS. The inherited Phaser chunk-size warning remains non-blocking.
- The layer deliberately has a fixed phrase catalog and coarse compact bubbles, not prose generation or conversational memory. System emoji rendering was validated on the target browser, but glyph appearance can vary by operating system. Thoughts are sparse and cannot narrate nuanced intent absent from state. `FULL_SCENE` remains the honest capture mode when raw metadata lacks an authoritative focus rectangle.
- Generated validation raws, Shorts, frames, SQLite, and fixture code stay under ignored `.tmp/`; no capture artifact or validation state enters the commit. The backend, package dependencies, scoring formula, Director thresholds, capture timing/policy, and Short Factory code have no diff.

Resume from the dedicated Milestone 5C3 commit recorded by `git log -1`. Confirm a clean tree and read `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this checkpoint before any later slice. Do not begin LLM, dialogue, voice, audio, advanced framing/crop, publication, or new simulation systems without explicit scope.

---

# Previous checkpoint — Milestone 5C2 Content Polish Pass

Date: 2026-09-02

Implementation base: `78e302a3512364d6a5ca4a0c06aafaac5333795d` (`feat: add local short factory`).

Scope status: Milestone 5C2 is complete as a deterministic offline editorial/composition refinement over the existing Short Factory. The completed Milestone 4C2 simulation, 5A1 Event Scoring/Story Threads, 5A2 Director, 5B Capture, frontend, API/WebSocket, and SQLite are unchanged. There is no publishing, platform API, watcher, thumbnail generator, LLM, TTS/narration, music, or behavioral feedback.

## Final content contract

- `short_templates.py` owns a `pt-BR` locale boundary, factual event/category fallbacks, and two to four deterministic variants for known romantic, social, housing, economic, goal, and survival transitions. SHA-256 over event identity/type/locale chooses the variant. Title, description stub, event reinforcement, template index, and locale are persisted; missing catalog names degrade to `Morador N`, never raw technical IDs.
- Copy is bounded and evidence-only. It may name participants, event transition, simulated day/time, StoryThread presence, or a nearby secondary moment. It does not invent dialogue, intent, cause, duration, emotional certainty, or secondary-event timing.
- The finite timeline is hook 0–3.2 s; participant identity approximately 1.4–5.6 s; context/category/time approximately 3.6–7.2 s; primary-event reinforcement from the exact captured offset for 2.8 s; then breathing room and a branded ending over the final 2.6 s. Video fades in over 0.15 s and out over 0.7 s.
- ASS safe areas use 72 px left, 220 px right, 128 px top for the hook, and a 420 px lower reservation for event reinforcement. `AI AQUARIUM` remains a small top-left brand until the centered closing. Category accents vary while typography and hierarchy stay consistent.
- `FULL_SCENE` keeps an aspect-correct Lanczos-scaled foreground over its own dark blurred background and is the safe default. `FOCUS_CROP` requires an additive, dimension-matched `AUTHORITATIVE` rectangle covering every primary participant with padding; only then may it apply a slow maximum 1.045× zoom starting two seconds before the event. Every job persists the plan and reason. Legacy `BLURRED_BACKGROUND_FIT` remains parseable only for V1 manifest compatibility.

## Real V2 artifacts and inspection

| Source | V2 output | Final hook | Duration | Bytes | Strategy |
| --- | --- | --- | ---: | ---: | --- |
| HIGHLIGHT romance | `short-47de864fe5e4c4a73fac247c.mp4` | `Caio e Diana decidiram começar um namoro` | 26.000 s | 1,143,899 | `FULL_SCENE` |
| FOCUS economy | `short-21179332bee055d52783c488.mp4` | `Bruno não conseguiu pagar uma despesa` | 32.667 s | 1,401,528 | `FULL_SCENE` |
| FOCUS social + nearby housing | `short-bd579cfe54c38e988b6ed748.mp4` | `Elisa e Felipe construíram uma amizade` | 31.033 s | 1,361,923 | `FULL_SCENE` |
| explicit manual test | `short-33ea0727a25119ad1e1c3875.mp4` | `Um teste visual dentro do AI Aquarium` | 31.133 s | 970,675 | `FULL_SCENE` |

Each output was inspected at 0 s, 1 s, 3 s, immediately before the trigger, at the trigger, after reinforcement, and near the final frame. Zero seconds is intentionally black during entry fade. Hooks were readable, participant/context stages did not overfill the frame, reinforcement never preceded its event, the original Director camera motion remained visible without stretched characters, lower/right safe regions stayed clear, and every clip reached a finite `AI AQUARIUM`/simulated-day ending. The romance output played from start through its black final frame in Windows Reprodutor Multimídia.

V1/V2 comparisons used the same romance and economy raws. V1 kept hook, people, context, category, time, and brand present for the whole clip; its centered hook/participant text was visibly clipped during a camera move. V2 retains the same raw evidence while staging information, left-aligning the upper stack, displaying event reinforcement only at the true offset, leaving quiet frames, and closing intentionally. No post-comparison visual correction was required.

All four probe as 1080×1920 H.264/yuv420p at 30 FPS. Full FFmpeg decode returned zero errors for every file. A separate ignored validation copy with a controlled, dimension-matched authoritative region also exercised the real `FOCUS_CROP` FFmpeg path end to end: it produced a decodable 1080×1920 H.264/yuv420p/30 FPS artifact without distortion. This is contract validation, not fabricated production evidence. The ignored output manifest reads the earlier V1 jobs and the new additive V2 fields together. Original raw WebM/JSON pairs remain untouched.

## Validation, limitations, and continuation

- Focused Short Factory coverage: 19 tests for six requested categories, factual/deterministic variants, bounded text, unknown-name fallback, temporal ASS cues, event alignment, intentional ending, complete-scene fallback, authorized/safe focus crop, unsafe-region fallback, trim, manual admission, deduplication, batch isolation, retry, manifest bounds, and unavailable-tool errors.
- Final project gates: 205 backend tests pass; Ruff passes source/tests/scripts; mypy strict passes 27 source files; 33 frontend tests pass; ESLint, TypeScript strict, and Vite build pass. The only messages are the inherited Starlette/httpx deprecation and Phaser-size Vite warning.
- All current real raws lack `editorial_focus_region`, so `FULL_SCENE` is the honest strategy. `FOCUS_CROP` is validated as a contract/test path but has no fabricated production example. Adding focus metadata to Capture/Director was not justified by a bug and remains outside this slice.
- The housing transition is only a secondary trigger in the social raw and has no separately persisted real-time offset. It is acknowledged as another important moment, not promoted into a false timed housing Short. There is no retained primary goal raw. Real primary housing/goal examples require future genuine captures.
- The factory remains explicit local CLI/file processing with a single manifest owner. It adds no audio, publication, platform integration, thumbnail, narration, or content-driven simulation optimization.

Resume from the dedicated Milestone 5C2 commit recorded by `git log -1`. Confirm a clean tree and read `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this checkpoint before any later slice. Preserve the immutable raw, observer-only, and offline boundaries.

---

# Previous checkpoint — Milestone 5C Short Factory V1

Date: 2026-09-02

Implementation base: `174ac6f1644e4e1c8c515f8179ed2859231cfcb1` (`feat: add rolling video capture`).

Scope status: Milestone 5C is complete as a local/offline consumer of immutable 5B WebM/JSON pairs. It adds no simulation behavior, frontend behavior, API route, WebSocket field, SQLite table, Director policy, capture rule, Event Scoring calibration, or StoryThread state. Publishing, platform integration, automatic upload, thumbnails, LLMs, narration/TTS, music, and generated dialogue remain out of scope.

## Pipeline and job model

- `backend/src/ai_aquarium/short_factory.py` owns strict metadata/media validation, deterministic trim/text/layout, FFmpeg execution, probing, atomic output, deduplication, bounded manifest, and per-job failure isolation. `backend/scripts/short_factory.py` exposes `--clip` and `--all`; batch defaults to FOCUS/HIGHLIGHT while a manual raw requires explicit selection or `--include-manual`.
- `ShortJob` persists a deterministic SHA-256-derived ID, PROCESSING/COMPLETED/FAILED status, capture identity, primary and secondary triggers, participant IDs/stable names, category/score, input/output probe fields, trim, factual generated copy, tool versions, bounded processing log/error, paths, and timestamps. Completed output pairs are reused. FAILED entries may be retried and replaced under the same ID; jobs do not delete or alter raws.
- Input validation checks sidecar shape, fixed same-stem filenames, file size, WebM/Matroska container, real codec/dimensions/duration, event/category, score, and eligible Director level before rendering. A bad job writes failure evidence and does not stop later batch entries. Manifest history is capped at 256 and writes atomically.
- FFmpeg/ffprobe resolve from explicit CLI paths, `AQUARIUM_FFMPEG_PATH`/`AQUARIUM_FFPROBE_PATH`, or `PATH`. Final validation used the portable FFmpeg 9.0.1 essentials build with libx264/libass; the executable archive matched its published SHA-256 before use. No binary is stored in Git.

## Vertical composition and copy

- The output contract is 1080×1920, 30 FPS, H.264/libx264, yuv420p, fast-start MP4. The source is split: one cover-scaled copy is darkened and blurred into the 9:16 background; one copy is scaled to at most 960 pixels wide, keeps its aspect ratio, receives a restrained border, and is centered. The pipeline discards source audio and adds none.
- Clips up to 35 seconds remain whole. Longer inputs choose a deterministic window centered around the metadata event timing, preferring 12 seconds before and retaining at least 15 seconds after when available.
- ASS overlays reserve safe zones for the hook, participant names/context, category plus simulated day/time, and `AI AQUARIUM`. PT-BR copy uses deterministic factual templates for romance, social, housing, economy, personal goals, survival, generic fallback, and manual test. A StoryThread or secondary trigger may be acknowledged as context; dialogue, motives, causality, age, and facts absent from metadata are never invented.

## Real generated artifacts and visual evidence

| Source | Result | Trigger evidence | Duration | Bytes |
| --- | --- | --- | ---: | ---: |
| FOCUS economy | `short-797bf2a1546f746636f594a4.mp4` | Bruno / `RECURRING_EXPENSE_MISSED` | 32.667 s | 1,209,186 |
| HIGHLIGHT romance | `short-f908f73c950cc7964e4350fb.mp4` | Caio + Diana / `ROMANTIC_RELATIONSHIP_STARTED` | 26.000 s | 1,016,210 |
| FOCUS social with nearby event | `short-4e41a553390c18b1cdb65f99.mp4` | Elisa + Felipe / `FRIENDSHIP_FORMED`; secondary `HOME_CHANGED` | 31.033 s | 1,188,146 |
| explicit manual test | `short-bb2deb476459b3e0774852e0.mp4` | marked `MANUAL_TEST` | 31.133 s | 787,092 |

All four probe as 1080×1920 H.264/yuv420p at 30 FPS with one video stream and no audio stream. Start, primary-event, and end frames were extracted and inspected: composition stayed 9:16, foreground characters were not stretched, the self-video background filled the frame, safe-zone text remained readable, and accents rendered correctly. The HIGHLIGHT romance MP4 was opened and played in the native Windows media player; the active timeline, motion, overlay, and final framing were visually confirmed. Original 817×620 WebM/JSON pairs remain untouched.

## Validation and current boundary

- Short Factory focused coverage: 14 tests for category templates, safe-zone ASS output, trim, explicit manual handling, completed-job deduplication, batch admission, names, invalid-job isolation/raw retention, retry, manifest bound, and clear missing-FFmpeg failure.
- Final project gates: 200 backend tests pass; Ruff passes source/tests/scripts; mypy strict passes 26 source files; 33 frontend tests pass; ESLint, TypeScript strict, and Vite production build pass. Full MP4 decode and CLI deduplication were also rechecked after documentation consolidation.
- The source modules for Simulation, Event Scoring, StoryThread state, Director, Rolling Capture, API, persistence, and frontend remain byte-for-byte outside this change. HTTP/WebSocket and SQLite behavior therefore remain at the validated 5B baseline and are covered by the unchanged complete suites.

Current limitations are deliberate: Short Factory is an explicit CLI, not a watcher or background queue; one process should own a given manifest directory; generated MP4s and metadata are local ignored artifacts; source recordings may keep a wide camera view because the raw metadata has no authoritative spatial crop coordinates. V1 preserves that evidence rather than fabricating subject tracking. It creates neither narration nor audio and performs no publishing.

Resume from the dedicated Milestone 5C commit recorded by `git log -1`. Confirm a clean tree and read `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this checkpoint before any later slice. Do not add publication/platform APIs, LLM-generated text, narration/TTS/music, thumbnails, or feedback into simulation/scoring/Director without separately explicit scope.

---

## Previous checkpoint — Milestone 5B Capture / Rolling Buffer V1

Date: 2026-09-01

Implementation base: `043581ae0ca8fcfe40e4ce38ef65ff70eb74a227` (`feat: add automatic spectator director`).

Scope status: Milestone 5B is complete as an opt-in auxiliary observer. The real Phaser canvas can maintain a bounded pre-roll and automatically save raw FOCUS/HIGHLIGHT clips with structured metadata. The completed Milestone 4C2 world, 5A1 scoring/thread model, and 5A2 Director/camera lifecycle are unchanged. There is no Short Factory, editing, generated media, or publication integration.

## Capture architecture and policy

- `frontend/src/aquarium/capture.ts` owns pure timing/state policy; `rollingCapture.ts` owns browser media APIs and upload; `CaptureSession` remains distinct from `DirectedMoment`. `AquariumCanvas` exposes only its existing Phaser canvas to React.
- Capture defaults OFF. ON uses `canvas.captureStream(30)` and chooses supported MIME in VP9 → VP8 → WebM order. The real validation selected `video/webm;codecs=vp9` at the canvas's native 817×620 resolution and configured 2.5 Mbps video bitrate.
- Requested pre/post-roll is 15/20 real seconds. Recorder chunks are requested every second, the rolling window is capped at 32 MiB and 64 chunks, one session at 50 seconds, and secondary triggers at 16. Idle recorder epochs rotate at the pre-roll boundary so every saved clip uses ordered chunks from one WebM container epoch; actual pre-roll can be shorter immediately after enabling/rotation.
- Only new `FOCUS`/`HIGHLIGHT` moments trigger automatically. `CARD` is ignored. A nearby eligible moment extends the same bounded session and is stored as a secondary trigger while the primary trigger stays immutable. Director OFF yields no automatic clips; the Debug-only test trigger is explicitly `MANUAL_TEST`.
- Capture observes what actually happened and never delays a moment, holds the camera, modifies selection, or feeds state to the backend simulation. The video contains the Phaser world, characters, camera motion, and Phaser effects. DOM clock/HUD, CSS daylight overlay, cards, controls, and panels are outside the raw file by design.

## Storage and failure boundary

- `POST /api/captures/raw` is the only upload surface. It accepts only normalized WebM MIME, a strict base64-JSON metadata header capped at 16 KiB, and a streamed body capped at 64 MiB. The client supplies no path or filename.
- `RawCaptureStorage` resolves one configured fixed directory, creates a server UUID/time stem, writes a temporary body, and publishes same-stem `.webm`/`.json` files with cleanup on any failure. It does not execute media or store chunks/metadata in SQLite.
- Only one finalized payload may await upload. A single failed Blob remains available for explicit retry; there is no infinite offline queue. MediaRecorder, codec, stream, or upload failure changes only Capture state. The Director, WebSocket, UI, and simulation continue.
- OFF stops recorder/tracks and clears buffer/session/retry. Reload may lose the rolling buffer and session metrics; this is an explicit V1 limitation. Completed files remain under `captures/raw/`, whose generated contents are Git-ignored.

## Real capture and replay evidence

- Manual Debug capture generated `clip-20260901T202824-cb50a66e603d.webm`: 2,120,244 bytes, 31.16 seconds, 11.14-second actual pre-roll, 20-second post-roll, 817×620, 30 FPS, VP9, plus valid same-stem JSON.
- Controlled `CARD` (`GOAL_ABANDONED`, score 55) produced no file. FOCUS (`RECURRING_EXPENSE_MISSED`, 70) generated `clip-20260901T203144-c067255fed82.webm`: 2,220,496 bytes, 32.77 seconds, 12.74-second pre-roll. HIGHLIGHT (`ROMANTIC_RELATIONSHIP_STARTED`, 90) generated `clip-20260901T203210-845e98e28d18.webm`: 1,701,985 bytes, 26.02 seconds, 5.99-second pre-roll.
- Nearby FOCUS (`FRIENDSHIP_FORMED`, 70) followed five seconds later by HIGHLIGHT (`HOME_CHANGED`, 95) created one extended clip, `clip-20260901T203241-d867b242792a.webm`: 2,020,982 bytes, 31.03 seconds, 5.98-second pre-roll. Its JSON kept friendship as primary and home change as one secondary trigger.
- Files were non-empty, WebM/VP9, paired with structured JSON, and generated through automatic backend upload rather than browser download. The latest WebM opened in the Windows media player. The moving Phaser scene and Director camera were present; DOM elements were absent as specified.
- After the three automatic clips, the active rolling buffer was about 8.1 seconds/eight chunks/0.47 MiB and did not retain prior clip Blobs. Switching OFF immediately reported zero duration, chunks, and bytes while retaining only bounded scalar clip metrics.
- The live isolated backend and frontend stayed connected, the clock advanced through capture/upload, browser console remained free of warnings/errors, and the Director continued presenting. Controlled restart/reconnection did not permanently disable capture.

## Validation and current boundary

- Final gates pass: 186 backend tests; Ruff over source/tests/scripts; mypy strict over 25 backend source files; 33 frontend tests; ESLint; TypeScript strict; and Vite production build. The build is JS 1,477.60 kB / 405.05 kB gzip and CSS 31.67 kB / 7.16 kB gzip. Only the inherited Starlette/httpx deprecation and Phaser chunk-size notice remain.
- Backend coverage adds strict metadata decoding, server-owned filenames, byte limits, empty/wrong-MIME rejection, partial-file cleanup, atomic pairs, and endpoint success/rejection. Frontend coverage adds nine pure capture-policy tests: ring expiry/caps, CARD exclusion, FOCUS/HIGHLIGHT/manual admission, pre/post-roll, retained active pre-roll, overlap/extension, maximum duration/secondary cap, OFF, upload success/error, and input non-mutation.
- No simulation, event-scoring, story-thread, Director threshold, attention, or camera module changed. Capture adds no SQLite table; the isolated database retained `integrity_check=ok` and zero foreign-key violations.
- Raw V1 has no audio, DOM composition, persistent buffer, background-service recording, clip browser/gallery, remux/editing, 9:16 crop, overlays, captions, narration, music, thumbnails, publishing, FFmpeg production pipeline, LLM, or Short Factory.
- The browser controls clip duration using MediaRecorder elapsed time and single-epoch chunks. Container inspection is limited to the recorded metadata and successful native-player opening; no production transcoder or probe dependency was introduced.

Resume from the dedicated Milestone 5B commit recorded by `git log -1`. Confirm a clean tree and read `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this checkpoint before any later slice. Do not begin Short Factory, editing, crop, caption, narration, or publication without a separately explicit request.

---

## Previous checkpoint — Milestone 5A2 Director Visual V1

Date: 2026-09-01

Implementation base: `823cf170d90ca9eae499391bbd3ecd2bedc11bcf` (`feat: add event scoring core`).

Scope status: Milestone 5A2 is complete as a frontend-only presentation layer. It consumes the immutable score/thread output of 5A1 and may only ignore, show the existing card, compose the existing camera focus, or add a restrained highlight treatment. Backend production source/tests, score formula/calibration, Utility AI, decisions, actions, movement, needs, work, economy, goals, relationships, romance, mood, clock, persistence, and event generation remain unchanged. Capture, recording, rolling buffers, automatic screenshots, generated narrative, LLMs, publication, and platform integrations remain out of scope.

## Presentation architecture

- `frontend/src/aquarium/director.ts` is a pure reducer invoked on new scored events and scheduled expirations, never per Phaser frame. React matches each `ScoredEvent` to its source `WorldEvent` and optional backend `StoryThread`; there is no frontend score formula or duplicate thread state.
- `DirectedMoment` contains event ID/type/sequence, unchanged score and category, participants, source location, backend thread ID, simulated timestamp, `IGNORE`/`CARD`/`FOCUS`/`HIGHLIGHT`, suggested focus/duration, attention priority, reason codes, and its relation to the current moment. It is local, bounded, non-authoritative, and never persisted or emitted.
- Thresholds are 45/65/80. Card/focus/highlight durations are 5/7/9 seconds with 2.5/3.5/4.5 seconds of protected minimum exposure. A 20-point score margin plus a strictly higher level is required for preemption. The inter-moment cooldown is 2.5 seconds.
- The queue is deduplicated and capped at four. Backend active-thread event count adds at most four points of queue priority without modifying score. Capacity drops are explicit session metrics. Decision history is capped at 30 and retains at most eight ignore samples so routine volume cannot erase every useful decision.
- Same-thread input updates the card/focus in place and extends by two seconds at most twice, with a 15-second total bound. A category shown in the prior twelve simulated hours is lowered one presentation level and loses queue priority unless it continues the current thread; this is recency-based diversity, not a quota.
- A visual target comes only from authoritative participants/location. One participant focuses that agent, two frame both, and location is used only when no participant exists. No target degrades to card. `CARD` is always camera-neutral; only focus/highlight call the existing eased Phaser primitive.
- Natural completion increments one overview-return signal. Manual pan, zoom, selection, follow, overview, or location focus immediately clears current/queue, cancels automatic return, and establishes a 12-second local cooldown. Director OFF likewise clears automatic attention, observes later scores for Debug, and never replays them when re-enabled.
- Visual Pass V2 still owns the single card renderer and camera primitives. The highlight is only a restrained CSS treatment. Debug adds a compact Director section for ON/OFF, current event/score/level/thread/reasons, queue, override, metrics, and recent bounded decisions.

## Deterministic replay and attention evidence

- Twelve focused Director tests cover: score 10 ignored; intermediate card; high camera/highlight; 80 preempting 45 only after protection; 55 not preempting 52; smooth same-thread extension; immediate manual yield; OFF producing zero automatic output; missing target degrading to card; queue bounds/diversity; full known-sequence equality; and non-mutation.
- The known sequence includes routine movement, goal completion/abandonment, economic pressure, unilateral/mutual interest, formal relationship, and competing events. Replaying it twice yields deeply equal Director state and metrics.
- The real seed-2026 30-day replay received 11,213 scores, ignored 11,178, and presented 35 scored events through 34 started moments: 21 cards, 12 focuses, two highlights, one same-thread extension, zero natural preemptions, and zero attention-budget drops. Average planned moment duration was 5.941 seconds and frequency was 1.167 presented events per simulated day.
- Presented categories were 24 personal-goal, six economy, two survival, two housing, and one romance. Goal events remained the dominant source, but recency diversity yielded 13 goal cards, ten goal focuses, and only one goal highlight; housing produced the other highlight. The Director therefore did not become a repeated goal-highlight machine, and no 5A1 score was recalibrated.
- Director OFF consumed the same 11,213 inputs with zero cards, focuses, highlights, current moment, or queue. The 30-day behavioral snapshot still matched 5A1/4C2 exactly: 219 conversations, 252 salaries/shifts, 84 purchases, two home changes, hunger maximum 88.72, energy minimum 41.50, and minimum money 1,400 cents.

## Real application validation and corrections

- Final gates: 182 backend tests and 24 frontend tests pass; Ruff passes source/tests/scripts; mypy strict passes all 24 backend source modules; ESLint and TypeScript strict pass; Vite production build passes. The only warnings are the inherited Starlette/httpx deprecation and Phaser chunk-size notice.
- The real isolated v0.10 backend returned health OK, ten agents, 128 bounded scores, and 15 active thread summaries at inspection. The browser received live WebSocket snapshots and the clock advanced; the controlled WebSocket fixture also disconnected/reconnected and returned to `Ao vivo`.
- Isolated SQLite returned `integrity_check=ok`, zero foreign-key violations, and one `event_scoring_state` row. The normal project database was not used by the validation.
- Browser validation covered Director ON/OFF with no retained replay, camera-neutral card, two-agent focus, highlight, 46→86 preemption, same-romance-thread extension, natural overview return, manual zoom/follow/pan/selection, Debug evidence, day and night tint, and 1440×810, 1366×768, and 390×844. All sizes retained one canvas and no horizontal overflow; the mobile card stayed inside the 375-pixel client width.
- A fresh 27-second controlled session ended with one canvas, one active card, 151 DOM nodes, and zero console warnings/errors. Twenty seconds and a reconnect later it still had one canvas, zero card, 146 DOM nodes, `Ao vivo`, and no console messages; no timer/listener/DOM accumulation appeared.
- Visual inspection found and fixed two real issues: `CARD` still carried an agent focus and moved the camera, so cards now always suggest `NONE` and Canvas defensively gates camera calls to focus/highlight; malformed/additive goal metadata could make Debug call a method on an undefined label, so goal event copy now degrades to “um objetivo pessoal”. Both corrections have regression coverage through the final frontend suite and browser checks.
- Production build remains one existing Phaser-heavy chunk: JS 1,462.31 kB / 400.72 kB gzip and CSS 30.14 kB / 6.93 kB gzip, versus the 5A1 baseline 1,449.42 / 396.76 and 28.42 / 6.58. The bounded increase is presentation/debug code. The Director adds no dependency, backend payload field, animation-frame policy, generated texture, or persistent frontend storage.

## Current limitations and next boundary

- Real 30-day history naturally contained no formal dating event and no presentation contention, so natural preemption remained zero. Controlled deterministic replay and browser fixture demonstrate preemption, queueing, and continuity without changing world probabilities.
- Category diversity is deliberately a single recency downgrade, not a quota. Goals remain most presentations because they are most high-scoring real events; future tuning should use longer observational evidence rather than mutate 5A1 scores for visual balance.
- The Director restores overview after natural completion rather than reconstructing an arbitrary previous manual camera pose. Manual input cancels the automatic lifecycle entirely.
- Metrics are session-local and cumulative; the detailed decision history is intentionally bounded and not persisted. Reloading starts a fresh visual session and marks retained scores seen.
- There is no capture, recording, clip buffer, crop, caption, narration, generated prose, media export, posting, or content-platform integration.

Resume from the dedicated Milestone 5A2 commit recorded by `git log -1`. Confirm a clean tree and read `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this checkpoint before any next slice. Do not begin capture/recording or change simulation/scoring behavior without a separately explicit request.

---

## Previous checkpoint — Milestone 5A1 Event Scoring Core + Story Threads

Date: 2026-09-01

Implementation base: `4b055b490dd3aeb4442db5d532316bcac819645c` (`feat: complete spectator visual pass v2`).

Scope status: Milestone 5A1 is complete as an observer-only backend/domain layer. Every structured event now produces a deterministic, explainable `ScoredEvent` and meaningful transitions may update a bounded `StoryThread`. No Utility AI, agent decision, action, movement, need, resource, economy, housing, goal, mood, social, attraction, dating, clock, event-generation, Spectator, Debug, card, or camera rule changed. Director selection, `DirectedMoment`, recording, generated narrative, LLMs, and publication integrations remain out of scope.

## Event observation architecture

- `event_scoring.py` is isolated from every behavior service. `SimulationEngine._emit` creates and records the authoritative `WorldEvent`, then sends that immutable record to `EventScoringSystem` exactly once.
- Snapshot v0.10 adds bounded `scored_events` and `story_threads`. They are inspection/future-5A2 data only; the frontend was not changed and still uses its existing explicit Visual Pass V2 allowlist.
- The exact score is `clamp(base + rarity + repetition + magnitude + continuity, 0, 100)`. Each component is rounded and persisted separately, so its sum reproduces the final score.
- Base scores cover every `EventType` and are validated as exhaustive. Routine actions use 3–10, salary 14, conversation 20, affinity 25, survival/economic pressure 30–52, goals/formal social/housing/interest 50–70, mutual interest 70, dating start 80, and dating end 84.
- Rarity is `cap / sqrt(previous_count + 1)`: at most +3 for base ≤24 and +8 otherwise. Repetition is keyed by event type plus participants, not unique ID, and fades linearly from at most −16 to zero across three simulated days. Directional interest retains source/target order; symmetric participants and pair-thread IDs are canonical.
- Magnitude reads only existing event metadata plus at most four points of bounded recent economic-pressure context. It distinguishes need severity, reserve and expense coverage, low balance, affinity delta, housing cost/reserve change, attraction/stability evidence, goal duration, and salary size without introducing any domain state or action.
- Explicit continuity links goals, formal bonds, economic pressure → downgrade, unilateral → mutual interest → dating, and dating → breakup. It contributes up to +10 and fades to +5 over 60 days. The scorer consults the bounded recent-event window and the latest matching thread summary, so high-volume movement events cannot erase a multi-day arc. Upgrades do not inherit crisis continuity.
- Threads exist only for meaningful survival, economic-pressure, housing, personal-goal, formal-social, and romantic events. They store IDs/category/participants, first and last simulated timestamp, event count, cumulative/peak relevance, last type, and active state. There is no prose or visual instruction.
- Scored history and thread summaries are capped independently at 128. Threads expire after 60 inactive simulated days; pruning prefers the least-recent inactive summary, then enforces the hard cap on active summaries. A later event starts a fresh summary under the stable conceptual ID.

## Persistence, replay, and controlled evidence

- One additive `event_scoring_state` SQLite row stores version, last source-event sequence, cumulative event-type counts, 128 recent scores, 128 thread summaries, and expiry count. It is saved atomically with source events and all existing world state. Legacy worlds bootstrap once from their retained recent event window; no existing table or field is repurposed.
- The known replay fixture feeds salary → unilateral interest → mutual interest → dating without running a long world. Replaying the same sequence twice yields identical scores, components, semantic keys, and thread IDs.
- Controlled tests prove: dating start scores over 50 points above salary; immediate semantic repetition scores lower; the penalty is zero after a full three-day gap; prior romantic steps add continuity; severe reserve pressure scores above mild pressure; recent pressure raises economic magnitude only within its cap; JSON/SQLite restart preserves continuity; pair IDs are canonical; history/threads are bounded and expire; duplicate scoring is idempotent while retained; and observing never mutates the source event.
- The first 10-day analysis exposed one actual retention flaw: 128 raw events covered only hours because of movement volume, so goal completion could lose its start. Continuity was moved to consult the already-bounded thread summary. No base score was changed to shape the resulting distribution.

## Deterministic real-event analysis — seed 2026, 30 days

- 11,213 events scored; minimum/mean/maximum `0.00 / 4.35 / 85.48`.
- Buckets: 10,818 `<25`; 362 `25–49`; 22 `50–74`; 11 `75+`.
- `<25` was dominated by 4,277 destinations and 2,975 arrivals, followed by 252 each of work start, work finish, and salary. `25–49` was led by 219 affinity changes, 80 low-food transitions, 34 goal starts, and 27 hunger alerts.
- `50–74` was dominated by 14 goal completions and four missed expenses, followed by one home change, one unilateral romantic interest, one low-money transition, and one additional event. `75+` contained ten completed goals and one home change whose preceding pressure formed real continuity.
- 7,136 events received a repetition penalty; 27 received continuity; 26 conceptual threads were created. The largest retained thread was `survival:agent-08` with 13 events and 462.93 cumulative relevance. No thread expired because the run was shorter than 60 days.
- Routine events peaked at 25. Economy contributed six events at 50+. Romance did not dominate: its one natural interest transition stayed at 50–74 and no formal relationship formed at this horizon.
- The distribution is intentionally low-heavy because 64.7% of all source events are destination/arrival records. It is not evidence that narrative types are suppressed: goals, housing pressure/change, economic misses, and interest all reached their intended bands. No threshold was tuned to produce a visually balanced histogram.
- Behavioral baseline matched the existing 4C2 seed-2026 30-day record exactly: 219 conversations, 252 paid shifts, 84 purchases, hunger maximum 88.72, energy minimum 41.50, and minimum balance 1,400 cents. This directly confirms that the observer did not perturb the world.

## Final validation and limitations

- Backend line before edits: 168 tests. Current suite: 182 tests pass; Ruff passes including the analysis script; mypy strict passes for 24 source files.
- Frontend remains unchanged. Its 12 tests, ESLint, TypeScript strict, and Vite production build pass; only the pre-existing Starlette/httpx deprecation and large Phaser bundle warnings remain.
- Additive SQLite creation/round-trip, scoring-state JSON, legacy-table migration, source/scored event correspondence, snapshot v0.10 HTTP/WebSocket transport, and integrity checks are covered/validated without touching the normal persistent database.
- Scoring uses explicit known event types and predecessor rules, not semantic inference. A future new `EventType` intentionally fails parameter construction until categorized and assigned a base.
- A thread retains its latest transition summary, not a complete narrative log. SQLite `events` remains the audit history; the observer state stays bounded.
- No 100-day scoring run was required: the 30-day behavior matched the documented baseline exactly, controlled replay covers rare relationship arcs, and this slice cannot feed back into simulation behavior.
- There is no Director policy, priority queue across events, `DirectedMoment`, camera command, new card, recording, generated text, or UI consumption.

Resume from the dedicated Milestone 5A1 commit recorded by `git log -1`. Confirm a clean tree and read `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this checkpoint before any next slice. Do not begin Director/5A2 without an explicitly scoped request.

---

## Previous checkpoint — Visual Pass V2 spectator / content ready

Date: 2026-08-31

Implementation base: `403b18e081db4e09510d976b75aefe1d3464b5e6` (`feat: add emergent romantic relationships`).

Scope status: Visual Pass V2 is complete as a frontend-only presentation layer over the unchanged Milestone 4C2 domain. It adds no action, score, decision, need, economy, mood, goal, affinity, attraction, dating, movement, persistence, or event-generation rule. Director/Event Scoring, recording, rolling buffer, Short Factory, publication integrations, LLM/dialogue/voice, and later social/economic systems remain explicitly out of scope.

## Presentation architecture

- `Spectator` is the default. Its selected-agent view is intentionally human: identity, visible mood band, current activity, profession, home and restrained comfort/cost context, goal, formal partner, money/material pressure, friends, and rivals. It never displays Utility score internals.
- `Debug` retains the complete Visual V1 observability surface: needs, mood/recovery, goal/progress, resources, accounting, residential evaluation/change, employment, personality, every social relation and recent memory, dating stability/history, directional attraction, Utility candidates/modifiers/considerations, and position.
- Both modes consume the same live `WorldSnapshot`; the React toggle performs no reconnect, restart, persistence write, or simulation call.
- `spectator.ts` contains pure/testable presentation policy: mode toggling, simulated-time ambient interpolation, explicit important-event mapping, a deduplicated maximum-four-card queue, selected-agent resolution, finite indicator lifecycle, and one/multi-agent camera framing.
- The ten current agent IDs map to a fixed authored appearance catalog. Hair, skin, shirt, trousers, outfit detail, accent, and accessory make every current resident distinct. A deterministic fallback exists only for unexpected future IDs. Mood changes only a small face mark and never changes identity.
- Existing Phaser objects are retained and updated. Each agent can own at most one temporary social/romantic feedback object, which is replaced rather than stacked and destroys itself after 1.7–2.3 seconds. The DOM contains one canvas, one ambient overlay, at most one event card, and bounded feed rows.
- The simulated clock exclusively drives smoothly interpolated dawn/day/dusk/night tint. The overlay is presentation-only and remains below labels, HUD, controls, and cards.
- Camera primitives are `focusAgent`, `focusAgents`, `followAgent`, `focusLocation`, and `returnToOverview`. Important-event focus composes these primitives for 3.8 seconds. Drag, zoom, selection, follow, or overview cancels pending automatic return. Auto Focus can be disabled while cards continue normally.
- Spectator uses an explicit allowlist for friendship/rivalry transitions, romantic interest/relationships, completed goals, home changes, missed expenses, and low reserve. It shows one non-blocking card and a short queue; retained history is marked seen on first load and is not replayed. Debug retains the complete event feed.

## Validation

- Baseline before edits: 168 backend tests, 6 frontend tests, Ruff, mypy strict, ESLint, TypeScript strict, and Vite build all passed.
- Final frontend coverage is 12 tests. Added cases cover mode policy, event-card allowlist/queue/deduplication, camera framing, selected-agent identity, smooth simulated-time ambient derivation, finite indicator lifecycle, deterministic ten-character catalog, and proof that presentation helpers do not mutate their inputs.
- Real-browser validation used a fresh isolated SQLite world and a temporary fixture derived from the real v0.9 snapshot. The normal persistent database was never opened by the fixture and no demonstration state was written to it.
- Verified in the real browser: Spectator, Debug, immediate switching, canvas selection, visible selected state, follow start/stop, zoom, pan, overview, event auto-focus on/off, friendship, rivalry, formal romance, work, sleep, active conversation, day/dusk/night, concise/full feeds, 1440×810, 1366×768, and 390×844.
- Cards were observed for `FRIENDSHIP_FORMED`, `RIVALRY_FORMED`, and `ROMANTIC_RELATIONSHIP_STARTED`. Auto-focus framed involved agents; disabling it kept the overview stable while the card/feed still updated.
- A clean browser session reported zero console errors or warnings. Across a 12-second live sample, the canvas count stayed at one and DOM nodes changed only from 146 to 141 as finite cards expired; there was no accumulating visual object/DOM symptom.
- HTTP returned snapshot v0.9 with ten agents. Real and fixture WebSockets delivered `world_update` v0.9, and the UI transitioned away from `Ao vivo` during a controlled stop then returned to `Ao vivo` after restart. The isolated real database returned `integrity_check=ok` and zero foreign-key violations.
- The Vite production payload changed from 1,436.62 kB / 393.41 kB gzip JS and 22.12 kB / 5.31 kB gzip CSS to approximately 1,449.40 kB / 396.76 kB gzip JS and 28.42 kB / 6.58 kB gzip CSS. The small increase is bounded presentation code; the existing Phaser chunk-size warning remains non-blocking.
- `git diff 403b18e -- backend` is empty. Therefore deterministic decisions, conversations, shifts, purchases, needs, economy, goals, bonds, attraction, and formal romance remain byte-for-byte on the 4C2 backend. The validated 30/100-day metrics below remain the causal baseline; no long simulation was repeated for a frontend-only diff.

## Current limitations

- Important-event relevance is a deliberately small explicit allowlist, not Event Scoring or a Director.
- Cards contain deterministic template copy from structured metadata; there is no generated dialogue.
- Automatic focus is a short two-agent/agent framing primitive. It does not choose scenes, predict stories, record footage, or preserve a rolling buffer.
- Agents use lightweight code-native figures rather than frame-rich sprite sheets. Recognition comes from the fixed catalog, action pose, accessory/outfit detail, name-on-focus/zoom, and selection mark.
- The existing large Phaser bundle warning remains. No new dependency, particle system, generated texture loop, or per-frame DOM update was added.

## Behavioral baseline — Milestone 4C2

The 4C2 implementation base was `55759e18e59299499bef7508ec617493a2fb9419` (`feat: add directional romantic interest`).

Scope status: Milestone 4C2 is complete. It adds sparse, exclusive, symmetric, persistent `DATING` relationships and history-driven breakup over the unchanged 4C1 directional-attraction model. It does not add marriage, sexual behavior, children, jealousy, infidelity, simultaneous relationships, polyamory, a dating market, romance actions/goals, gossip, class, advanced economy, LLMs, or later milestones.

## Architecture and behavioral contract

- `romance.py` still owns independent `A → B` and `B → A` attraction and `NONE`/`INTERESTED`. The new `romantic_relationships.py` owns one sorted symmetric pair with only `NONE`/`DATING`; affinity and `FRIEND`/`RIVAL` remain in `social.py`.
- Formation is evaluated only after an idempotently completed conversation. It requires fourteen days of sustained mutual interest, attraction at least 35 in both directions, fourteen pair interactions, affinity at least +5, four positive memories, at least two-thirds positive consistency, no rivalry, and no active partner for either agent. Mutual interest and friendship alone do not guarantee dating.
- Active exclusivity is checked on construction/restart, before repository writes, after transitions, and before snapshots. Invalid overlap is rejected rather than repaired by choosing a partner.
- Dating stability is a separate bounded 0–100 value. Its target combines weaker attraction (30%), mean attraction (15%), affinity (20%), eight recent conversation memories (25%), interaction frequency/recency (7%), and pre-outcome mood context (3%). Each completed conversation moves stability only 22% toward the target and by at most six points.
- Breakup requires at least 21 days together, stability at or below 32, three accumulated low-quality interactions, and a structural reason: rivalry, lost mutual interest, sustained negative history, prolonged disconnection, or combined deterioration. One bad interaction or temporary mood cannot end a healthy relationship.
- `ROMANTIC_RELATIONSHIP_STARTED`/`ENDED` emit exactly once with both attractions, affinity, stability, quality, evidence, duration, reason, and the completed interaction ID. Each transition adds one bounded significant memory per participant and centralized temporary mood stimuli of +6/−8.
- A breakup returns only formal state to `NONE`. It preserves both directional attractions, affinity, friendship/rivalry, goals, resources, housing, employment, and general social eligibility.
- The active partner gets at most +0.075 in existing partner ranking, attenuated by novelty. Positive friendship and dating bonuses do not stack above this preference. Distance, pair/general cooldowns, third-party opportunity, survival, work, bilateral reservation, and action commitment remain authoritative. There is no `DATE` action.
- Snapshot schema is v0.9. The additive `romantic_relationships` SQLite table stores symmetric state, stability, lifecycle timing/counts, evidence, and completed-interaction idempotency keys. Old worlds start with zero formal rows and retain all 4C1 attraction.

## Controlled validation

Thirteen focused tests cover the requested counterfactuals:

- persistent mutual attraction plus positive history forms dating;
- recent mutual interest does not form immediately;
- strong unilateral interest does not form;
- rivalry blocks formation despite high bilateral attraction;
- an occupied agent cannot start a second relationship;
- both the service and repository reject overlapping active partners;
- one negative interaction does not end a healthy relationship;
- a long artificial trajectory forms on positive history, survives initially, deteriorates across repeated adverse interactions after the 21-day minimum, ends for a structural reason, and returns both agents to the ordinary social pool;
- lifecycle memories and mood stimuli are typed, bounded, and symmetric;
- restart after formation and after breakup preserves one record/event and ignores the already evaluated interaction;
- 600 deterministic partner opportunities rank dating above friend above neutral, while every option remains reachable and dating stays below 70%.

No numeric calibration was made after seeing the simulation results.

## Deterministic simulations — 30 days

All four 30-day runs produced zero formal relationships, which is expected because formation requires long reciprocal history. Seeds 17, 404, and 9001 retained zero interested directions; seed 2026 reproduced its single unilateral `agent-08 → agent-04` interest. Counts were:

| Seed | Conversations | Shifts | Purchases | Max hunger | Min energy | Min money | Dating start/end |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 17 | 212 | 251 | 81 | 88.90 | 41.37 | 2,700 | 0 / 0 |
| 404 | 207 | 246 | 82 | 100.00 | 40.62 | 1,000 | 0 / 0 |
| 9001 | 219 | 253 | 81 | 89.77 | 41.12 | 1,100 | 0 / 0 |
| 2026 | 219 | 252 | 84 | 88.72 | 41.50 | 1,400 | 0 / 0 |

The seed-404 critical-hunger interval occurred with no romantic interest or formal relationship, so it is inherited economic/behavioral variance rather than a 4C2 effect. Every run had zero duplicate salary, expense, home, goal, romantic-interest, or formal-relationship transition; zero invalid observations; and zero committed/social interruption or stuck action.

## Deterministic simulations — 100 days

| Seed | Mutual pairs | Unilateral directions | Start/end | Active at end | Conversations | Shifts | Purchases | Max hunger | Min energy | Min money |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 17 | 3 | 2 | 0 / 0 | 0 | 643 | 841 | 271 | 89.77 | 40.25 | 1,300 |
| 404 | 6 | 2 | 0 / 0 | 0 | 602 | 822 | 266 | 100.00 | 40.62 | 250 |
| 9001 | 3 | 0 | 1 / 0 | 1 | 634 | 829 | 269 | 100.00 | 41.00 | 0 |
| 2026 | 5 | 5 | 1 / 0 | 1 | 652 | 838 | 274 | 89.60 | 40.87 | 100 |

- Seed 2026 formed `agent-01 ↔ agent-06` on day 98 after 84,960 minutes (59 days) of mutual interest and 40 pair conversations. Attraction was 54.66/58.10, affinity 25.97, and initial/final stability 67.22. Four other mutual pairs did not yet satisfy every formation criterion. The relationship was only 2,240 minutes old at the final instant; one partner still completed two third-party conversations.
- Seed 9001 formed `agent-01 ↔ agent-05` on day 77 after 43,045 minutes (29.89 days) of mutual interest. Initial stability was 67.75 and reached 71.37 after 22.51 days. Each participant completed eight conversations with the partner while also completing 11 and 16 conversations with third parties.
- Seeds 17 and 404 formed no relationship despite three and six mutual pairs. Across all seeds, fifteen mutual pairs remained unformalized and eight of ten agents in each dating seed had never dated. There was no quota or forced pairing.
- Final friendship/rivalry counts were 0/3 (seed 17), 3/3 (404), 1/4 (9001), and 2/2 (2026). Dating remained independent: the two formed pairs happened also to be friends because both consumed sustained positive history, but friendship is not a formal prerequisite.
- Sociability/conversation correlation remained 0.8043, 0.8796, 0.8836, and 0.9291. All agents retained all nine possible partners at 100 days. Busiest-pair shares remained 6.38%, 4.98%, 5.84%, and 6.13%.
- Goal completion/abandonment counts were 70/11, 64/14, 64/14, and 75/9. Home moves were 6 upgrades + 1 downgrade, 6 + 2, 6 + 3, and 4 + 1. Zero duplicate transitions, overlapping partners, invalid state/resource/social/goal observations, deadlocks, or committed/social interruptions occurred.
- Seed 404 reached hunger 100 without dating. Seed 9001 inherited one agent reaching money zero and hunger 100; the exact 4C1 comparison reproduced the same 829 shifts, 269 purchases, need extremes, money range, expenses, goals, home moves, and bonds. These are not effects of formal dating.

## Exact 4C1 comparison

The seed-9001 100-day run was repeated from an isolated archive of commit `55759e18`. 4C2 matched the baseline exactly for 634 conversations, pair-count range 4–37, all nine partners per agent, 829 shifts, 269 purchases, needs, money, recurring misses, economy dispersion, nine home moves, goals, one friendship, and four rivalries. Only the dating pair's internal trajectory changed slightly after formation: final affinity was 36.55 instead of 36.75 and directional attractions changed by +0.08/−0.50 through the intended bounded mood/partner-selection feedback. No cross-system rule or action availability changed.

Seed 2026 likewise matched the documented 4C1 baseline exactly through 100 days for 652 conversations, 838 shifts, 274 purchases, needs, economy, goals, home moves, and formal bonds; its relationship formed only near the final instant.

## Final validation and limitations

- Backend: 168 tests pass. Ruff passes for source, tests, and the long-run script. mypy strict passes for 23 source files.
- Frontend: 6 tests pass; ESLint, TypeScript strict, and Vite production build pass. Only the existing Starlette/httpx deprecation and large Phaser bundle warnings remain non-blocking.
- A copied 4C1 SQLite world migrated with ten agents and 22 directional-interest rows unchanged, created zero fabricated formal rows, and returned `integrity_check=ok` with zero foreign-key violations. A controlled persisted active relationship survived live ticking without duplicate pair rows.
- HTTP returned snapshot v0.9 with `romantic_relationships`; live `/ws` delivered v0.9, reconnected after backend restart, and kept the UI clock moving.
- The real browser displayed both the empty formal state and `Namorando Bruno`, stability, start day, and recent quality separately from directional attraction. The console had zero errors or warnings and no layout defect was observed.
- No natural breakup occurred in eight 30/100-day runs. The controlled multi-week adverse trajectory proves breakup, restart, and re-entry behavior, but natural breakup frequency needs longer observational evidence; thresholds were not weakened to manufacture one.
- Stability updates only when the pair completes a conversation. Prolonged disconnection is therefore evaluated on renewed contact rather than by a background per-tick breakup sweep.
- The system has no dating phase/action, romantic goal, orientation model, cohabitation, marriage, sex, children, jealousy, infidelity, multiple partners, dating market, gifts, obligations, or dialogue. It is a deliberately small formal layer over ordinary `SOCIALIZE`.

Historical continuation note: Visual Pass V2 was the base for the explicitly scoped Milestone 5A1 above. Preserve both presentation modes and the frontend-only authority boundary.

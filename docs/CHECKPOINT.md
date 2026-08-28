# Checkpoint — Mundo V2

Date: 2026-08-28
Implementation base: `6c30a96f1a849cef90bb340feed30bc4c1c1f96a` (`feat: complete visual pass v1`).
Calibrated social base: `94c18befafea2dc6bcbe5790ae58cdf12586d09e`, preserved by tag `milestone-3b-calibrated`.
Social-foundation baseline: `3ac7a7e222c091f9aad46b2b6631971226423a34`, preserved by tag `milestone-3b-social-foundation`.
Scope status: Mundo V2 implementation, long-run calibration, live application validation, documentation, and browser presentation are complete.

## Completed world expansion

- Expanded the deterministic map from 960×640 to 1,240×720 while preserving all nine original location IDs and routes.
- Added Café Aurora, Escritório Azul, and Oficina Rubi, bringing the world to 12 locations.
- Added explicit location categories and functions. Behavior uses functions rather than names or visuals: five locations provide `WORKPLACE`, Mercado Coral also provides `FOOD_RETAIL`, homes provide `RESIDENCE`, Praça das Águas provides `SOCIAL`, and Banco Azul provides `SERVICE`.
- Added distinct Phaser presentations for the café, office, workshop, market, and atelier. The renderer remains snapshot-only and has no simulation authority.

## Employment V2

The seed-2026 assignment is deterministic from the world seed and stable agent IDs, independent of personality and input order:

| Agents | Profession | Workplace | Schedule | Salary |
| --- | --- | --- | --- | --- |
| Ana, Felipe, João | Market clerk (`Atendente de mercado`) | Mercado Coral | 08:00–16:00 | R$ 13.00/shift |
| Bruno, Elisa | Artisan (`Artesão`) | Ateliê Central | 09:00–17:00 | R$ 13.00/shift |
| Diana, Hugo | Barista | Café Aurora | 08:30–16:30 | R$ 12.00/shift |
| Caio, Iara | Office assistant (`Assistente administrativo`) | Escritório Azul | 10:00–18:00 | R$ 15.00/shift |
| Giovana | Mechanic (`Mecânico`) | Oficina Rubi | 11:00–19:00 | R$ 16.00/shift |

- `employment_version=2` is persisted through an additive SQLite migration.
- A legacy agent in `WANDER` migrates immediately. An agent already committed to `WORK` completes the original workplace, schedule, and payment before migrating, preventing mid-shift contract changes.
- Work commute/start/finish/salary events expose additive profession, workplace, schedule, salary, and employment-version metadata.
- Food purchases target the structured `FOOD_RETAIL` capability, so adding other commerce locations does not turn them into implicit markets.

## Calibration rationale

Initial V2 runs showed that R$ 10–11 daily wages had no margin against the existing R$ 12 daily food package cadence. This could legitimately drive an agent to zero money and critical hunger without any accounting or social deadlock. The smallest sustainable correction retained the R$ 12 barista salary, moved that shift to 08:30–16:30 so the fixed sleep window does not systematically miss it, and set the market salary to R$ 13. The artisan, office, and mechanic schedules/salaries remain differentiated.

No social candidate, partner-selection weight, cooldown, affinity formula, compatibility baseline, memory rule, or conversation duration changed. Mundo V2 therefore changes encounter geography and coworker repetition, not the Milestone 3B social model.

## Deterministic simulations (seed 2026)

### 30 days

- 257 completed shifts/payments and 82 purchases; workplace shifts: market 70, atelier 52, café 51, office 54, workshop 30.
- Maximum hunger 86.45, minimum energy 41.50, minimum money R$ 34.00; no critical need or zero balance.
- 219 conversations and all 45 pairs represented, with 1–14 conversations per pair and sociability/conversation correlation `0.8638`.
- 55 coworker conversations and 164 cross-workplace conversations.
- Affinity range −12.93..+6.98, mean −0.41: 21 positive, 0 neutral, and 24 negative pairs.
- Zero duplicate salaries, invalid decisions/resources, deadlocks, committed/social interruptions, stuck social actions, or missing core completions.

### 100 days

- 846 completed shifts/payments and 270 purchases; workplace shifts: market 237, atelier 170, café 162, office 178, workshop 99.
- Maximum hunger 86.45, minimum energy 40.87, minimum money R$ 27.00; no critical need or zero balance.
- 618 conversations and all 45 pairs represented, with 2–38 conversations per pair and sociability/conversation correlation `0.9552`.
- 168 coworker conversations and 450 cross-workplace conversations.
- Affinity range −30.27..+22.43, mean −0.59: 21 positive, 0 neutral, and 24 negative pairs.
- Zero duplicate salaries, invalid decisions/resources, deadlocks, committed/social interruptions, active interactions at the final tick, stuck social actions, or missing core completions.

Compared with calibrated Milestone 3B at 100 days, Mundo V2 completed 32 fewer conversations (618 versus 650) while retaining all-pair coverage. Repeated coworkers and the expanded geography produced a deeper negative tail and more varied encounter frequency. The correlation with sociability rose from 0.9250 to 0.9552. Shifts increased from 804 to 846, purchases remained 270, maximum hunger improved from 87.67 to 86.45, minimum energy moved from 44.37 to 40.87 but remained healthy, and minimum money improved from R$ 12.00 to R$ 27.00.

## Final validation

- Backend: 104 tests pass; Ruff passes; mypy strict passes for all 16 source files.
- Frontend: 4 deterministic presentation tests pass; ESLint, TypeScript strict, and the Vite production build pass.
- Live HTTP reports `status=ok` and snapshot version `0.2` with 10 agents, 12 locations, five workplaces, and five professions.
- A real WebSocket returns `world_update` with the same versioned snapshot and reconnects after a backend restart.
- Live SQLite reports `integrity_check=ok`, zero foreign-key violations, and durable agents, events, relationships, and interactions.
- Browser validation confirmed the expanded map, distinct new workplace identities, live clock, market/atelier/café/office/workshop employment data, staggered routines, selection, and WebSocket updates with no application console errors.
- The browser pass found and fixed two presentation defects only: the map panel no longer stretches to the full technical-sidebar height, and the camera hint no longer intercepts clicks on residents behind it.
- Known non-blocking warnings remain the Starlette TestClient/httpx deprecation and the Vite Phaser bundle-size warning.

## Intentional boundaries and resume point

- No friendship/enmity labels, romance, mood, social class, advanced economy, additional companies, groups, Director, audio, LLM, or external API was added.
- Location schedules/opening hours beyond work shifts, finite market stock, careers, promotions, rent, and broader economic production remain future work.
- The fixed staffing catalog is intentionally sized for ten agents; population scaling needs a separately designed allocator.

Resume from the dedicated Mundo V2 commit recorded by `git log -1`. Confirm a clean Git tree and the preserved `milestone-3b-calibrated` tag, then read `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this file before beginning any later slice.

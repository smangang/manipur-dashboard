# Where the build differs from the PRD

## Would not work as written

| PRD | Built | Why |
|---|---|---|
| `core.jobs.status` is a stored generated column using `CURRENT_DATE` | The `marts.jobs` view works it out, using the date in India | PostgreSQL only allows immutable expressions in generated columns |
| `ops.data_freshness.is_stale` is a stored generated column using `now()` | The `ops.data_freshness_status` view | Same reason |
| `projects.project_code` is unique, and `project_updates` references it | Projects are unique by `source_record_id`, the site's own id. Updates link through `project_id`, which stays NULL when a code is ambiguous | DARPAN reuses codes: 672 projects shared 656 codes in one department |
| Unique constraints include columns that can be NULL | `UNIQUE NULLS NOT DISTINCT` | Otherwise each reload would duplicate rows with a blank block, village or date |
| `projects.utilisation_pct` is `NUMERIC(6,2)` | Plain `NUMERIC` | An overspend above 9,999.99% would reject the row, but the PRD says warn and keep it |

Milestone 4 follow-up: `/projects/{project_code}` and the "unique project_code count" check need to use the site id instead.

## Changed because of what the sources show

- MGNREGA tables have a required `scheme` column (`MGNREGA` or `VB-G RAM G`), which is part of their unique keys. [VB-G RAM G replaced MGNREGA on 1 July 2026](https://www.pib.gov.in/FactsheetDetails.aspx?Id=151136), so 2026-27 has both.
- Projects have `amount_unit`. DARPAN labels costs in lakhs, but some look like rupees. Amounts are stored as published.
- `geo_mapping` has a required `boundary_version`, because constituencies may be redrawn.
- Source URLs follow the source check of 22 December 2026, not the PRD's guesses.
- The registry has 17 sources rather than 8 to 12: 12 checked sources and five sites that the scheme list cites.

## Changed for safety

- Next.js 16 instead of 14. On 22 December 2026 `npm audit` reported critical vulnerabilities, including remote code execution, in 14.2.35, the newest 14 release. The fix it offered was version 16.
- Staleness depends on each source's cadence instead of a fixed 2 days, which would always flag weekly and monthly sources.
- The registry loader refuses to enable a source whose robots.txt or terms are not cleared. The owner decided on 22 December 2026 that a source with open crawling rules and no published terms may be automated; those are DARPAN projects, DARPAN updates and MPSC adverts, recorded as `none_published` with an `owner_approved` date.
- The PRD takes job details from advert PDFs. MPSC's are mostly scans with little or garbled text, so details come from `advert_readings.csv`, tied to the exact PDF. A closing date read by machine is marked `needs_review`.
- Notices about results, interviews and candidate lists are skipped, and their PDFs are never fetched.
- Runs from test files are marked `is_fixture`. They never load into core tables and never make a source look fresh.

## Added

- Every core table has all the provenance columns that section 7 asks for.
- `core.jobs.needs_review`, which section 8.2 refers to.
- `raw.source_documents.run_id`, to tie each snapshot to its run.
- `core.schemes.review_note`, shown to readers as "Still to be checked", and `ops.link_status` for the link monitor.
- Scheme `status` defaults to `unknown` instead of `active`.

## Not built yet

- The e-Seba connector: no public vacancy list was found to read.
- The MPSC online notices parser has only been tested on a synthetic page, because that site may not be fetched. Compare it with the real page before enabling the source.
- CSV export, Redis caching and scheduled runs. "What changed this week" on the home page.
- SQLAlchemy models: the endpoints use plain SQL with Pydantic response schemas.
- S3 and MinIO storage: setting either one fails with an error.
- Recharts, Metabase, the ops scripts and the reverse proxy belong to later milestones.
- `PRD.md` is not in the repository yet.

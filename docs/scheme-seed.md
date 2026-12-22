# The scheme seed list

`backend/seeds/schemes_seed.csv` holds 60 schemes in 11 categories. Each row links to the official Manipur government page or report it came from.

**Nothing in it is verified.** Every row loads with `is_verified = false` and `last_verified` empty. The text was read with an automated page reader, sometimes from a stored copy of the page, and shortened. Someone must compare each row with its source before marking it verified.

How complete it is:

| Field | Rows filled, of 60 |
|---|---|
| Eligibility | 34 |
| Benefits | 38 |
| Documents required | 3 |
| Neither eligibility nor benefits | 18 |

The 18 rows with only a name are mostly Social Welfare schemes, where the department publishes an application form but no readable description.

Three columns are handled differently from the rest:

- `review_note` says what to check for that row, such as two official pages giving different amounts. Readers see it on the scheme page.
- `verified_on` is the date a person compared the row with its source. It marks the scheme verified.
- `retrieved_on` becomes `fetched_at`. It is the date of the stored copy where that was known, and otherwise the date the page was read.

The PRD asks for 11 categories without naming them, so the names in `scheme_categories.csv` are a proposal.

Reloading the seed updates rows, and deletes schemes that were removed from it. A row verified only in the database is left alone.

# Candidate Transformer

A multi-source candidate data pipeline that ingests a recruiter CSV
(structured) and public GitHub profiles (unstructured), normalizes and
merges them into one canonical, trustworthy candidate profile, and
projects that profile into a runtime-configurable JSON shape.

## Pipeline

```
detect -> extract -> normalize -> merge -> confidence -> project-to-output -> validate -> export
```

- **Extract**: `parser.py` reads `input/recruiter.csv`; `github_parser.py` fetches
  profile + repo data from the public GitHub REST API for usernames listed in
  `input/github_urls.txt`.
- **Normalize**: `normalizer.py` handles emails, E.164 phone numbers, dates
  (`YYYY-MM`), canonical skill names, URLs, and best-effort country codes.
- **Merge**: `merger.py` combines per-candidate records using a documented
  conflict policy (see below) and records provenance for every field.
- **Confidence**: `confidence.py` scores each field and the overall profile
  based on source reliability and cross-source corroboration.
- **Project**: `projector.py` reshapes the canonical record per `config.json`
  (field subset, renames, provenance/confidence toggles, missing-value policy).
- **Validate**: `validator.py` validates both the canonical record and the
  final projected output using Pydantic before anything is written.

## Conflict-Resolution Policy

- Contact fields (name, email, phone) prefer the recruiter CSV — recruiters
  hand-verify this data.
- Technical/profile fields (headline/bio, skills) prefer GitHub — closer to
  the candidate's own words/work.
- List fields (emails, phones, skills) are unioned across sources rather
  than overwritten.
- Every field write is recorded in `provenance` with its source and method.

## Setup

```bash
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Running

```bash
python src/main.py --config config.json
```

Output is written to `output/profile.json` and also printed to stdout.

To run with a different output path:

```bash
python src/main.py --config config.json --output output/custom.json
```

## Configuring Output

Edit `config.json` — no code changes required. Supported keys:

| Key | Purpose |
|---|---|
| `fields` | Top-level canonical fields to include |
| `field_map` | Rename/remap a field from a canonical path, e.g. `"primary_email": "emails[0]"` |
| `normalize` | Documents intended normalization per field (applied upstream) |
| `include_provenance` | `true`/`false` |
| `include_confidence` | `true`/`false` |
| `on_missing` | `"null"`, `"omit"`, or `"error"` |

## Inputs

- `input/recruiter.csv` — columns: `name, email, phone, current_company, title`
- `input/github_urls.txt` — one GitHub profile URL or username per line

## Tests

```bash
pytest tests/ -v
```

## Edge Cases Handled

- Missing/empty CSV or GitHub input files (pipeline continues with whichever source is available)
- Malformed emails/phones (discarded, not guessed)
- Invalid/404 GitHub usernames (skipped with a warning, never crashes)
- GitHub API rate-limiting/failures (treated as a missing source for that candidate)
- Duplicate skills across repos (de-duplicated by canonical name)
- A row with no name at all (dropped; logged; cannot satisfy required schema field honestly)

## Assumptions / Descoped

- Candidate matching across sources is done by case-insensitive full name
  (no shared ID exists between CSV and GitHub in this assignment's sample
  data).
- LinkedIn and resume/PDF sources are not implemented (GitHub + CSV chosen
  per assignment's "at least one from each group" requirement).
- `years_experience` and `education` are left as schema placeholders
  (not populated by either chosen source) — descoped under time pressure.
- Date normalization (`normalizer.normalize_date`) is implemented and
  tested but unused by the current two sources, since neither CSV nor
  GitHub profile in this assignment supplies start/end employment dates.

## Sample Output

After running:

```bash
python src/main.py --config config.json
```

The pipeline generates:

```
output/profile.json
```

The output contains a canonical candidate profile with:
- Normalized candidate information
- Canonicalized skills
- Source provenance
- Confidence scores
- Configurable output fields
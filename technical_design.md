# Multi-Source Candidate Data Transformer — Technical Design

**Pipeline:** detect → extract → normalize → merge → confidence → project-to-output → validate → export.
Detect checks which input files exist (CSV / GitHub URL list); extract reads
raw rows via `parser.py` / `github_parser.py`; normalize cleans individual
fields (`normalizer.py`); merge combines per-candidate records across
sources (`merger.py`); confidence scores each field and the overall record
(`confidence.py`); project-to-output reshapes per `config.json`
(`projector.py`); validate checks both the canonical record and the
projected output against Pydantic schemas (`validator.py`) before export.

**Canonical schema & normalization:** One fixed `CandidateProfile` Pydantic
model (see `models.py`): `candidate_id, full_name, emails[], phones[],
location{city,region,country}, links{linkedin,github,portfolio,other[]},
headline, years_experience, skills[{name,confidence,sources[]}],
experience[], education[], provenance[], overall_confidence`. Emails are
lowercased and regex-validated; phones are parsed via `phonenumbers` and
normalized to E.164; dates are normalized to `YYYY-MM` via `dateutil`;
skills are mapped through a canonical alias table (e.g. `js → JavaScript`);
country is best-effort mapped to ISO-3166 alpha-2 from free text, defaulting
to `null` when uncertain rather than guessing.

**Merge / conflict policy:** Sources are grouped by reliability per field
type. Contact fields (name, email, phone) prefer the recruiter CSV since
recruiters hand-verify this data; technical/profile fields (headline, skills)
prefer GitHub since it reflects the candidate's own words/work. List fields
(emails, phones, skills) are unioned rather than overwritten. Every field
write appends a `ProvenanceEntry{field, source, method}` so every value is
traceable. Confidence is computed per field from a base score by source
type (CSV: 0.85, GitHub: 0.7), boosted by +0.10 (capped at 0.99) when two or
more sources corroborate the same field. `overall_confidence` is the
weighted mean of all populated top-level field confidences, with identity
fields (name, email) weighted 1.5x since they drive downstream candidate
matching.

**Runtime config / projection:** `config.json` drives `projector.py`
without any code changes: `fields` selects which top-level canonical fields
appear; `field_map` lets the caller rename/remap a field from a canonical
dotted/indexed path (e.g. `"primary_email": "emails[0]"`); `include_provenance`
/ `include_confidence` toggle those sections off; `on_missing` controls
behavior (`null`, `omit`, or raise `ProjectionError`) when a configured path
resolves to nothing. The canonical record (`models.py`) never changes shape
based on config — only the projection layer does — keeping the engine and
the output contract cleanly separated. The projected dict is re-validated
with a dynamically built permissive Pydantic model before export.

**Edge cases handled:** (1) missing/empty CSV or GitHub source file — that
source contributes nothing, pipeline continues; (2) malformed email/phone —
discarded rather than guessed, preserving "honestly empty over
wrong-but-confident"; (3) invalid/404 GitHub username — skipped, logged,
never crashes the run; (4) GitHub API failure/rate-limit — treated as a
missing source for that one candidate, not a fatal pipeline error; (5) a CSV
row with no name and no matching GitHub data — dropped, since `full_name`
is a required schema field and there is nothing honest to put there.

**Deliberately descoped under time pressure:** LinkedIn/resume/PDF parsing
(GitHub + CSV satisfy the "one structured + one unstructured" requirement);
populating `years_experience` and `education` (neither chosen source
supplies this data); fuzzy/ML-based candidate matching across sources
(name-based exact match used instead, documented as an assumption).

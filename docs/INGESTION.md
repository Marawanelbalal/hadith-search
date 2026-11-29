# Research data ingestion

Files generated offline (queries, rubrics, pools, LLM judgments, system runs, validation
samples, assignments) are loaded into the application database (`app.db`) through one
code path, used by both the admin page (`POST /admin/ingest`) and the CLI:

```bash
cd backend
python manage.py ingest <kind> <file> --name <name>            # dry run: validate and report
python manage.py ingest <kind> <file> --name <name> --apply    # write
```

## Guarantees

- **All or nothing.** Every row is validated first; if any row fails, nothing is written and
  the report lists each problem with its line number (up to 200).
- **Dry run by default.** The dry run computes the same change report (inserted / updated /
  unchanged / deleted per table) inside a transaction and rolls it back.
- **Idempotent.** Each ingestion is recorded in `ingest_batches` with the file's SHA-256 (plus
  mode and companion files). Loading the same file again under the same kind and name is a no-op.
- **Merge or replace.** `merge` (default) upserts rows. `replace` first clears the named pool,
  judgment set, run group or draft round, then loads the file.
- **Referential checks.** Hadith ids must exist in the corpus; query ids must be known (or the
  row must carry the query text); validation rounds that are already open cannot be reloaded.
- **Provenance.** Rows record the batch that wrote them; the batch records who uploaded it and when.

## Kinds and accepted shapes

JSON Lines (one object per line) or a JSON array of the same objects is accepted for every kind.
Unknown extra fields are ignored.

| Kind | `--name` means | Row fields | Also accepted |
| --- | --- | --- | --- |
| `queries` | batch label | `query_id`, `query` / `text_ar`, `text_en`, `split` (test/dev/train), `status` (active/held_out/retired), `tags`, `rubric` | `{qid: "text"}`, `{qid: {...}}`, a pooling file `{"queries": {qid: {"query": ...}}}` |
| `rubrics` | batch label | `query_id`, `rubric` | `{qid: {"0": ..., "1": ..., "2": ...}}` |
| `pool` | pool name | `query_id`, `hadith_id`, `arabic_text` / `text`, `query`, `rubric`, `systems` | a pooling file (`hadith_ids` + `runs` per query); text is then taken from the corpus |
| `judgments` | judgment set name | `query_id`, `hadith_id`, `grade` (integer 0/1/2), `justification`, `needs_second_opinion`, `model` | batched records `{"query_id", "status", "judgments": [...]}`; batches whose status is not `valid` are skipped with a warning |
| `runs` | run group (runs are named `<name>/<system>`) | `system` / `run`, `query_id`, `hadith_id`, `rank`, `score` | rankings `{qid: {system: {hadith_id: rank}}}`, a pooling file's `runs` |
| `validation_sample` | round name | `query_id`, `hadith_id`, `weight`, `stratum` (any object), `frame_source`, `task` (`query`, `rubric`, `arabic_text`), `is_overlap`, `is_pilot` | companion files `--overlap` / `--pilot` listing `{query_id, hadith_id}` |
| `assignments` | batch label (`--round` names the round) | `annotator` (username or pseudonym), `query_id`, `hadith_id`, `position` | |

Notes:

- **Tags** are facet/value pairs: `{"retrieval": "dense"}`, `{"retrieval": ["dense"]}` or
  `["retrieval:dense", "topic:prayer"]`. Tags in a file replace that query's tags for the facets
  the file mentions.
- **Rubrics** have exactly the keys `"0"`, `"1"` and `"2"`. A changed rubric becomes a new
  current version (the report warns); earlier versions are kept. An admin can switch the current
  version with `PATCH /admin/queries/{id}/rubric/current`.
- **Pools and rounds store a text snapshot** of every narration, so annotators see exactly the
  text that was judged, even if the corpus is rebuilt later.
- **Validation-sample strata, weights and overlap/pilot flags are admin-only.** They are never
  sent to annotators. Pass `--pool` to take text from a pool and `--judgment-set` to link the LLM
  judgments the round is compared against; `--round-kind pilot` marks a pilot round. Sample items
  that are not in that pool get their text from the corpus, and the report lists them as a warning:
  check it before confirming, since that text may differ from what the LLM judged.
- **A file whose overall shape is wrong** (for example a pooling file with a run entry missing its
  `id`) is reported as invalid at `file`, like a row error, and nothing is written.

## Admin endpoints

| Endpoint | Purpose |
| --- | --- |
| `POST /admin/ingest` | multipart: `kind`, `name`, `mode`, `dry_run` (default true), `file`, optional `overlap`, `pilot`, `manifest`, `pool`, `judgment_set`, `round_kind`, `round` |
| `GET /admin/ingest/kinds` | kinds and modes |
| `GET /admin/ingest/batches[/{id}]` | ingestion history and stored reports |
| `GET /admin/queries[/{id}]` | queries with tags, rubric versions, judgment distribution, pools |
| `GET /admin/pools`, `/admin/judgment-sets`, `/admin/runs`, `/admin/overview` | catalogue |
| `GET/POST/PATCH /admin/users` | accounts (create, role, activate/deactivate, reset password) |

The upload size limit is `MAX_UPLOAD_MB` (default 50).

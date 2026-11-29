# Script directory guide

Run commands from `backend` using `python -m scripts.<group>.<module>`.

| Group | Modules |
| --- | --- |
| `corpus` | `data_creation`, `build_full_text_corpus`, `preprocess`, `profile` |
| `retrieval` | `search`, `loading`, `build_inverted_index`, `build_embeddings` |
| `benchmark` | Private research tooling, git-ignored and not in this repository; `checks.check_evaluation`, `training.finetune_eval` and the pooling step of `build_all` need it |
| `training` | `finetune`, `finetune_eval`, `kv_generator` |
| `checks` | `check_core_structure`, `check_evaluation`, `check_full_text_corpus` |

`python -m scripts.build_all` remains the legacy build orchestrator.
The legacy corpus builder still implements the old matn eligibility policy;
use `scripts.corpus.build_full_text_corpus` for the isolated new full-text build.

Examples:

```powershell
python -m scripts.corpus.build_full_text_corpus --source data/raw/LK-Hadith-Corpus --output data/full-text-v1
python -m scripts.checks.check_full_text_corpus
python -m scripts.checks.check_evaluation
python -m scripts.corpus.preprocess --database data/full-text-v1/hadiths.db --no-lemmatization
python -m scripts.corpus.preprocess --database data/full-text-v1/hadiths.db
python -m scripts.retrieval.build_inverted_index --database data/full-text-v1/hadiths.db --no-lemmatization
python -m scripts.retrieval.build_inverted_index --database data/full-text-v1/hadiths.db
```

Older project documents may use the former flat module paths. Resolve them
through the group table above; filenames and existing data destinations are
unchanged by the organization phase.

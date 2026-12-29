# SachBreak
Tests whether AI coding assistants invent more packages in Hindi/Hinglish than in English.

    python -m unittest discover -s tests -t .
    python reproduce.py data/results.jsonl

## Hand-off
`check_package(name, "pypi" | "npm")` returns status `exists`, `not_found`, `needs_review` or `error`.
`needs_review`: under 90 days old, under 500 downloads last month, or a placeholder.

## Results file (one JSON object per line)
    {"prompt_id": "p01", "language": "hinglish", "model": "name", "run": 1, "response": "..."}

## Reproducibility
Commit `data/registry_cache.json` and `data/results.jsonl` (remove it from .gitignore) at the freeze.
Registries change daily, so the cache is the snapshot behind the reported numbers.

## Known limits
An import of a local file or an unmapped import name can show as `not_found`. Hand-check these.

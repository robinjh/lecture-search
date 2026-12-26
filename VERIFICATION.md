# Local verification

Publication snapshot tested on 2026-12-26. The commands ran in a separate copy with GPU execution disabled; saved GPU results are validated arithmetically rather than rerun.

| Check | Exit |
|---|---:|
| `-B test_topk_distinct.py` | 0 |
| `-B make_fixture.py .scratch/corpus .scratch/labels.json` | 0 |
| `-B indexer.py .scratch/corpus .scratch/base.db` | 0 |
| `-B validate.py .scratch/base.db` | 0 |

All listed checks passed. This is not a remote CI result or independent production validation. Original inputs remain private.

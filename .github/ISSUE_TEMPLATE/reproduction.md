---
name: Reproducibility report
about: A successful replay, a source revision or a failure to rebuild a result
title: "[Reproduction] "
---

**What did you run?** State the task, public commit, operating system, Python version and whether you used an empty cache. Describe any changes to the reference setup.

**What happened?** For a complete CPU replay, you may paste the optional summary from `python -B reproduce/report_replay.py --run .replay/audit`. Otherwise give the first failed step, the expected result and a short, redacted error. If a data provider revised an input, include the public file name and digests.

**Was this a new model?** If applicable, describe its training cutoff, allowed inputs, handling of missing values, fallback, issuance coverage and paired score.

This issue is public. Review all text before posting. Omit local paths, personal details, access tokens, raw observations, verification labels and full logs. No contact information is needed.

# Experiment workflows

Each workflow describes its registered forecast origins, reference forecasts and paired score. Use the [release downloader](../reproduce/README.md) for inputs stored in fixed public archives.

| Experiment | What it checks |
|---|---|
| [Coverage masks](coverage-masks/README.md) | How observed forecast gaps and matched masks change the D1 and D2 comparisons |
| [Scalar fallback](scalar-fallback/README.md) | The full-roster score when a scalar reference fills unavailable Surya forecasts |
| [Independent MagNet replay](magnet/README.md) | Matched scores, coverage bias and fallback in an external Dst +1 h task |
| [D1 spatial control](c1-spatial-control/README.md) | AIA spatial information versus a mean-flat control at the same forecast times |
| [D3 input gaps](c5-input-gaps/README.md) | How incomplete spacecraft history affects paired, orbit-weighted forecast comparisons |
| [D3 missing verification](c5-missing-truth/README.md) | What the registered comparisons can establish without future verification for every issue |
| [Registered Surya replay for D1 and D2](surya/README.md) and [source audit](surya/audit/README.md) | The representation, fold-specific readouts, source clocks and scaling checks |

# Reproduce SpaceWx-Bench

Download the repository, keep its directory layout and run `python -IBS replay.py` with CPython 3.11. The manifest covers all distributed files except itself. Each ZIP is a self-contained numerical study or a named input. Extract studies separately into short, empty paths. Run commands from the extracted root, with a fresh output path each time. The study files and their internal checksums stay together.

| Study | Procedure |
|---|---|
| [Decisions](kits/SpaceWx-Bench-Decisions.zip) | Follow the [participant and full replay commands](experiments/decisions/README.md). The participant uses only the standard library. The full run includes D2 block contrasts and D6 dynamic programming. |
| [Alerts](kits/SpaceWx-Bench-Alerts.zip) | Follow [METHODS](experiments/alerts/METHODS.md) to install the locked dependencies and run the matched warning and orbit checks. |
| [Models](kits/SpaceWx-Bench-Models.zip) | Use the study environment and run experiments/models/replay.py then experiments/models/audit.py. [Weights](weights) are grouped by evaluation year. |
| [Access](kits/SpaceWx-Bench-Access.zip) | Run python -IBS experiments/access/start.py for a real-data example. [Training and model adapter](experiments/access/README.md). |
| [Records](kits/SpaceWx-Bench-Records.zip) and [Horizons](kits/SpaceWx-Bench-Horizons.zip) | Use the included README and check scripts for linked uses, UK electricity demand and user weights. [Scoring guide](scoring/SCORING.md). |
| [Fractions](kits/SpaceWx-Bench-Fractions.zip) | Six-task input and update decomposition. D3 replay starts at the published orbit cells. Rebuilding the cells also requires restricted inputs. |

The numerical archives are immutable inputs. Use the local files listed below in place of download instructions inside them. Keep all bundled notices. See [task-specific sources and limitations](experiments/decisions/START.md).

## Study inputs

The [calendar input](kits/calendar-input.zip) and [ephemerides](companions/horizons-vectors) supply fixed splits, scoring assets and spacecraft positions. The [calendar workflow](reproduce/CALENDAR.md) explains which original observations are needed for refits. Use the [locked classifier parameters](companions/refresh/models) when checking published D2 classifiers.

- [SpaceWx-Bench-Access.zip](kits/SpaceWx-Bench-Access.zip)
- [SpaceWx-Bench-Action.zip](kits/SpaceWx-Bench-Action.zip)
- [SpaceWx-Bench-Alerts.zip](kits/SpaceWx-Bench-Alerts.zip)
- [SpaceWx-Bench-Audit.zip](kits/SpaceWx-Bench-Audit.zip)
- [SpaceWx-Bench-Conditional.zip](kits/SpaceWx-Bench-Conditional.zip)
- [SpaceWx-Bench-Deadlines.zip](kits/SpaceWx-Bench-Deadlines.zip)
- [SpaceWx-Bench-Decisions.zip](kits/SpaceWx-Bench-Decisions.zip)
- [SpaceWx-Bench-Direction.zip](kits/SpaceWx-Bench-Direction.zip)
- [SpaceWx-Bench-Fractions.zip](kits/SpaceWx-Bench-Fractions.zip)
- [SpaceWx-Bench-Horizons.zip](kits/SpaceWx-Bench-Horizons.zip)
- [SpaceWx-Bench-Increments.zip](kits/SpaceWx-Bench-Increments.zip)
- [SpaceWx-Bench-Inspection.zip](kits/SpaceWx-Bench-Inspection.zip)
- [SpaceWx-Bench-Joint.zip](kits/SpaceWx-Bench-Joint.zip)
- [SpaceWx-Bench-Lead-Audit.zip](kits/SpaceWx-Bench-Lead-Audit.zip)
- [SpaceWx-Bench-Models.zip](kits/SpaceWx-Bench-Models.zip)
- [SpaceWx-Bench-Paired.zip](kits/SpaceWx-Bench-Paired.zip)
- [SpaceWx-Bench-Radio.zip](kits/SpaceWx-Bench-Radio.zip)
- [SpaceWx-Bench-Records.zip](kits/SpaceWx-Bench-Records.zip)
- [SpaceWx-Bench-Recovery.zip](kits/SpaceWx-Bench-Recovery.zip)
- [SpaceWx-Bench-Refresh.zip](kits/SpaceWx-Bench-Refresh.zip)
- [SpaceWx-Bench-Stream.zip](kits/SpaceWx-Bench-Stream.zip)
- [SpaceWx-Bench-Transfer.zip](kits/SpaceWx-Bench-Transfer.zip)
- [SpaceWx-Bench-Value.zip](kits/SpaceWx-Bench-Value.zip)

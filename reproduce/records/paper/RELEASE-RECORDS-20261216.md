# Rebuild the records edition

**SpaceWx-Bench: What Must a Forecast Archive Keep?** Review draft, 16 December 2026. The author list and submission are pending. Use the root paper and code from one edition. Preserve all component notices.

[PDF](https://github.com/ZubinZhou/SpaceWx-Bench/blob/e7e998e77b0b90da4cd4d987e653edc0d13af6a6/companions/records/paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/e7e998e77b0b90da4cd4d987e653edc0d13af6a6/companions/records/paper/SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Complete kit](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/e7e998e77b0b90da4cd4d987e653edc0d13af6a6/companions/records/paper/SpaceWx-Bench-KDD.zip) · [Example](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/e7e998e77b0b90da4cd4d987e653edc0d13af6a6/companions/records/paper/SpaceWx-Bench-Example.zip) · [Article code](https://github.com/ZubinZhou/SpaceWx-Bench/tree/6ccf516752c68b017cf841f3d9b0023dc519816d/reproduce/records/paper) · [Data directory](https://github.com/ZubinZhou/SpaceWx-Bench/tree/e7e998e77b0b90da4cd4d987e653edc0d13af6a6/companions/records/paper) · [Use the kit](README.md)

## Pin the files

The article and paper checks use main revision `6ccf516752c68b017cf841f3d9b0023dc519816d`. The six-task archive and the 49-file numerical study have independent receipts. All byte counts and digests below refer to downloads, before extraction.

| File | Bytes | SHA-256 |
|---|---:|---|
| `SpaceWx-Bench-KDD-2027-preview.pdf` | 751,225 | `10eb78067ecc4f5d7c13a76f9b4068e66c7f440c908f10d7c938536c04bd3682` |
| `SpaceWx-Bench-KDD-2027-Overleaf.zip` | 296,137 | `0d4fce3b8f41278392da37a79b92754785d70b0582f57e8a09f185cc8aa0db9f` |
| `SpaceWx-Bench-KDD.zip` | 84,188,325 | `943e9a9ffc233b24418c0df87a64d71c79881d98de459e96fc78821de385d1c2` |
| `SpaceWx-Bench-Example.zip` | 29,414 | `536c426810490d6f8b7088b8a66121e77865cb8e32827af54d9fa4bf0063e997` |
| `Try.html` | 13,189 | `35a5275be604c77cdc7d689add3dd6242b7b99126d5875fc4d423a08c9bde5dc` |
| `Additions.zip` | 1,814,924 | `b2590ff30d9daa195550398d3aef5582f5e7d3baa3619ccd53adb34141c68f4b` |
| `Six-tasks.zip` | 76,235,467 | `746a70b1bce20f80b62b84c641da57ec2917f293c7d65a9de127915c9ca45ec4` |
| `SpaceWx-Bench-Records.zip` | 6,137,706 | `caae96368b06266abff10c6b421e4a7b508e170b20a700dbab0b82d39de03ecb` |
| `recover.py` | 3,078 | `9b9b39b759aa815b9ad944531c93fc32b91cbba67961259b15553b85b6975391` |

## Recover without the combined ZIP

From this directory in a main checkout, or with [recover.py](recover.py) alone, run

```sh
python -IBS recover.py SpaceWx-Bench-KDD.zip
```

The program retrieves exactly three pinned files over HTTPS, checks their sizes and SHA-256 and builds the original byte sequence. It requires CPython 3.11 with no additional packages. Use an unused destination. With verified local copies of all three components, run offline instead

```sh
python -IBS recover.py restored.zip --six Six-tasks.zip --study SpaceWx-Bench-Records.zip --additions Additions.zip
```

| Component | Source |
|---|---|
| [Six-tasks.zip](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/paper/SpaceWx-Bench-KDD.zip) | Entire previous six-task history kit. Rename only the outer file. [Recovery from its own original inputs](../../transfer/history/RELEASE-HISTORY-20261216.md) |
| [SpaceWx-Bench-Records.zip](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/96a8e81bdc0a6ae4d51ddf6e6b40171264c2cac8/companions/records/SpaceWx-Bench-Records.zip) | [Study code](https://github.com/ZubinZhou/SpaceWx-Bench/tree/21159710f512b132b28ae9afe82403bb41a7e540/experiments/records) and [numerical inputs](https://github.com/ZubinZhou/SpaceWx-Bench/tree/96a8e81bdc0a6ae4d51ddf6e6b40171264c2cac8/companions/records/study). The first source revision is `21159710f512b132b28ae9afe82403bb41a7e540`. |
| [Additions.zip](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/e7e998e77b0b90da4cd4d987e653edc0d13af6a6/companions/records/paper/Additions.zip) | All remaining root members of the current kit, including its PDF, editable source and [manifest](MANIFEST.json). Only use with the two components above. |

These copies preserve a particular study and its replays. They cannot restore unarchived versions from a provider, prove receipt by a subscriber or substitute for a future holdout.

The [anonymous readback and replay](receipts/download-and-replay.json) checks the three retrievals, the direct download and a fresh isolated run. It includes eight negative tests on recovery. These are project checks on new environments, not community validation.

## Compare a run

Extract the full kit to a short path. Run commands inside it. Each output directory must be new. Compare the SHA-256 of its `complete.json` with the appropriate entry. Machine-specific information goes in `machine.json` separately. [Full environment and checks](cold-start.json) · [Claim groups](receipts/replay-claim-groups.json) · [Clock and data limits](../../../experiments/records/RIGHTS.md)

| Command | SHA-256 of `complete.json` |
|---|---|
| `python -IBS check.py demo --mode quick` | `012a2438b2781f85a1e02169b4f06768499ad7b5697272a9136f5e731c103b9e` |
| `python -IBS check.py out` | `4575f7d7c556bf370a049a3f2ccbdb0259be7b1bdddddca0a596a549ecab6229` |
| `python -IB check.py rerun --mode replay` | `774c10ac2727c208479752ffd0d77a96f7eaa9c432ab93a5bb967d7f95f31e0c` |

Only the last run needs NumPy and threadpoolctl. Install the exact wheels via `python -m pip install --only-binary=:all: --require-hashes -r requirements.txt` in a clean environment. On Linux with system IANA data append `--zoneinfo` to the replay for a further calendar check. The rapid example only checks supplied neighboring solar sets. The numerical run also checks optimality, the group-deletion SQL calculation and the complete sparse archive experiment. The [table map](EVIDENCE.md) explains what each mode reuses.

**What remains conditional.** Logged issue, publication and archive clocks have different meanings. Temporary recovery and permanent exclusion are hypothetical. The 146 dates in the capped comparison are adverse for the permanent rule. The individual 2023 and pooled 5% comparisons do not reverse, and selecting for worst case can lose to a fixed midpoint. All estimates use historical data. The [chronology](../../../experiments/records/README.md#what-was-fixed-when) separates the GB design from later diagnostics. The [D2 refit guide](../../COVERAGE.md) documents raw version constraints.

Contains BMRS data © Elexon Limited copyright and database right 2026. [BMRS licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/). Retain the credit and link, including in adaptations, and require the same attribution and onward requirement in further sublicences. SpaceWx-Bench, scientific use. SIDC, RWC Belgium, Royal Observatory of Belgium, [archive](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/), [catalog](https://vo-tap.oma.be/tableinfo/sidc_f107_forecast.epn_core). Preserve source notices in both components.

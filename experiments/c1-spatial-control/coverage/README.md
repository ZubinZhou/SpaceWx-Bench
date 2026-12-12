# Forecast issuance and target availability

Each of the 26 rows in [the denominator table](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/blob/3236245f4a8993cec14ebafa350dd997f4122d08/companions/c1-spatial-control/coverage/denominators.csv) describes a registered method and task. All rates are proportions of the eligible issue-time roster. The time key includes both the issue and verifying UTC time.

| Column | Definition |
|---|---|
| eligible | Number of unique issue times in the public C1 or C2 roster, or the C5 input-eligible target-mission roster |
| issued | Eligible issues with a finite submitted prediction |
| truth_available | Eligible issues with a finite observed target |
| matched | Eligible issues with an observed target and finite predictions from both the method and its reference |
| issued_rate, truth_available_rate, matched_rate | The corresponding count divided by eligible |

C1 and C2 use a public roster curated for available verification. Surya covers 346 of 491 C1 and 6,058 of 8,055 C2 origins. For C5 all 443 Solar Orbiter and 268 PSP origins receive forecasts. Verification is possible for 381 and 224 respectively. The 106 remaining forecasts have unknown errors.

## Regenerate from public inputs

Run the [v1.1.0 online replay](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/blob/v1.1.0/online/README.md). KIT is the extracted core benchmark directory containing origins/. REPLAY is the completed run directory containing main.json, examples/, r2/ and c5/. Use a Python interpreter with NumPy installed, such as the Python 3.9 environment from the replay. Choose a new output file.

    python -B denominators.py --kit KIT --replay REPLAY --out rebuilt-denominators.csv

The script checks every count against the registered scorer, then verifies the CSV SHA-256. The accepted digest is 6779fb5bef833f3ddf57a71226e58ca60dbd5e669eaa75fe116981f93524d79c. Each reference supplies a forecast for all eligible issues. Error estimates and their intervals remain in [the registered results](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/blob/v1.1.0/online/main.csv).

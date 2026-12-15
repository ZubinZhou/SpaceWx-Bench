# Optional D6 participant for the unquoted integer schedule exported by this edition.
# Example: LC_ALL=C awk -v method=capped -f forecast.awk menu.csv > submission.csv
# This process reads only the exported menu. The Python scorer runs separately.
BEGIN {
    FS = OFS = ","
    if (method == "") method = "capped"
    if (method != "capped" && method != "midpoint" && method != "reference") exit 2
}
{
    sub(/\r$/, "")
    if (NF != 8 || index($0, "\"")) exit 2
}
NR == 1 {
    if ($0 != "decision_utc,target_utc,lead,document,eligible_utc,observation,forecast,backup") exit 2
    print $0, "estimate"
    next
}
{
    if ($8 !~ /^[0-9]+$/ || $1 >= $2 || ($3 != 21 && $3 != 45 && $3 != 69)) exit 2
    if ($4 == "") {
        if ($5 != "" || $6 != "" || $7 != "") exit 2
        print $0, $8
        next
    }
    if ($5 == "" || $5 > $1 || $6 !~ /^[0-9]+$/ || $7 !~ /^[0-9]+$/) exit 2
    # Twice the estimate stays integral. No look-ahead or cross-row state.
    plus = $7 - $6
    if (method == "reference") plus = 0
    if (method == "capped" && plus > 3) plus = 3
    if (method == "capped" && plus < -3) plus = -3
    doubled = 2 * $6 + plus
    print $0, int(doubled / 2) ((doubled % 2) ? ".5" : "")
}
END {
    if (NR < 2) exit 2
}

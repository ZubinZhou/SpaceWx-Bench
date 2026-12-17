// Exhaust all masks with at most two intervals, including the empty mask.
// Usage: exact INPUT.bin > OUTPUT.csv. Little endian int64, C++17.
#include "scan.hpp"
struct Row {
    Record win, regret, worst, lo, up, clear_lo, clear_up;
    L wins = 0, tied = 0, gt01 = 0, gt10 = 0, gt25 = 0, worse = 0, better = 0;
};
struct Board {
    L n = 0;
    Row rows[MAX];
    void offer(const L *v, int m, Mask mask, L den, int nominal, const L *cost) {
        ++n;
        L best = v[0], next = v[1];
        int first = 0;
        if (next < best) {
            std::swap(best, next);
            first = 1;
        }
        for (int i = 2; i < m; i++) {
            if (v[i] < best) {
                next = best;
                best = v[i];
                first = i;
            } else
                next = std::min(next, v[i]);
        }
        for (int i = 0; i < m; i++) {
            Row &r = rows[i];
            r.win.put((i == first ? next : best) - v[i], mask);
            r.regret.put(v[i] - best, mask);
            r.worst.put(v[i], mask);
        }
        if (best == next) {
            for (int i = 0; i < m; i++)
                rows[i].tied += (v[i] == best);
            return;
        }
        Row &r = rows[first];
        r.wins++;
        if (den) {
            const L gap = next - best;
            r.gt01 += gap > den / 100;
            r.gt10 += gap > den / 10;
            r.gt25 += gap > den / 4;
            if (cost && first != nominal) {
                L delta = cost[first] - cost[nominal];
                r.up.put(delta, mask);
                r.lo.put(-delta, mask);
                r.better += delta < 0;
                r.worse += delta > 0;
                if (gap > den / 10) {
                    r.clear_up.put(delta, mask);
                    r.clear_lo.put(-delta, mask);
                }
            }
        }
    }
    void dump(const char *scope, const char *score, int k, int m) const {
        if (!n)
            return;
        for (int s = 0; s < m; s++) {
            const auto &r = rows[s];
            std::cout << scope << ',' << score << ',' << k << ',' << s << ',' << n << ',' << r.wins
                      << ',' << r.tied << ',' << r.gt01 << ',' << r.gt10 << ',' << r.gt25 << ','
                      << r.better << ',' << r.worse;
            for (const Record *z :
                 {&r.win, &r.regret, &r.worst, &r.lo, &r.up, &r.clear_lo, &r.clear_up}) {
                if (z->v == empty) {
                    std::cout << ",,";
                    continue;
                }
                std::cout << ',' << z->v << ',' << z->x.i << ' ' << z->x.a << ' ' << z->x.j << ' '
                          << z->x.b;
            }
            std::cout << '\n';
        }
    }
};
int main(int argc, char **argv) {
    if (argc != 2)
        return 2;
    std::ifstream in(argv[1], std::ios::binary);
    const Program run(in);
    const auto &base = run.base;
    const int cap = run.cap, m = run.m;
    const L den = run.den;
    const bool alert = run.alert;
    std::vector<Board> b(cap + 1), a(cap + 1);
    Board eligible, one;
    int nominal = int(std::min_element(base.b.begin(), base.b.begin() + m) - base.b.begin());
    auto add = [&](const State &z, Mask p, bool strict, bool single) {
        int k = p.a + p.b;
        // Only masks violating the strict rule enter 'extra'. Add them back for eligible order.
        if (!strict) {
            eligible.offer(z.b.data(), m, p, den, nominal, nullptr);
            return;
        }
        b[k].offer(z.b.data(), m, p, den, nominal, alert ? z.a.data() : nullptr);
        if (single)
            one.offer(z.b.data(), m, p, den, nominal, nullptr);
        if (alert)
            a[k].offer(z.a.data(), m, p, 0, 0, nullptr);
    };
    run.enumerate(add);
    std::cout << "scope,score,k,model,total,wins,tied,gt01,gt10,gt25,cheaper,dearer";
    for (auto key : {"margin", "regret", "worst", "minus_low", "high", "minus_low10", "high10"})
        std::cout << ',' << key << ',' << key << "_id";
    std::cout << '\n';
    for (int i = 0; i <= cap; i++) {
        b[i].dump("strict", "brier", i, m);
        if (alert)
            a[i].dump("strict", "cost3", i, m);
    }
    eligible.dump("extra", "brier", -1, m);
    one.dump("single", "brier", -1, m);
}

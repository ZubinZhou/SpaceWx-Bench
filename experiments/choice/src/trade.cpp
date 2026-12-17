// Joint decisions on every admissible list. All ties favor agreement.
#include "scan.hpp"
struct Trade {
    L zero = 0;
    Record high, minus_low;
    void offer(L delta, Mask p) {
        zero += delta == 0;
        high.put(delta, p);
        minus_low.put(-delta, p);
    }
    void write(const char *metric, int j) const {
        auto at = [](Mask m) { std::cout << ',' << m.i << ' ' << m.a << ' ' << m.j << ' ' << m.b; };
        std::cout << metric << ',' << j << ',' << zero << ',' << -minus_low.v;
        at(minus_low.x);
        std::cout << ',' << high.v;
        at(high.x);
        std::cout << '\n';
    }
};
int main(int argc, char **argv) {
    if (argc != 2)
        return 2;
    std::ifstream in(argv[1], std::ios::binary);
    const Program run(in);
    if (!run.alert)
        return 3;
    L total = 0;
    int m = run.m;
    const L tol[] = {0, run.den / 100, run.den / 10, run.den / 4, run.den / 2};
    Trade joint[5], reverse, alert[MAX], cost[MAX], brier[MAX];
    Record pair[MAX][MAX];
    run.enumerate([&](const State &z, Mask p, bool strict, bool) {
        if (!strict)
            return;
        total++;
        L a = *std::min_element(z.a.begin(), z.a.begin() + m);
        L b = *std::min_element(z.b.begin(), z.b.begin() + m);
        L low_b = std::numeric_limits<L>::max();
        L low_a[5];
        std::fill(low_a, low_a + 5, std::numeric_limits<L>::max());
        for (int j = 0; j < m; j++) {
            L x = z.b[j] - b, y = z.a[j] - a;
            alert[j].offer(y, p);
            cost[j].offer(z.a[j], p);
            brier[j].offer(x, p);
            if (!y)
                low_b = std::min(low_b, x);
            for (int t = 0; t < 5; t++)
                if (x <= tol[t])
                    low_a[t] = std::min(low_a[t], y);
            for (int k = 0; k < m; k++)
                if (k != j)
                    pair[j][k].put(z.b[k] - z.b[j], p);
        }
        reverse.offer(low_b, p);
        for (int t = 0; t < 5; t++)
            joint[t].offer(low_a[t], p);
    });
    std::cout << "metric,id,zero,min,min_id,max,max_id\n";
    for (int i = 0; i < 5; i++)
        joint[i].write("joint", i);
    reverse.write("reverse", 0);
    for (int j = 0; j < m; j++) {
        alert[j].write("alert", j);
        cost[j].write("cost", j);
        brier[j].write("brier", j);
        for (int k = 0; k < m; k++)
            if (k != j) {
                auto &z = pair[j][k];
                Mask q = z.x;
                std::cout << "pair," << 10 * j + k << ",,,," << z.v << ',' << q.i << ' ' << q.a
                          << ' ' << q.j << ' ' << q.b << '\n';
            }
    }
    std::cout << "total,0," << total << ",,,,\n";
}

// Is a Brier leader worse on all three alert counts? No cost weights are needed.
#include "scan.hpp"
struct Loss {
    L b[MAX]{}, m[MAX]{}, f[MAX]{}, h[MAX]{};
    void read(std::ifstream &in, int n, bool alert) {
        if (!alert)
            throw std::runtime_error("Need event metrics");
        for (auto a : {b, m, f, h})
            for (int i = 0; i < n; i++)
                a[i] = number(in);
    }
    Loss add(const Loss &v, int n, bool) const {
        Loss z;
        for (int i = 0; i < n; i++) {
            z.b[i] = b[i] + v.b[i];
            z.m[i] = m[i] + v.m[i];
            z.f[i] = f[i] + v.f[i];
            z.h[i] = h[i] + v.h[i];
        }
        return z;
    }
    bool dominates(int i, int j) const {
        return m[i] <= m[j] && f[i] <= f[j] && h[i] <= h[j] &&
               (m[i] < m[j] || f[i] < f[j] || h[i] < h[j]);
    }
};
struct Summary {
    L count = 0, tie = 0, dominated = 0, prior = 0, improved = 0, equal = 0;
    Record gap, extra, save, extra_f, save_f, extra_h, save_h, strict, prior_gap;
    L harmed = 0, helped = 0;
    Record harm;
    void offer(const Loss &z, Mask p, int best, int old, int n, L margin, L base_misses) {
        count++;
        if (!margin) {
            tie++;
            return;
        }
        L change = z.m[old] - base_misses;
        harmed += change > 0;
        helped += change < 0;
        harm.put(change, p);
        bool weak = false, all = false;
        for (int j = 0; j < n; j++) {
            weak |= z.dominates(j, best);
            all |= z.m[j] < z.m[best] && z.f[j] < z.f[best] && z.h[j] < z.h[best];
        }
        if (weak) {
            dominated++;
            gap.put(margin, p);
        }
        if (all)
            strict.put(margin, p);
        if (z.dominates(old, best)) {
            prior++;
            prior_gap.put(margin, p);
        }
        improved += z.dominates(best, old);
        equal += z.m[old] == z.m[best] && z.f[old] == z.f[best] && z.h[old] == z.h[best];
        extra.put(z.m[best] - z.m[old], p);
        save.put(z.m[old] - z.m[best], p);
        extra_f.put(z.f[best] - z.f[old], p);
        save_f.put(z.f[old] - z.f[best], p);
        extra_h.put(3 * (z.h[best] - z.h[old]), p);
        save_h.put(3 * (z.h[old] - z.h[best]), p);
    }
    void write(int model) const {
        if (!count)
            return;
        std::cout << model << ',' << count << ',' << tie << ',' << dominated << ',' << prior << ','
                  << improved << ',' << equal << ',' << harmed << ',' << helped;
        for (auto v :
             {gap, strict, prior_gap, extra, save, extra_f, save_f, extra_h, save_h, harm}) {
            if (v.v == empty) {
                std::cout << ",,";
                continue;
            }
            std::cout << ',' << v.v << ',' << v.x.i << ' ' << v.x.a << ' ' << v.x.j << ' ' << v.x.b;
        }
        std::cout << '\n';
    }
};
int main(int argc, char **argv) {
    if (argc != 2)
        return 2;
    std::ifstream in(argv[1], std::ios::binary);
    const ProgramFor<Loss> task(in);
    Summary total, switched, by[MAX];
    int n = task.m;
    int old = int(std::min_element(task.base.b, task.base.b + n) - task.base.b);
    task.enumerate([&](const Loss &z, Mask p, bool ok, bool) {
        if (!ok)
            return;
        int best = int(std::min_element(z.b, z.b + n) - z.b);
        L margin = std::numeric_limits<L>::max();
        for (int j = 0; j < n; j++)
            if (j != best)
                margin = std::min(margin, z.b[j] - z.b[best]);
        total.offer(z, p, best, old, n, margin, task.base.m[old]);
        if (margin) {
            by[best].offer(z, p, best, old, n, margin, task.base.m[old]);
            if (best != old)
                switched.offer(z, p, best, old, n, margin, task.base.m[old]);
        }
    });
    std::cout << "model,lists,tied,dominated,old_better,new_better,identical,old_harmed,old_helped";
    for (auto key : {"gap", "strict_gap", "old_gap", "more_miss", "fewer_miss", "more_false",
                     "fewer_false", "more_h", "fewer_h", "old_miss_delta"})
        std::cout << ',' << key << ',' << key << "_id";
    std::cout << '\n';
    total.write(-1);
    switched.write(-2);
    for (int j = 0; j < n; j++)
        by[j].write(j);
}

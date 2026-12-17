// All probabilities and cutoffs are frozen before this program runs.
// 0..9 integer Brier deltas (tested service first); 10..12 false changes;
// 13..36 net losses; 37..39 false additions; 40 common group mask.
constexpr int WIDTH = 41;
#include "calendar.hpp"
#include <chrono>
#include <tuple>

static Example witness(const Run &a, const Run &b, const Row &x) {
    return {a.start, a.end, b.start, b.end, x};
}

struct Best {
    I count = 0, value = 0;
    Example example{};
    void update(I v, const Example &s) {
        if (!count || v > value) {
            count = 1;
            value = v;
            example = s;
        } else if (v == value) {
            ++count;
            if (s.size() < example.size())
                example = s;
        }
    }
};

struct ByScore {
    Best best;
    I least = 0, most = 0, feasible = 0;
    void update(const Example &s) {
        const auto &x = s.x;
        ++feasible;
        if (!best.count || x[0] > best.value)
            least = most = x[13];
        best.update(x[0], s);
        if (x[0] == best.value) {
            least = std::min(least, x[13]);
            most = std::max(most, x[13]);
        }
    }
};

struct Edge {
    int i, j;
    I margin;
};
struct Calendar {
    int n, cap, runs, match;
    std::vector<int> gap;
    std::vector<Table> tab;
    std::vector<Edge> edges;
    Calendar() {
        std::ifstream f("panel.txt");
        int m, g;
        if (!(f >> n >> cap >> m >> g >> runs >> match) || n < 1 || cap < 1 || cap > n ||
            (runs != 1 && runs != 2) || match > cap || m < 0 || g < 0)
            throw std::runtime_error("invalid schedule");
        gap.resize(n + 1);
        for (int i = 0, t; i < g; ++i) {
            f >> t;
            gap.at(t) = 1;
        }
        edges.resize(m);
        for (auto &e : edges) {
            f >> e.i >> e.j >> e.margin;
            if (e.i < 0 || e.i >= WIDTH || e.j < 0 || e.j >= WIDTH || e.margin < 0)
                throw std::runtime_error("invalid ranking");
        }
        tab.resize(n + 4);
        if (!f || !std::ifstream("terms.bin", std::ios::binary)
                       .read(reinterpret_cast<char *>(tab.data()), n * sizeof(Table)))
            throw std::runtime_error("incomplete table");
    }
    bool rank(const Row &x) const {
        for (const auto &e : edges) {
            I diff = e.margin + x[e.j] - x[e.i];
            // Preserve ties as ties, including an entrant identical to a reference.
            if (e.margin ? diff <= 0 : diff != 0)
                return false;
        }
        return true;
    }
};

void emit(const std::string &name, const Example &s) {
    std::cout << "case " << name << ' ' << s.a << ' ' << s.b << ' ' << s.c << ' ' << s.d;
    for (I v : s.x)
        std::cout << ' ' << v;
    std::cout << '\n';
}

// For fixed file counts compare two methods with identical rank/false tests.
// Score sorting never sees event labels beyond the loss and feasibility keys.
// The timed screen evaluates the primary warning objective only on its prefix.
struct Candidate {
    I score;
    int a, b, c, d;
};
void screen(const Calendar &p) {
    using Clock = std::chrono::steady_clock;
    auto us = [](auto a, auto b) {
        return std::chrono::duration_cast<std::chrono::microseconds>(b - a).count();
    };
    I tried = 0, feasible = 0, exact = -100000, exact_count = 0;
    auto t0 = Clock::now();
    enumerate(
        p.n, p.match, p.runs, p.gap, p.tab,
        [&](const Run &a, const Run &b) {
            ++tried;
            Row x;
            combine(x, a, b, p.tab, 0, 11);
            if (x[10] || !p.rank(x))
                return;
            ++feasible;
            combine(x, a, b, p.tab, 13, 14);
            if (x[13] > exact) {
                exact = x[13];
                exact_count = 0;
            }
            exact_count += (x[13] == exact);
        },
        p.match);
    auto t1 = Clock::now();
    std::vector<Candidate> pool;
    enumerate(
        p.n, p.match, p.runs, p.gap, p.tab,
        [&](const Run &a, const Run &b) {
            Row x;
            combine(x, a, b, p.tab, 0, 11);
            if (!x[10] && p.rank(x))
                pool.push_back({x[0], a.start, a.end, b.start, b.end});
        },
        p.match);
    if (I(pool.size()) != feasible)
        throw std::runtime_error("different populations");
    auto t2 = Clock::now();
    auto ordering = [](const Candidate &x, const Candidate &y) {
        if (x.score != y.score)
            return x.score > y.score;
        return std::tie(x.a, x.b, x.c, x.d) < std::tie(y.a, y.b, y.c, y.d);
    };
    auto loss = [&](const Candidate &z) {
        I v = 0;
        Run a{z.a, z.b}, b{z.c, z.d};
        for (int t = a.start; t <= a.end + 4; ++t)
            v += p.tab[t][a.mask(t) | b.mask(t)][13];
        if (b.length())
            for (int t = std::max(b.start, a.end + 5); t <= b.end + 4; ++t)
                v += p.tab[t][b.mask(t)][13];
        return v;
    };
    std::cout << "pool " << p.match << ' ' << tried << ' ' << feasible;
    if (!feasible) {
        std::cout << '\n';
        return;
    }
    std::cout << ' ' << exact << ' ' << exact_count << '\n';
    const I limits[] = {1, 10, 100, 1000, (feasible + 99) / 100};
    auto partial = pool;
    for (I k : limits) {
        I best = -100000;
        // Restoring the input for each budget is outside the measured interval.
        partial = pool;
        auto begin = Clock::now();
        if (k < feasible)
            std::nth_element(partial.begin(), partial.begin() + k, partial.end(), ordering);
        for (I t = 0; t < std::min(k, feasible); ++t)
            best = std::max(best, loss(partial[t]));
        auto end = Clock::now();
        std::cout << "probe " << std::min(k, feasible) << ' ' << best << ' ' << us(t0, t1) << ' '
                  << us(t1, t2) + us(begin, end) << '\n';
    }
    std::sort(pool.begin(), pool.end(), ordering);
    I rank = 0, count = 0, first = 0, best = -100000;
    for (const auto &z : pool) {
        I v = loss(z);
        best = std::max(best, v);
        ++rank;
        if (v == exact) {
            ++count;
            if (!first)
                first = rank;
        }
    }
    if (count != exact_count || best != exact)
        throw std::runtime_error("screen verification");
    I tied = 0;
    for (const auto &z : pool)
        tied += z.score == pool[first - 1].score;
    std::cout << "first " << first << ' ' << tied << '\n';
}

#include "paired.hpp"

int main(int argc, char **argv) {
    Calendar p;
    if (argc > 1 && std::string(argv[1]) == "paired") {
        paired(p);
        return 0;
    }
    if (argc > 1) {
        screen(p);
        return 0;
    }
    I total = 0, ranked = 0, same = 0, noadd = 0, robust = 0, two_shared = 0;
    std::array<Best, 6> fixed{}, relaxed{}, minimum{};
    std::array<I, 6> two{}, nonew_two{};
    std::array<I, 10> curve{};
    ByScore score;
    std::vector<ByScore> by_size(p.cap + 1);
    std::vector<Best> losses(p.cap + 1);
    Best shortest, shared;
    std::map<I, I> groups;
    enumerate(p.n, p.cap, p.runs, p.gap, p.tab, [&](const Run &a, const Run &b) {
        ++total;
        Row x;
        combine(x, a, b, p.tab, 0, 10);
        if (!p.rank(x))
            return;
        ++ranked;
        combine(x, a, b, p.tab, 10, WIDTH);
        I f = x[10], joint = *std::min_element(x.begin() + 13, x.begin() + 17);
        I all = *std::min_element(x.begin() + 13, x.begin() + 37);
        auto s = witness(a, b, x);
        for (int k = 0; k < 6; ++k) {
            I v = k < 4 ? x[13 + k] : (k == 4 ? joint : all);
            I change = k == 5 ? std::max({x[10], x[11], x[12]}) : f;
            bool clean = k == 5 ? !(x[37] || x[38] || x[39]) : !x[37];
            if (!change) {
                fixed[k].update(v, s);
                two[k] += (v >= 2);
            }
            if (clean) {
                relaxed[k].update(v, s);
                nonew_two[k] += (v >= 2);
            }
            if (v >= 2)
                minimum[k].update(-change, s);
        }
        auto &point = curve[std::min<I>(9, f)];
        point = std::max(point, joint);
        if (!f) {
            ++same;
            score.update(s);
            by_size[s.size()].update(s);
            losses[s.size()].update(x[13], s);
            if (x[13] >= 2)
                shortest.update(-s.size(), s);
        }
        noadd += !x[37];
        if (all < 2 || x[37] || x[38] || x[39])
            return;
        ++robust;
        ++groups[x[40]];
        if (x[40] && (x[40] & (x[40] - 1))) {
            ++two_shared;
            shared.update(-s.size(), s);
        }
    });
    std::cout << "counts " << total << ' ' << ranked << ' ' << same << ' ' << noadd << ' ' << robust
              << ' ' << two_shared << '\n';
    for (const auto &[mask, num] : groups)
        std::cout << "group " << mask << ' ' << num << '\n';
    std::cout << "curve";
    for (int i = 0; i < 10; i++) {
        if (i)
            curve[i] = std::max(curve[i], curve[i - 1]);
        std::cout << ' ' << curve[i];
    }
    std::cout << '\n';
    for (int k = 0; k < 6; k++) {
        auto id = std::to_string(k);
        std::cout << "bound " << k << ' ' << fixed[k].value << ' ' << fixed[k].count << ' '
                  << two[k] << ' ' << relaxed[k].value << ' ' << relaxed[k].count << ' '
                  << nonew_two[k] << ' ' << (minimum[k].count ? -minimum[k].value : -1) << '\n';
        emit("fixed_" + id, fixed[k].example);
        emit("no_new_" + id, relaxed[k].example);
        if (minimum[k].count)
            emit("min_change_" + id, minimum[k].example);
    }
    std::cout << "score " << score.best.count << ' ' << score.least << ' ' << score.most << '\n';
    emit("score", score.best.example);
    if (shortest.count) {
        emit("shortest", shortest.example);
        emit("same_size_score", by_size[shortest.example.size()].best.example);
    }
    if (shared.count)
        emit("shared", shared.example);
    for (int k = 0; k <= p.cap; k++)
        if (by_size[k].feasible) {
            const auto &v = by_size[k];
            std::cout << "length " << k << ' ' << v.feasible << ' ' << losses[k].value << ' '
                      << v.best.value << ' ' << v.best.count << ' ' << v.least << ' ' << v.most
                      << '\n';
        }
}

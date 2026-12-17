#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <map>
#include <stdexcept>
#include <utility>
#include <vector>

using I = std::int64_t;
#include <string>

// Both programs enumerate the same calendar. Define WIDTH before including.
using Row = std::array<I, WIDTH>;
using Table = std::array<Row, 32>;
struct Run {
    int start = 0, end = -1; // inclusive, empty by default
    Row delta{};
    int length() const { return end - start + 1; }
    int mask(int anchor) const {
        int lo = std::max(0, anchor - end), hi = std::min(4, anchor - start);
        return hi < lo ? 0 : (2 << hi) - (1 << lo);
    }
};

struct Example {
    int a, b, c, d;
    Row x;
    int size() const { return b - a + d - c + 2; }
};

inline void combine(Row &x, const Run &left, const Run &right, const std::vector<Table> &tab,
                    int begin, int end) {
    for (int i = begin; i < end; ++i)
        x[i] = left.delta[i] + right.delta[i];
    if (!right.length())
        return;
    // Replace both separate increments by the joint increment
    // wherever a single five-file window could see both runs.
    for (int t = right.start; t <= left.end + 4; ++t) {
        int s = left.mask(t), r = right.mask(t);
        for (int i = begin; i < end; ++i)
            x[i] += tab[t][s | r][i] - tab[t][s][i] - tab[t][r][i];
    }
}

template <class Visitor>
void enumerate(int n, int cap, int runs, const std::vector<int> &gap, const std::vector<Table> &tab,
               Visitor consider, int exact = -1) {
    std::vector<std::vector<Run>> from(n);
    Run empty;
    if (exact < 1)
        consider(empty, empty);
    for (int i = 0; i < n; ++i) {
        for (int j = i; j < std::min(n, i + cap) && (j == i || !gap[j]); ++j) {
            Run r{i, j};
            for (int t = i; t <= j + 4; ++t) {
                const Row &v = tab[t][r.mask(t)];
                for (int k = 0; k < WIDTH; ++k)
                    r.delta[k] += v[k];
            }
            from[i].push_back(r);
            if (exact < 0 || r.length() == exact)
                consider(r, empty);
        }
    }
    if (runs == 1)
        return;
    for (const auto &starts : from)
        for (const Run &a : starts) {
            // Adjacent indices are two runs only if a clock gap separates them.
            for (int i = a.end + 2 - gap[a.end + 1]; i < n; ++i) {
                if (exact >= 0) {
                    int need = exact - a.length();
                    if (need > 0 && need <= int(from[i].size()))
                        consider(a, from[i][need - 1]);
                } else {
                    for (const Run &b : from[i]) {
                        if (a.length() + b.length() > cap)
                            break;
                        consider(a, b);
                    }
                }
            }
        }
}

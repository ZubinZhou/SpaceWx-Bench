#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>
using L = std::int64_t;
constexpr int MAX = 8;
constexpr L empty = std::numeric_limits<L>::lowest();
struct Mask {
    int i = 0, a = 0, j = 0, b = 0;
};
struct Record {
    L v = empty;
    Mask x;
    void put(L val, Mask p) {
        if (val > v) {
            v = val;
            x = p;
        }
    }
};
L number(std::ifstream &in);
struct State {
    std::array<L, MAX> b{}, a{};
    void read(std::ifstream &in, int m, bool alert) {
        for (int i = 0; i < m; i++)
            b[i] = number(in);
        if (alert) {
            for (int i = 0; i < m; i++)
                a[i] = 3 * number(in);
            for (int i = 0; i < m; i++)
                a[i] += number(in);
            for (int i = 0; i < m; i++)
                number(in);
        }
    }
    State add(const State &z, int m, bool alert) const {
        State r;
        for (int s = 0; s < m; s++)
            r.b[s] = b[s] + z.b[s];
        if (alert)
            for (int s = 0; s < m; s++)
                r.a[s] = a[s] + z.a[s];
        return r;
    }
};
L number(std::ifstream &in) {
    L x;
    if (!in.read(reinterpret_cast<char *>(&x), 8))
        throw std::runtime_error("Truncated input");
    return x;
}

// Suffix table indexed by the previous W deletion bits. A cut affects
// the number of runs, never the propagation of missing forecast inputs.
template <class Vector> struct ProgramFor {
    int n, cap, size, m;
    L den;
    bool alert;
    std::vector<int> cuts;
    Vector base;
    std::vector<Vector> table;
    explicit ProgramFor(std::ifstream &in) {
        const L n_ = number(in), cap_ = number(in), size_ = number(in), m_ = number(in),
                r = number(in), den_ = number(in);
        if (n_ < 2 || n_ > 10000 || cap_ > n_ || cap_ < 0 || size_ < 1 || size_ > 4096 ||
            (size_ & (size_ - 1)) || m_ < 2 || m_ > MAX || (r != 1 && r != 4) || den_ <= 0 ||
            n_ * size_ > 4000000)
            throw std::runtime_error("Bad dimensions");
        den = den_;
        n = int(n_);
        cap = int(cap_);
        size = int(size_);
        m = int(m_);
        alert = r == 4;
        cuts.resize(n + 1);
        for (int i = 0; i < n; i++) {
            L z = number(in);
            if (z != 0 && z != 1)
                throw std::runtime_error("Bad cuts");
            cuts[i + 1] = cuts[i] + int(z);
        }
        base.read(in, m, alert);
        table.resize(n * size);
        for (auto &w : table)
            w.read(in, m, alert);
        if (in.peek() != std::char_traits<char>::eof())
            throw std::runtime_error("Trailing data");
    }
    template <class F> void enumerate(F add) const {
        add(base, {}, true, true);
        for (int i = 0; i < n; i++) {
            Vector left = base;
            int suffix = 0;
            for (int u = 1; u <= cap && i + u <= n; u++) {
                left = left.add(table[(i + u - 1) * size + suffix], m, alert);
                suffix = ((suffix << 1) | 1) & (size - 1);
                int breaks = cuts[i + u] - cuts[i + 1];
                add(left, {i, u, 0, 0}, breaks <= 1, breaks == 0);
                if (u == cap)
                    continue;
                for (int j = i + u + 1; j < n; j++) {
                    const int gap = j - i - u;
                    int bits = gap >= 12 ? 0 : (suffix << gap) & (size - 1);
                    Vector both = left;
                    const int end = std::min(cap - u, n - j);
                    for (int v = 1; v <= end; v++) {
                        both = both.add(table[(j + v - 1) * size + bits], m, alert);
                        bits = ((bits << 1) | 1) & (size - 1);
                        add(both, {i, u, j, v}, breaks == 0 && cuts[j + v] == cuts[j + 1], false);
                    }
                }
            }
        }
    }
};
using Program = ProgramFor<State>;

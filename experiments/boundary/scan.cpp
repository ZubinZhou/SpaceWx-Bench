#include <string>
// Exhaust the clock-contiguous one- and two-run lists on a fixed Kp panel.
// See build.py for the table encoding. All comparisons use integer scores.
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
using Row = std::array<I, 40>;
using Table = std::array<Row, 32>;

struct Run {
    int start = 0, end = -1;  // inclusive, empty by default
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

int main() {
    std::ifstream spec("panel.txt");
    int n, cap, matched_size, n_edges, n_gaps;
    if (!(spec >> n >> cap >> matched_size >> n_edges >> n_gaps) || n < 1 || cap < 1)
        throw std::runtime_error("invalid panel");
    std::array<I, 9> base;
    for (auto &v : base) spec >> v;
    std::vector<int> gap(n + 1);
    for (int i = 0, t; i < n_gaps; ++i) { spec >> t; gap.at(t) = 1; }
    std::vector<std::pair<int, int>> edges(n_edges);
    for (auto &[i, j] : edges) spec >> i >> j;
    std::vector<Table> tab(n + 4);
    if (!spec || !std::ifstream("terms.bin", std::ios::binary).read(
            reinterpret_cast<char *>(tab.data()), n * sizeof(Table)))
        throw std::runtime_error("incomplete inputs");

    I total = 0, ranked = 0, identical = 0, strict24 = 0;
    std::array<I, 5> same{}, maximum{}, minimum{};
    minimum.fill(-1);
    std::array<I, 10> curve{};  // last entry is unrestricted
    std::map<I, I> pairs;
    std::map<std::string, Example> cases;
    std::map<std::string, I> ties;
    std::map<std::string, std::vector<Example>> tied;
    auto consider = [&](const Run &left, const Run &right) {
        ++total;
        Row x;
        auto combine = [&](int begin, int end) {
            for (int i = begin; i < end; ++i) x[i] = left.delta[i] + right.delta[i];
            if (!right.length()) return;
            // Replace both separate increments by the joint increment
            // wherever a single five-file window could see both runs.
            for (int t = right.start; t <= left.end + 4; ++t) {
                int s = left.mask(t), r = right.mask(t);
                for (int i = begin; i < end; ++i)
                    x[i] += tab[t][s | r][i] - tab[t][s][i] - tab[t][r][i];
            }
        };
        combine(0, 9);
        for (auto [i, j] : edges) if (base[i] + x[i] >= base[j] + x[j]) return;
        ++ranked;
        combine(9, 40);
        I f = x[9], joint = *std::min_element(x.begin() + 12, x.begin() + 16);
        auto example = [&]() { return Example{left.start, left.end, right.start, right.end, x}; };
        for (int i = 0; i < 5; ++i) {
            I loss = i == 4 ? joint : x[12 + i];
            if (!f) maximum[i] = std::max(maximum[i], loss);
            if (loss >= 2 && (minimum[i] < 0 || f < minimum[i])) minimum[i] = f;
        }
        auto &point = curve[std::min<I>(f, 9)];
        point = std::max(point, joint);
        if (!f) {
            ++identical;
            same[0] += x[12] >= 2;
            same[3] += x[14] >= 2;
            same[4] += x[16] >= 2;
            if (x[12] >= 2 && (!cases.count("original") ||
                example().size() < cases.at("original").size())) cases["original"] = example();
            // Score-only search on exactly the same feasible family.
            auto worst = [&](const std::string &key) {
                auto last = cases.find(key);
                if (last == cases.end() || x[0] > last->second.x[0]) {
                    cases[key] = example();
                    ties[key] = 1;
                    tied[key].clear();
                } else if (x[0] == last->second.x[0]) {
                    ++ties[key];
                    tied[key].push_back(example());
                }
            };
            worst("score");
            if (left.length()+right.length() == matched_size) worst("matched");

        }
        same[1] += x[10] == 0 && x[20] >= 2;
        same[2] += x[11] == 0 && x[28] >= 2;
        if (joint < 2) return;
        auto best = cases.find("joint");
        if (best == cases.end() || std::make_pair(f, example().size()) <
            std::make_pair(best->second.x[9], best->second.size())) cases["joint"] = example();
        if (*std::min_element(x.begin() + 12, x.begin() + 36) < 2) return;
        ++strict24;
        if (x[36] || x[37] || x[38]) return;
        if (++pairs[x[39]] == 1) cases["group_" + std::to_string(x[39])] = example();
    };

    std::vector<std::vector<Run>> from(n);
    Run empty;
    consider(empty, empty);
    for (int i = 0; i < n; ++i) {
        for (int j = i; j < std::min(n, i + cap) && (j == i || !gap[j]); ++j) {
            Run r{i, j};
            for (int t = i; t <= j + 4; ++t) {
                const Row &v = tab[t][r.mask(t)];
                for (int k = 0; k < 40; ++k) r.delta[k] += v[k];
            }
            from[i].push_back(r);
            consider(r, empty);
        }
    }
    for (const auto &runs : from) for (const Run &a : runs) {
        // Adjacent indices are two runs only if a clock gap separates them.
        for (int i = a.end + 2 - gap[a.end + 1]; i < n; ++i) for (const Run &b : from[i]) {
            if (a.length() + b.length() > cap) break;
            consider(a, b);
        }
    }
    for (int i = 1; i < 10; ++i) curve[i] = std::max(curve[i], curve[i-1]);
    auto emit = [](const char *name, const auto &values) {
        std::cout << name;
        for (I x : values) std::cout << " " << x;
        std::cout << "\n";
    };
    std::cout << "counts " << total << " " << ranked << " " << identical << " "
              << strict24 << " " << ties["score"] << "\n";
    for (const auto &[key, examples] : tied) {
        int index = 1;
        for (const auto &e : examples)
            cases[key + "_" + std::to_string(++index)] = e;
    }
    emit("max_zero", maximum);
    emit("min_change", minimum);
    emit("zero_lists", same);
    emit("curve", curve);
    for (auto [mask, count] : pairs) std::cout << "group " << mask << " " << count << "\n";
    for (const auto &[name, s] : cases) {
        std::cout << "case " << name << " " << s.a << " " << s.b << " " << s.c << " " << s.d;
        for (auto v : s.x) std::cout << " " << v;
        std::cout << "\n";
    }
}

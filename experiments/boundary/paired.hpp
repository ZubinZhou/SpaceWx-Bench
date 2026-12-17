#pragma once
// Values are assembled in paired.py. Columns 1..E hold adjacent score gaps
// and column 0 is zero. Then each service has three entries: F, additions, net.
struct JointStats {
    I count = 0, all_two = 0, common_ids = 0;
    Best ids;
    Best common, affected, total, higher, lower;
    std::vector<Best> worst;
    explicit JointStats(int m) : worst(m) {}
    void add(const Example &s, int first, int offset) {
        ++count;
        I least = 100000, positive = 0, sum = 0;
        for (int j = 0; j < int(worst.size()); ++j) {
            I v = s.x[first + 3 * j + 2];
            least = std::min(v, least);
            positive += (v > 0);
            sum += v;
            worst[j].update(v, s);
        }
        all_two += least >= 2;
        I bits = s.x[first + 3 * int(worst.size())];
        int n = 0;
        while (bits > 0) {
            bits &= bits - 1;
            ++n;
        }
        common_ids += (n >= 2 && least >= 2);
        if (least >= 2)
            ids.update(n, s);
        common.update(least, s);
        affected.update(positive, s);
        total.update(sum, s);
        I diff = offset - s.x[first + 2] + s.x[first + 3 * (int(worst.size()) - 1) + 2];
        higher.update(diff, s);
        lower.update(-diff, s);
    }
    void show(std::string name) const {
        std::cout << name << ' ' << count << ' ' << common_ids << ' ' << ids.value << ' '
                  << common.value << ' ' << common.count << ' ' << all_two << ' ' << affected.value
                  << ' ' << total.value << ' ' << -lower.value << ' ' << higher.value;
        for (const auto &w : worst)
            std::cout << ' ' << w.value;
        std::cout << '\n';
        for (int j = 0; j < int(worst.size()); ++j)
            emit(name + "_service" + std::to_string(j), worst[j].example);
        if (ids.count)
            emit(name + "_ids", ids.example);
        emit(name + "_common", common.example);
        emit(name + "_affected", affected.example);
        emit(name + "_sum", total.example);
        emit(name + "_max", higher.example);
        emit(name + "_min", lower.example);
    }
};

void paired(const Calendar &p) {
    std::ifstream meta("pair.txt");
    int m, start, diff;
    if (!(meta >> m >> start >> diff) || m < 2 || start < 1 || start + 3 * m >= WIDTH)
        throw std::runtime_error("paired input");
    JointStats ranked(m), same(m), no_new(m);
    enumerate(p.n, p.cap, p.runs, p.gap, p.tab, [&](const Run &a, const Run &b) {
        Row x{};
        combine(x, a, b, p.tab, 0, start);
        if (!p.rank(x))
            return;
        combine(x, a, b, p.tab, start, start + 3 * m + 1);
        bool clean = true, fixed = true;
        for (int k = start; k < start + 3 * m; k += 3) {
            fixed &= (x[k] == 0);
            clean &= (x[k + 1] == 0);
        }
        auto s = witness(a, b, x);
        ranked.add(s, start, diff);
        if (clean)
            no_new.add(s, start, diff);
        if (fixed)
            same.add(s, start, diff);
    });
    ranked.show("ranks");
    same.show("fixed");
    no_new.show("no_new");
}

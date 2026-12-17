// Save only strict changes of winner, without storing the other lists.
#include "scan.hpp"
int main(int argc, char **argv) {
    if (argc != 3)
        return 2;
    std::ifstream in(argv[1], std::ios::binary);
    const Program task(in);
    std::ofstream out(argv[2], std::ios::binary);
    if (!out)
        return 3;
    const int n = task.m;
    const int first =
        int(std::min_element(task.base.b.begin(), task.base.b.begin() + n) - task.base.b.begin());
    L count = 0;
    task.enumerate([&](const State &z, Mask p, bool ok, bool) {
        if (!ok)
            return;
        int best = first;
        for (int j = 0; j < n; j++)
            if (z.b[j] < z.b[best])
                best = j;
        if (best == first)
            return;
        L gap = std::numeric_limits<L>::max();
        for (int j = 0; j < n; j++)
            if (j != best)
                gap = std::min(gap, z.b[j] - z.b[best]);
        if (!gap)
            return;
        if (++count > 5000000)
            throw std::runtime_error("Switch table above local memory limit");
        L row[] = {p.i, p.a, p.j, p.b, best, gap};
        out.write(reinterpret_cast<const char *>(row), sizeof(row));
    });
    out.close();
    return out ? 0 : 4;
}

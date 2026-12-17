#include "../../choice/src/scan.hpp"
#include <numeric>

// All quantities are signed 64-bit increments. The fourth field counts bins.
struct Stats {
  L s[4][MAX]{};
  void read(std::ifstream &f, int n, bool has_events) {
    if (!has_events)
      throw std::runtime_error("event data required");
    for (auto &row : s)
      for (int i = 0; i < n; i++)
        row[i] = number(f);
  }
  Stats add(const Stats &other, int n, bool) const {
    Stats v;
    for (int j = 0; j < 4; j++)
      for (int i = 0; i < n; i++)
        v.s[j][i] = s[j][i] + other.s[j][i];
    return v;
  }
};
struct Order {
  L count = 0, fewer = 0;
  int max_gap = -1, first_one = -1, first_two = -1, best_k = 10001;
  Mask example, one, two;
  void push(L gap, Mask p) {
    count++;
    int k = p.a + p.b;
    if (gap > 0) {
      fewer++;
      if (first_one < 0 || k < first_one) {
        first_one = k;
        one = p;
      }
    }
    if (gap >= 2 && (first_two < 0 || k < first_two)) {
      first_two = k;
      two = p;
    }
    if (gap > max_gap || (gap == max_gap && k < best_k)) {
      max_gap = int(gap);
      best_k = k;
      example = p;
    }
  }
};
struct Switch {
  L n = 0, down = 0, up = 0, old_better = 0, new_better = 0;
  Record more[3], less[3];
  void push(const Stats &v, int who, int prior, Mask p) {
    n++;
    bool nonneg = true, nonpos = true;
    for (int j = 0; j < 3; j++) {
      L diff = v.s[j + 1][who] - v.s[j + 1][prior];
      if (!j) {
        down += diff > 0;
        up += diff < 0;
      }
      nonneg &= diff >= 0;
      nonpos &= diff <= 0;
      more[j].put(diff, p);
      less[j].put(-diff, p);
    }
    old_better += nonneg && !nonpos;
    new_better += !nonneg && nonpos;
  }
};

void print(Mask v) {
  std::cout << ',' << v.i << ' ' << v.a << ' ' << v.j << ' ' << v.b;
}
int main(int argc, char **argv) {
  if (argc != 2)
    return 2;
  std::ifstream in(argv[1], std::ios::binary);
  const ProgramFor<Stats> a(in);
  const int n = a.m;
  int index[MAX];
  std::iota(index, index + n, 0);
  std::stable_sort(index, index + n, [&](int i, int j) {
    return a.base.s[0][i] < a.base.s[0][j];
  });
  Order keep[2][MAX];
  Switch changed[3];
  int prior = index[0];
  bool tied[MAX]{};
  for (int i = 1; i < n; i++)
    tied[i] = a.base.s[0][index[i - 1]] == a.base.s[0][index[i]];
  a.enumerate([&](const Stats &v, Mask p, bool ok, bool) {
    if (!ok)
      return;
    bool same = true;
    for (int i = 1; i < n; i++) {
      L left = v.s[0][index[i - 1]], right = v.s[0][index[i]];
      if (tied[i] ? left != right : left >= right) {
        same = false;
        break;
      }
    }
    if (same) {
      for (int i = 0; i < n; i++) {
        L gap = v.s[1][i] - a.base.s[1][i];
        keep[0][i].push(gap, p);
        if (v.s[2][i] >= a.base.s[2][i] && v.s[3][i] >= a.base.s[3][i])
          keep[1][i].push(gap, p);
      }
      return;
    }
    if (v.s[0][prior] <= *std::min_element(v.s[0], v.s[0] + n))
      return;
    int j = int(std::min_element(v.s[0], v.s[0] + n) - v.s[0]);
    L margin = std::numeric_limits<L>::max();
    for (int i = 0; i < n; i++)
      if (i != j)
        margin = std::min(margin, v.s[0][i] - v.s[0][j]);
    if (margin > 0) {
      changed[0].push(v, j, prior, p);
      if (margin > a.den / 10)
        changed[1].push(v, j, prior, p);
      if (margin > a.den / 4)
        changed[2].push(v, j, prior, p);
    }
  });
  std::cout << "kind,model,lists,fewer,more,prior_better,winner_better,max_"
               "miss,max_miss_id,min_miss,min_miss_id,max_starts,max_starts_id,"
               "min_starts,min_starts_id,max_bins,max_bins_id,min_bins,min_"
               "bins_id,first_one,one_id,first_two,two_id\n";
  for (int t = 0; t < 2; t++)
    for (int i = 0; i < n; i++) {
      auto &s = keep[t][i];
      std::cout << (t ? "burden" : "order") << ',' << i << ',' << s.count << ','
                << s.fewer << ",,,," << s.max_gap;
      print(s.example);
      std::cout << ",,,,,,,,,,," << s.first_one;
      print(s.one);
      std::cout << ',' << s.first_two;
      print(s.two);
      std::cout << '\n';
    }
  int id = 0;
  for (auto &s : changed) {
    std::cout << "switch," << id++ << ',' << s.n << ',' << s.down << ',' << s.up
              << ',' << s.old_better << ',' << s.new_better;
    for (int j = 0; j < 3; j++) {
      if (!s.n) {
        std::cout << ",,,,";
        continue;
      }
      std::cout << ',' << s.more[j].v;
      print(s.more[j].x);
      std::cout << ',' << -s.less[j].v;
      print(s.less[j].x);
    }
    std::cout << ",,,,\n";
  }
}

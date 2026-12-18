#include <algorithm>
#include <vector>
#include <cstdint>
using I = int64_t;

// Suffix value with k files still available. After two runs only a
// contiguous extension of the last run can contribute any further change.
static I best(int n, int S, int K, const int* cut, const I* D) {
    int W = K+1, M = S*W;
    std::vector<I> a(2*M), b(2*M);
    I value = 0;
    for (int i=n-1; i>=0; --i) {
        const I* d = D+i*S;
        value = std::min(value, d[0]+a[W+K-1]);
        for (int z=0; z<S; ++z) {
            int next = (2*z)%S;
            bool new_run = cut[i] || !(z&1);
            const I *stay = a.data()+next*W;
            const I *lose = stay+W+(new_run?M:0);
            I *first = b.data()+z*W;
            for(int k=1; k<=K; ++k)
                first[k] = std::min(stay[k], d[z]+lose[k-1]);
            // Only odd masks are queried at the second run.
            if (!(z&1)) continue;
            I *last = first+M;
            if (cut[i]) std::fill(last+1,last+W,0);
            else for(int k=1; k<=K; ++k)
                last[k] = std::min(I(0),d[z]+stay[M+W+k-1]);
        }
        a.swap(b);
    }
    return value;
}

// Sparse daily increments indexed by day, position and suffix.
extern "C" __declspec(dllexport)
void weighted(int n,int S,int K,int days,int rows,int nnz,const int* cut,
              const int* weights,const I* terms,I* ans) {
    std::vector<I> D(n*S);
    for(int r=0; r<rows; ++r) {
        std::fill(D.begin(),D.end(),0);
        for(int j=0; j<nnz; ++j) {
            const I *p=terms+3*j;
            D[p[1]]+=weights[r*days+p[0]]*p[2];
        }
        ans[r]=best(n,S,K,cut,D.data());
    }
}

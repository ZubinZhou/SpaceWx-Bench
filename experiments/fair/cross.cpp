// Each input term is a local change in a count of timely hits.
// The two calendars have already been joined on (time, file name).
constexpr int WIDTH=2;
#include "calendar.hpp"

struct Counts {
    I total=0, first=0, second=0, both=0, sum1=0, sum2=0;
    I best1=0, best2=0;
    void add(I x, I y) {
        ++total;
        first += x>0;
        second += y>0;
        both += x>0 && y>0;
        sum1 += x;
        sum2 += y;
        best1=std::max(best1,x);
        best2=std::max(best2,y);
    }
};

int main() {
    int n,cap;
    if(!(std::cin>>n>>cap)) return 2;
    std::vector<int> gap(n+1);
    for(int j=0;j<n;++j) std::cin>>gap[j];
    std::vector<Table> tab(n+4);
    for(int j=0;j<n;++j)
        for(auto &r:tab[j]) if(!(std::cin>>r[0]>>r[1]))return 3;
    std::vector<Counts> bins(3*(cap+1));
    std::array<int,3> shortest{cap+1,cap+1,cap+1};
    enumerate(n,cap,2,gap,tab,[&](const Run&a,const Run&b){
        Row change{};
        combine(change,a,b,tab,0,2);
        int k=a.length()+b.length(), r=(a.length()>0)+(b.length()>0);
        bins[3*k+r].add(-change[0],-change[1]);
        if(change[0]<0 && change[1]<0 && k<shortest[r]){
            shortest[r]=k;
            std::cout<<"case "<<r<<" "<<a.start<<" "<<a.end<<" "<<b.start<<" "<<b.end<<"\n";
        }
    });
    for(int j=0;j<int(bins.size());++j){
        auto &v=bins[j];
        if(v.total)std::cout<<"row "<<j/3<<" "<<j%3<<" "<<v.total<<" "<<v.first<<" "<<v.second
            <<" "<<v.both<<" "<<v.sum1<<" "<<v.sum2<<" "<<v.best1<<" "<<v.best2<<"\n";
    }
}

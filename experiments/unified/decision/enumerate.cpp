#include <algorithm>
#include <cstdint>
using I=int64_t;
// Enumerate maximal missing runs. Clock breaks can separate adjacent indices.
extern "C" __declspec(dllexport) I enumerate(int n,int s,int cap,int m,int p,int *cut,I *d,I *base,int *pool,int *pick,int *out){
 I count=0;
 auto visit=[&](I *v,int a,int b,int c,int e){
  ++count;
  I best[12];best[0]=v[0];for(int j=1;j<m;j++)best[j]=std::max(best[j-1],v[j]);
  for(int k=0;k<p;k++){
   I top=-100000000;
   for(int j=0;j<pool[k];j++)if(pick[k*m+j])top=std::max(top,v[j]);
   I gap=best[pool[k]-1]-top;
   int *r=out+5*k;
   if(gap>r[0]){r[0]=(int)gap;r[1]=a;r[2]=b;r[3]=c;r[4]=e;}
  }
 };
 visit(base,0,0,0,0);
 int width=0;while((1<<width)<s)width++;
 for(int a=0;a<n;a++){
  I v[12];std::copy(base,base+m,v);int z=0;
  for(int b=a;b<n && b<a+cap && (a==b||!cut[b]);b++){
   for(int j=0;j<m;j++)v[j]+=d[(b*s+z)*m+j];
   z=(2*z+1)%s;
   visit(v,a,b+1,0,0);
   if(b+1-a==cap)break;
   for(int c=b+1;c<n;c++){
    if(c==b+1&&!cut[c])continue;
    I w[12];std::copy(v,v+m,w);
    int y=(z<<std::min(c-b-1,width))%s;
    for(int e=c;e<n && e-c+1+b-a+1<=cap && (e==c||!cut[e]);e++){
     for(int j=0;j<m;j++)w[j]+=d[(e*s+y)*m+j];
     y=(2*y+1)%s;
     visit(w,a,b+1,c,e+1);
    }
   }
  }
 }
 return count;
}

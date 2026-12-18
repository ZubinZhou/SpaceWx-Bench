import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from summary import *
fig,ax=plt.subplots(figsize=(15,7.25))
fig.subplots_adjust(left=.02,right=.99,bottom=.025,top=.99)
ax.set_xlim(-11,55);ax.set_ylim(19,-5);ax.axis('off')
ink='#142e45';soft='#496275'
pal={'same':'#11766E','tie':'#e5c275','both':'#dde5ed','opposite':'#a63246'}
def text(x,y,s,sz=10,clr=ink,bold=False,a='left'):
 ax.text(x,y,s,fontsize=sz,color=clr,fontweight='bold' if bold else 'normal',ha=a,va='center')
text(-10.7,-4.3,'Which of the 15 additional KP leads survive a change in scoring?',18,ink,True)
text(-10.7,-3.15,'Same services, thresholds and file budget. Each cell solves both endpoints under one shared outage per comparison.',11,soft)
z=read('tracking');edges=[u for u in read('edges') if u['extra']=='1']
edges.sort(key=lambda r:(r['year'],-int(r['kept12']),r['winner'],r['loser']))
for h,c in enumerate(['0','24','48','96']):
 x=h*13
 text(x+5.9,-2,['Event hits','24H − F','48H − F','96H − F'][h],12,ink,True,'center')
 for b,lab in enumerate(['3h any','3h first','24h any','24h first']):
  text(x+1.48+3*b,-.97,lab,8.4,soft,True,'center')
  for j,r in enumerate(['2','4','∞']):text(x+3*b+j+.47,-.16,r,8.7,soft,False,'center')
text(-10.7,-.6,'Year     Reference lead',10,ink,True)
text(53,-.6,'Omit¹',9,ink,True,'center')
for i,e in enumerate(edges):
 v=i+.55+(.34 if e['year']=='2026' else 0)
 text(-10.7,v+.44,e['year'],9,soft)
 text(-8.4,v+.44,e['winner']+'  >  '+e['loser'],10,ink,True)
 text(53,v+.44,e['sensitive']+'/'+e['omissions'],9,ink,False,'center')
 for h,c in enumerate(['0','24','48','96']):
  for j,par in enumerate(rules[h::4]):
   a,=[r for r in z if r['year']==e['year'] and {r['a'],r['b']}=={e['winner'],e['loser']} and rule(r)==par]
   ax.add_patch(Rectangle((h*13+j,v),.94,.87,fc=pal[a['state']],lw=0))
   text(h*13+j+.47,v+.44,dict(same='+',opposite='−',both='↔',tie='0')[a['state']],9,'white' if a['state'] in ('same','opposite') else '#485e6d',True,'center')
for x,(k,desc) in zip([-10.7,2,17,32],zip(pal,['Strict lead','Zero attainable, one side at most','Either service can win','Strict opposite'])):
 ax.add_patch(Rectangle((x,16.54),.94,.68,fc=pal[k],lw=0));text(x+1.32,16.86,desc,9.5)
text(-10.7,17.95,'Columns show run caps within each grouping and credit rule. H counts timely hits. F counts false-alert hours.  ¹ Clusters whose omission removes the reference lead.',10,soft)
for ext in ['png','pdf']:fig.savefig('stability.'+ext,dpi=170,facecolor='white')
fig.savefig('preview.png',dpi=77)

from pathlib import Path
exec(Path('warn.py').read_text().split('Y=json.loads')[0])
print('threshold',q)
H=[]
yr=np.array([d.year for d in st.DAYS])
for a,b in [(2013,2018),(2019,2022),(2013,2022),(2023,2024),(2025,2026)]:
 for clock,delay in [('both',np.maximum(header,wire)),('header',header)]:
  for lab in ['edited','flux','scale','Kp']:
   y=ys[lab];v=vals['Kp' if lab=='Kp' else 'R3'][:,:3]
   keep=(yr>=a)&(yr<=b)
   good=(v>=0).all((1,2))&(delay[:,:3]<=5).all(1)&keep
   eligible=good&(y>=0).all(1)
   if lab=='Kp':
    truth=(y>=15).any(1);alert=(v>=15).any((1,2))
   else:
    truth=y[:,0]==1;alert=(v/100>q[0]).any((1,2))
   J=truth&eligible;N=~truth&eligible
   H.append(dict(start=a,end=b,clock=clock,label=lab,days=sum(keep),complete=sum(good),verified=sum(eligible),events=sum(J),hit=sum(alert&J),false=sum(alert&N),uncovered_positive=sum(truth&keep&~good)))
save('earlier',H)
A=read(root/'alerts.csv');util=[]
for task,label,ref,cc in [('R1','Kp5','linear',[12,24,48,96]),('R2','edited','latest',[1,5,7,8,10,20]),('R2','science','latest',[1,5,7,8,10,20])]:
 for year in ('all','2025','2026'):
  def totals(m):
   a=[r for r in A if r['label']==label and r['model']==m and (r['period']==year if year!='all' or task=='R2' else True)]
   return np.array([sum(int(r[k]) for r in a) for k in ('hits','false')])
  h,f=totals('mlp')-totals(ref)
  for c in cc:util.append(dict(task=task,label=label,year=year,cost=c,extra_hits=h,extra_false=f,delta=c*h-f))
save('utility',util)
Y=json.loads((root/'prev/D5.json').read_bytes())
stats=[]
for label in ('edited','science'):
 D={t:int(y) for name,arr in Y.items() if name.endswith('/header/0/'+label) for _,t,_,y in arr if y!=''}
 T=sorted(D);y=np.array([D[t] for t in T])
 P=np.stack([flare.options(data['panels'][t[:4]][t],set(),4) for t in T])
 E=((P-y[:,None,None])**2).mean(1);g=E[:,3]-E[:,0]
 J=(P>q).any(1).astype(int);a=J[:,3]-J[:,0]
 days=np.array([t[:10] for t in T],dtype='datetime64[D]');yr=days.astype('datetime64[Y]')
 blk=np.unique(yr.astype(int)*400+(days-yr.astype('datetime64[D]')).astype(int)//28,return_inverse=True)[1].reshape(-1)
 rng=np.random.default_rng(20261218);W=np.zeros((2000,max(blk)+1))
 for year in np.unique(yr):
  ii=np.unique(blk[yr==year]);W[:,ii]=rng.multinomial(len(ii),np.ones(len(ii))/len(ii),2000)
 for key,take,z in [('mean',y>=0,g),('event',y==1,g),('quiet',y==0,g),('utility10_perday',y>=0,a*(11*y-1))]:
  w=W[:,blk[take]];sel=w.sum(1)>0;B=w[sel]@z[take]/w[sel].sum(1)
  lo,hi=np.quantile(B,[.025,.975])
  stats.append(dict(label=label,metric=key,n=sum(take),estimate=z[take].mean(),lo=lo,hi=hi,valid=sum(sel)))
save('ci',stats)

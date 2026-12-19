"""Descriptive diagnostics specified after seeing primary outputs. No changes to the main tests."""
from p0common import *
def history():
    tab=read(OUT/'solar_years.csv')
    z=[];era=[]
    for pol in ['all','clean']:
        rows=[r for r in tab if r['refit']=='periodic' and r['training']==pol]
        counts=np.array([[float(r[k]) for k in ['calls','kept']] for r in rows])
        xx=[]
        for r in rows:
            rr=float(r['ridge']);tt=float(r['tree'])
            xx.append([rr,tt])
        # Native retained RMSEs recovered independently from saved historical forecast packs below.
        FS=Path(os.environ['FS']);f=np.load(FS/f'private/pred2_{pol}.npz')
        u=f['u'].astype('datetime64[h]');yr=u.astype('datetime64[Y]').astype(int)+1970
        y=np.load(FS/'private/hourly.npy',mmap_mode='r')[(u+24-np.datetime64('1974-01-01T00','h')).astype(int),0]
        err=(f['periodic'][:,2:]-y[:,None])**2
        sq=np.stack([[err[yr==j].mean(0),err[(yr==j)&f['complete']].mean(0)] for j in range(1985,2010)])
        check(np.sqrt(sq[:,0,:]),xx)
        assert np.isfinite(sq).all()
        for sc,years in [('all',range(1985,2010)),('earlier',range(1985,1995)),('later',range(1995,2010))]+[(l,[int(r['year']) for r in rows if r['activity']==l]) for l in ['low','middle','high']]:
            ii=np.array(list(years))-1985
            v=counts[ii]
            # GAP(score pool, year weights). Shapley decomposition across two possible orders.
            def g(pool,weight):
                r=np.sqrt(np.average(sq[ii,pool],axis=0,weights=v[:,weight]))
                return r[0]-r[1]
            before,after=g(0,0),g(1,1)
            mix=.5*((g(0,0)-g(0,1))+(g(1,0)-g(1,1)))
            same=.5*((g(0,0)-g(1,0))+(g(0,1)-g(1,1)))
            check(before-after,mix+same)
            r=dict(training=pol,period=sc,calls=int(v[:,0].sum()),kept=int(v[:,1].sum()),min_year=int(v[:,1].min()),
               gap=before,kept_gap=after,shift=before-after,year_mix=mix,within_year=same,kept_weight_fixed=g(0,1)-g(1,1),
               all_weight_fixed=g(0,0)-g(1,0))
            z.append(r)
            if pol=='all':print(sc,*[round(float(a),4) for a in list(r.values())[2:]])
    write('year_mix',z)
def sensitivity():
    rec=[];tab=read(OUT/'resolution_checks.csv')
    for dur in ('14','28','56'):
        rr=[r for r in tab if r['model']=='LightGBM' and r['days'] in [dur,'0']]
        assert len(rr)==7
        bound=0
        for k,r in enumerate(sorted(rr,key=lambda r:float(r['p_boot']))):
            bound=max(bound,min(1,(7-k)*float(r['p_boot'])))
            rec.append(dict(task=r['task'],setting=dur,days=r['days'],p_holm=bound,mde_gain=r['mde80_gain'],mde_loss=r['mde80_loss']))
    write('block_checks',rec)
    print('Holm',[(s,[r['task'] for r in rec if r['setting']==s and r['p_holm']<=.05]) for s in ('14','28','56')])
def replay():
    rows=read(OUT/'gap_margins.csv')
    out=[]
    for task,metric in [('R1','H'),('R1','U'),('R2','H'),('R2','minusF')]:
        for fit in ['pooled','same','cross']:
            for year in ('2025','2026'):
                a=[r for r in rows if r['a'] not in ['Bulletin','Combined'] and (r['task'],r['year'],r['fit'],r['metric'])==(task,year,fit,metric)]
                assert len(a)==(55 if task=='R1' else 6)
                x=dict(task=task,metric=metric,fit=fit,year=year,pairs=len(a),
                    strict=sum(float(r['exact_low'])*float(r['exact_high'])>0 for r in a),
                    actual_direction_changed=sum(np.sign(float(r['actual']))!=np.sign(float(r['intact'])) for r in a),
                    beyond_one=sum(float(r['beyond_exact'])>0 for r in a),
                    p95_direction=sum(max(float(r['negative']),float(r['positive']))>=.95 for r in a),
                    always_tie=sum(float(r['tie'])==1 for r in a))
                out.append(x)
                if fit=='pooled':print(*x.values())
    write('gap_directions',out)
if __name__=='__main__':history();sensitivity();replay()


"""Rebuild article exhibits from the pinned public Fractions tables. Python 3.11, no imports outside the standard library."""
import argparse
import csv
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path

ERAS = ('2013-19', '2020-22', '2023-25', '2026-Q3')
YEARS = ('2013--19', '2020--22', '2023--25', '2026')
DSF, PRE = 'DSF_TDF.48_24.cap', 'PRE_TDF.48_24.cap'
BASE, CURRENT = 'strict_base_72_24', 'strict_current_72_24'
SOLO, PSP = 'solo', 'psp'
T = '2023-25'
sha = lambda x: sha256(x).hexdigest()


def require(v, tag):
    if not v:
        raise ValueError(tag)


def close(x, y, tag):
    require(math.isclose(float(x), float(y), abs_tol=1e-9, rel_tol=5e-8), (tag, x, y))


def select(rows, **kwargs):
    return [r for r in rows if all(r[k] == str(v) for k,v in kwargs.items())]


def one(rows, **kwargs):
    filtered = select(rows, **kwargs)
    require(len(filtered) == 1, (kwargs, len(filtered)))
    return filtered[0]


def f(x, decimals=3, scale=1):
    v = scale * float(x)
    return f'{v:.{decimals}f}' if abs(v) >= .5 * 10.**-decimals else f'{0:.{decimals}f}'


def tex(x):
    return '$' + str(x) + '$'


def interval(x, keys=('low','high'), d=3, scale=1):
    return tex('[' + ','.join(f(x[k],d,scale) for k in keys) + ']')


def joint(x, d=3, scale=1):
    if not x['low']:
        return '--'
    return tex(f(x['estimate'],d,scale)) + r'\ ' + interval(x,d=d,scale=scale)


def row(*cells):
    return ' & '.join(map(str,cells)) + r'\\'


def table(label,caption,align,content,full=False):
    form = 'table*' if full else 'table'
    size = r'\textwidth' if full else r'\columnwidth'
    return '\n'.join([
        r'\begin{'+form+'}[t]', r'\caption{'+caption+'}',r'\label{tab:'+label+'}',
        r'\centering\footnotesize\setlength{\tabcolsep}{1.5pt}',
        r'\begin{tabular*}{'+size+r'}{@{\extracolsep{\fill}}'+align+r'@{}}',
        r'\toprule',*content,r'\bottomrule',r'\end{tabular*}',r'\end{'+form+'}'])+'\n'


class Data:
    def __init__(self, folder):
        self.files, self.tables, self.items = {}, {}, {}
        for p in sorted(folder.glob('*/*.csv')):
            if p.stem not in {
                'stress_bands','absolute','fractions','shared','transport','phase_warnings','utility',
                'scores','alignment','profiles','kp_files','kp_events','x_tips','x_details','wind_service',
                'wind_limits','transfer_tips','tail','transfer','x_bounds','contributions'}:
                continue
            require(p.stem not in self.tables, p.stem)
            self.files[p.relative_to(folder).as_posix()] = sha(p.read_bytes())
            with p.open('r', newline='', encoding='utf-8') as q:
                self.tables[p.stem] = list(csv.DictReader(q))
        bands = self.tables['stress_bands']
        for width in (28,56):
            b = select(bands,width=width)
            require(len(b)==174 and sum(int(v['supported']) for v in b)==154, 'inference family')
            for v in b:
                if v['supported']=='1':
                    for key,sg in (('low',-1),('high',1)):
                        close(v[key],float(v['estimate'])+sg*float(v['sd'])*float(v['critical']),key)
                else:
                    require(v['low']==v['high']=='' and v['period']=='2020-22','unsupported')

    def fetch(self,k,**conditions):
        v = one(self.tables[k],**conditions)
        key = k + '/' + '/'.join(f'{s}={conditions[s]}' for s in sorted(conditions))
        self.items[key] = v
        return v

    def band(self,task,comparison,metric='gain',part='total',period='all',width=28):
        return self.fetch('stress_bands',task=task,comparison=comparison,part=part,period=period,width=width,metric=metric)

    def bounds(self,task,comparison=BASE,version='standard',period='all'):
        v = self.fetch('fractions',task=task,comparison=comparison,period=period,version=version)
        if v['half_low']:
            for side in ('low','high'):
                close(v['half_'+side],0.5*float(v['gain_'+side])+0.25*float(v['movement']),'midpoint')
        return v


def wind(d):
    main=[row('Use of 24 h fit','All','Scored','Persist','Ridge'),r'\midrule']
    checks=[0.,0.]
    for part,name in (('replace','Replace 72 h'),('first','First issue'),('hold','No new fit')):
        vs=[d.fetch('wind_service',comparison=c,scope=part) for c in (BASE,CURRENT)]
        v=vs[0]
        for i,u in enumerate(vs):
            require(v['verified']==u['verified'] and v['scheduled']==u['scheduled'], 'weight')
            close(float(u['gain'])*int(u['verified'])/671,u['contribution'],'first coverage')
            checks[i]+=float(u['contribution'])
        main.append(row(name,v['scheduled'],v['verified'],*(tex(f(x['contribution'])) for x in vs)))
    for i,c in enumerate((BASE,CURRENT)):
        full=d.fetch('scores',task='Wind',comparison=c,part='total')
        close(checks[i],full['gain'], 'sum')
        d.fetch('absolute',task='Wind',comparison=c,support='nonnegative')
        d.fetch('wind_limits',comparison=c,part='')
        d.band('Wind',c,'mae_gain')
    main.extend([r'\midrule', row('Total',692,671,*[tex(f(x)) for x in checks])])
    d.band('Wind',BASE)
    d.band('Wind',BASE,'half')
    first=table('wind',r'D1. Contributions to the reduction in mean squared error (nT$^2$) over the 671 verified targets. Columns change only the backup when the 72 h fit is absent. Entries include the frequency of each case.', 'lrrrr',main)
    aux=[row('Lead','Scored','Add $B_z$ to $|B|$','Add plasma to both fields','All vs. $|B|$','Add fields to plasma'),r'\midrule']
    for lead in (24,48,72):
        b,pl,all4,field=(d.band('Wind',q+str(lead),'mse_gain','complete') for q in ('b_to_mag_','mag_to_all_','b_to_all_','plasma_to_all_'))
        close(float(b['estimate'])+float(pl['estimate']),all4['estimate'],'nested')
        aux.append(row(str(lead)+' h',pl['verified'],*map(joint,(b,pl,all4,field))))
        d.band('Wind','field_filled_'+str(lead))
    s,t,u=(d.band('Wind','matched_plasma',q,'complete') for q in ('24','72','24_minus_72'))
    close(float(s['estimate'])-float(t['estimate']),u['estimate'],'matched leads')
    for q in ('magnetic','plasma','fit'):
        d.band('Wind','strict_both_72_24',q,'attribution')
    return first, table('channels',r'D1. Reductions in MSE (nT$^2$) with 28-day simultaneous bands on complete, verified histories at each lead. Fields are magnitude and $B_z$. Plasma means speed and density. Different rows can use different target dates.', 'lrrrrr',aux,True)


def transfer(d):
    block = [row('Target','When 72 h is absent','RMSE before / after','Scored gain','Full range','Half min.','Absolute gain range'),r'\midrule']
    for key,name in ((SOLO,'Orbiter'),(PSP,'PSP')):
        for c,backup in ((BASE,'400'),(CURRENT,'Latest or 400')):
            q=d.fetch('scores',task=key,comparison=c,part='total')
            v=d.bounds(key,c)
            a=d.fetch('absolute',task=key,comparison=c,support='real')
            d.band(key,c,'mae_gain')
            both=('gain_low','gain_high')
            block.append(row(name,backup,f(q['old_rmse'],1)+' / '+f(q['new_rmse'],1),tex(f(q['gain'],0)),interval(v,both,0),tex(f(v['half_low'],0)),interval(a,both,3)))
        d.fetch('transfer_tips',task=key,comparison=BASE,version='standard')
        for c in (BASE,'read','map'):
            d.band(key,c)
        d.bounds(key,BASE,'wide')
    return table('spacecraft',r'D3. Strict 72 to 24 h updates. RMSE (km/s) and scored MSE gain use measured speeds. The next two columns give MSE gains on the full schedule with unobserved speeds in $[125,1000]$ km/s, in (km/s)$^2$. The last column allows any real missing speed for MAE gain (km/s). Each orbit has equal weight.', 'llrrrrr',block,True)

def profiles(d):
    main=[row('Period','Coverage','Align','Power','Gain','Hits / shifts'),r'\midrule']
    detail=[row('Period','Latest','MSE gain vs. prior cycles','MSE gain vs. flat','MAE gain vs. flat','Excess hits per day'), r'\midrule']
    for period,years in zip(ERAS,YEARS):
        counts=d.fetch('kp_files',comparison='P1',period=period)
        p=dict(comparison='P1',scope='calendar',period=period,verifier='gfz')
        a=d.fetch('alignment',**p)
        w=d.fetch('phase_warnings',**p,shift=0)
        b=d.band('Kp','P1','mse_gain','vs_flat',period)
        c=d.band('Kp','P1','mae_gain','vs_flat',period)
        h=d.band('Kp','P1','hits_per_day','storm_phase',period)
        old=d.band('Kp','P1','gain','total',period)
        close(float(a['alignment'])-float(a['power']),b['estimate'],'path')
        close(float(h['estimate'])*int(a['days']),w['excess'],'hits')
        rotations=[d.fetch('phase_warnings',**p,shift=i) for i in range(8)]
        require(len({(v['warnings'],v['events'],v['day_hits']) for v in rotations})==1,'phase counts')
        close(sum(int(z['hits']) for z in rotations)/8,w['expected_hits'],'rotations')
        sa,sb,sc=(f(a['alignment']),f(a['power']),tex(f(b['estimate'])))
        if period=='2020-22':
            sa,sb,sc,hits='--','--','--','--'
        else:
            for width in (28,56):
                for key in ('mse_gain','mae_gain'):
                    require(float(d.band('Kp','P1',key,'vs_flat',period,width)['high'])<0,'negative profile gain')
            hits=w['hits']+' / '+w['expected_hits']
        main.append(row(years,counts['delivered']+' / '+counts['calendar'],sa,sb,sc,hits))
        detail.append(row(years,counts['latest'],*map(joint,(old,b,c)),joint(h,4)))
        if period in (T,'2026-Q3'):
            d.band('Kp','P1','mse_gain','old_amplitude',period)
        for method in ('mean','issued'):
            d.fetch('kp_events',**p,method=method,unit='day')
    return (
        table('path',r'D4. Keeping the eight Kp bins instead of their daily mean. The first ratio gives days with guidance over scheduled days. MSE gain in Kp$^2$ equals alignment minus profile power. Hits compare correct three-hour warnings to the mean over all eight rotations. No guidance in 2020--22. Here and below 2026 ends in September.', 'lrrrrr',main),
        table('path-detail',r'D4. Latest counts days with the final slot eligible. Scores use all days. The first comparison admits the last cycle. The next two restore the full profile to its own daily mean. The final column holds the warning count fixed. Brackets give 28-day simultaneous bands. Dashes mark the gap in eligible records.', 'lrrrrr',detail,True))


def fraction_set(v):
    scale=10000*int(v['scheduled'])
    def numerator(key):
        result=float(v[key])*scale
        require(abs(result-round(result))<1e-3, 'percent grid')
        return round(result)
    lo,hi,m=(numerator(k) for k in ('gain_low','gain_high','movement'))
    if not m:
        require(lo==hi==0 and v['both']=='none','constant')
        return None
    a,b=max(Fraction(0),Fraction(hi,m)),min(Fraction(1),1+Fraction(lo,m))
    require((a<b)==(v['both']=='yes'),'open interval')
    if a<b:
        close(a,v['lower_both'],'lower')
        close(b,v['upper'],'upper')
        return a,b
    return None


def flare(d):
    main=[row('Service','Changed','Gain','Label range','Sampling band'),r'\midrule']
    detail=[row('Period','Service','Free','Active','Events','Gain','Label range','Sampling band','Harmful costs'), r'\midrule']
    cases={}
    for period,years in zip(ERAS,YEARS):
        pairs=[]
        nominal=[]
        shared=d.fetch('shared',period=period,version='wide')
        for c,name,metric in ((DSF,'Control','48_24'),(PRE,'Evening',PRE)):
            v=d.bounds('X',c,'wide',period)
            pairs.append(fraction_set(v))
            x=d.fetch('x_details',comparison=c,scope='calendar',period=period)
            utility=d.fetch('utility',period=period,comparison=c,version='wide',step='full')
            for k in ('low','high'):
                close(v['gain_'+k],utility[k+'_gain'],'cost integral')
            b=d.band('X',metric,period=period)
            nominal.append(float(b['estimate']))
            close(x['gain'],b['estimate'],'gain')
            close(utility['nominal_gain'],x['gain'],'catalog')
            d.fetch('x_tips',comparison=c,period=period,version='wide')
            total=tex(f(b['estimate'],3,1000)) if x['changed']!='0' else '--'
            label=interval(v,('gain_low','gain_high'),3,1000) if x['changed']!='0' else '--'
            band=interval(b,scale=1000) if b['supported']=='1' else '--'
            if period==T:
                main.append(row(name,x['changed'],total,label,band))
            detail.append(row(years,name,v['free'],v['affected'],x['events'],total,label,band,f(utility['high_worse'],1,100)+r'\%' if x['changed']!='0' else '--'))
        diff=d.band('X','PRE_minus_DSF','brier_gain_difference','shared',period)
        close(nominal[1]-nominal[0],shared['nominal'],'difference')
        close(shared['nominal'],diff['estimate'],'paired estimate')
        require(float(shared['low'])>=float(shared['separate_low'])-1e-10 and float(shared['high'])<=float(shared['separate_high'])+1e-10,'joint label set')
        if period==T:
            main.append(row('Difference','',tex(f(shared['nominal'],3,1000)),interval(shared,scale=1000),interval(diff,scale=1000)))
        common=None
        if all(pairs):
            left,right = max(v[0] for v in pairs),min(v[1] for v in pairs)
            if left<right:
                common=(left,right)
        cases[period]=[*pairs,common]
    require([key for key,v in cases.items() if v[2]]==[T],'calendar specificity')
    require(cases[T][:2]==[(Fraction(548,2051),Fraction(1419,2051)),(Fraction(8257,14368),Fraction(1))],'exact endpoints')
    return (
        table('x',r'D5 in 2023--25. Brier gain times 1,000. Changed counts revised probabilities on 1,096 days. Each row uses a common label per target. The difference subtracts the control gain from the evening gain. Sampling uses catalog labels and 28-day blocks.', 'lrrrr',main),
        table('x-detail',r'D5 at target midnight. Free labels include days with no listed peaks. Active counts free labels affecting the comparison. Events use the catalog. Scores are in thousandths of Brier loss. Bands use 28-day blocks. Harmful costs denote the share of the unit cost interval giving strictly greater loss under every admissible label assignment. No control revisions occurred in 2020--22.', 'llrrrrrrr',detail,True), cases)

def figure(d, sets):
    out=[r'\begin{figure*}[t]',r'\centering',r'\begingroup']
    add=out.append
    for k,v in (('Ink','173047'),('Sea','00696B'),('Muted','425D72'),('Pale','E8F3F3'),('Grid','CCD8DE'),('Rust','9A4418')):
        add(r'\definecolor{'+k+'}{HTML}{'+v+'}')
    out.extend([r'\sffamily\small\color{Ink}',r'\setlength{\unitlength}{.002\textwidth}',r'\begin{picture}(500,124)'])
    def put(x,y,s):
        add(r'\put('+f'{x:.3f},{y:.3f}'+'){'+s+'}')
    def label(x,y,s,anchor='l',col='Ink',extra=''):
        put(x,y,r'\makebox(0,0)['+anchor+r']{\color{'+col+'}'+extra+' '+s+'}')
    def line(x,y,length,width=0.4,col='Grid',horizontal=True):
        put(x,y,r'\color{'+col+r'}\linethickness{'+str(width)+r'pt}\line(' + ('1,0' if horizontal else '0,1') + '){'+f'{length:.3f}'+'}')
    def circle(x,y,col,size,solid):
        put(x,y,r'\color{'+col+r'}\circle'+('*' if solid else '')+'{'+str(size)+'}')
    label(1,118,r'A\quad D3\quad Minimum MSE gain over holding',extra=r'\bfseries')
    label(261,118,r'B\quad D5\quad Shares beating both endpoints',extra=r'\bfseries')
    label(1,105,r'Thousands of (km/s)$^2$ across all target orbits',col='Muted')
    label(261,105,r'Brier loss, 2023--25, all allowed labels',col='Muted')
    line(249,6,116,.55,'Grid',False)
    left,width=21,141
    right,xspan=311,177
    for origin,span in ((left,width),(right,xspan)):
        for n in range(5):
            xpos=origin+span*n/4
            line(xpos,26,67,.4,'Grid',False)
            label(xpos,17,('0','0.25','0.5','0.75','1')[n],'c','Muted')
        label(origin+span/2,5,r'Share of the revision','c','Ink')
    y=lambda v: 72+15*v/1000
    for hi in (-3,-2,-1,0,1):
        line(left,y(hi*1000),width,.6 if hi==0 else .35,'Muted' if hi==0 else 'Grid')
        label(left-5,y(hi*1000),tex(hi),'r','Muted')
    for key,support,col,s1,s2 in (
        (SOLO,'standard','Sea','Solar Orbiter',r'$[125,1000]$'),
        (PSP,'standard','Ink','Parker',r'$[125,1000]$'),
        (SOLO,'wide','Rust','Solar Orbiter',r'$[0,1500]$')):
        v=d.bounds(key,BASE,support)
        lo,m=float(v['gain_low']),float(v['movement'])
        # Quadratic Bezier with the exact midpoint derivative at t=0.
        add(r'{\color{'+col+r'}\linethickness{1.35pt}\qbezier'+
            f'({left},{y(0):.3f})({left+width/2:.3f},{y((lo+m)*.5):.3f})({left+width},{y(lo):.3f})'+'}')
        for u in (.5,1):
            circle(left+u*width,y(u*lo+u*(1-u)*m),col,3.6,True)
        fp=y(lo)
        if key==PSP: fp+=5
        if support=='wide': fp-=1
        label(170,fp+4,s1,col=col,extra=r'\bfseries')
        label(170,fp-5,s2,col=col)
    line(right,26,xspan,.55,'Muted')
    for n,(name,(a,b),col) in enumerate(zip(('Control','Evening','Both'),sets[T],('Ink','Rust','Sea'))):
        y0=81-23*n
        x1=right+xspan*float(a)
        x2=right+xspan*float(b)
        label(260,y0,name,col=col,extra=r'\bfseries')
        line(x1,y0,x2-x1,3 if n!=2 else 4.15,col)
        for x in (x1,x2):
            circle(x,y0,col,6.1,True)
            circle(x,y0,'white',3.4,True)
        label(x1-5,y0,f(a,3),'r',col)
        label(x2 if b==1 else x2+5,y0+8 if b==1 else y0,'1' if b==1 else f(b,3),'c' if b==1 else 'l',col)
    out.extend([r'\end{picture}',r'\endgroup',
        r"\caption{What can be certified on the historical calendar? (A) The worst allowed missing speeds are chosen separately for each curve. Dots show half and full updates. Speed ranges are assumptions in km/s. (B) Each open interval beats holding and fully updating for every permitted assignment of flare labels. The common range is narrow and appears in only one of four periods. Neither panel gives a sampling interval.}",
        r'\Description{On Solar Orbiter the half step stays above zero under the narrower range only. On Parker no positive step is safe over the narrower range. For flares the two open intervals overlap from approximately 0.575 to 0.692.}',r'\label{fig:shares}',r'\end{figure*}'])
    return '\n'.join(out)+'\n'


def render(folder):
    d=Data(folder)
    w,w2=wind(d)
    s=transfer(d)
    k,k2=profiles(d)
    x,x2,intervals=flare(d)
    p=figure(d,intervals)
    raw={'wind':w,'channels':w2,'spacecraft':s,'path':k,'path-detail':k2,'x':x,'x-detail':x2,'shares':p}
    exhibits={'six-'+key+'.tex':value.encode('utf-8') for key,value in raw.items()}
    evidence=dict(tables=d.files,selected=d.items,
                  intervals={k:[list(map(str,q)) if q else None for q in v] for k,v in intervals.items()},
                  exhibits={k:sha(v) for k,v in exhibits.items()})
    return exhibits,evidence


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('reported',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    files,data=render(args.reported)
    args.output.mkdir(parents=True,exist_ok=False)
    for name,blob in files.items():
        (args.output/name).write_bytes(blob)
    (args.output/'exhibits.json').write_bytes((json.dumps(data,sort_keys=True,indent=2)+'\n').encode())
    print(len(files),'displays.',len(data['selected']),'source rows.',data['intervals'][T][-1])


if __name__=='__main__':
    main()

"""Cross-check the six-task manuscript, overlapping schedules and displayed results."""
from collections import Counter
from datetime import datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import csv
import json
from pathlib import Path
import re

import exhibits as ex

need=ex.require
close=ex.close


def load(path):
    return json.loads(path.read_bytes())


def read(path):
    with path.open(encoding='utf-8',newline='') as f:
        return list(csv.DictReader(f))


def schedule(prior,reported):
    choices=read(reported/'choices.csv')
    need(len(choices)==28242,'Number of action pairs')
    linked={}
    for task,name,expected,lead in (
        ('Wind','wind-field',692,72),('psp','solo-to-psp',818,24),('solo','psp-to-solo',522,24)):
        before=read(prior/'calendars'/(name+'-grid.csv'))
        need(len(before)==expected,'Earlier calendar')
        current={}
        for comparator in (ex.BASE,ex.CURRENT):
            found=ex.select(choices,task=task,comparison=comparator)
            keyed={q['issue']:q for q in found}
            need(len(found)==len(keyed)==expected,'Missing or duplicate issue')
            need(set(keyed)=={q['issue_utc'] for q in before},'Issue sets')
            for r in before:
                t=datetime.strptime(r['issue_utc'],'%Y-%m-%dT%H:%M:%SZ')
                need(t.hour==t.minute==t.second==0,'Origin time')
                need((t+timedelta(hours=lead)).strftime('%Y-%m-%dT%H:%M:%SZ')==r['target_utc'],'Earlier target clock')
                need(keyed[r['issue_utc']]['date']==(t+timedelta(days=1)).date().isoformat(),'New 24 h date')
            state={k:(q['date'],q['group'],q['origin'],q['aligned'])for k,q in keyed.items()}
            if current:
                need(current==state,'A change of fallback changed an issue')
            current=state
        counts=dict(Counter(x[2] for x in current.values()))
        need(set(counts)=={'first','replace','hold'},'Origin classes')
        units=len({x[1] for x in current.values()})
        need(units=={'Wind':4,'psp':11,'solo':6}[task],'Groups')
        linked[task]=dict(lead_in_earlier_calendar=lead,new_lead=24,issues=expected,uses=counts,groups=units)
    need(sum(x['issues']for x in linked.values())==2032,'Linked calendars')
    return linked


def fusion(old,new):
    # The earlier table used signed errors (after minus before).
    def rows(table):
        return [r[:-2].split(" & ")for r in table.decode().splitlines()
                if r.count(" & ")==9 and 'Before' not in r]
    prev,current=rows(old),rows(new)
    need(len(prev)==len(current)==8 and b'Gain equals before minus after' in new,'Flux table')
    count=0
    for a,b in zip(prev,current):
        need(a[0]==b[0],'Rule order')
        for j in (3,6,9):
            need(a[j-2:j]==b[j-2:j],'Altered service scores')
            if a[j]=='--':
                need(b[j]=='--','Missing earlier forecast')
                continue
            value=Decimal(b[j].strip('$'))
            need(Decimal(a[j].strip('$'))==-value,'Gain orientation')
            need(abs(Decimal(b[j-2])-Decimal(b[j-1])-value)<=Decimal('0.001'),'Rounding')
            count+=1
    need(count==22,'Flux gain count')
    return count


def content(files):
    main=files['main.tex'].decode()
    alltex='\n'.join(value.decode() for name,value in sorted(files.items())if name.endswith('.tex'))
    need(main.count(r'\begin{thebibliography}')==main.count(r'\appendix')==1,'Manuscript components')
    bibliography=set(re.findall(r'\\bibitem\{([^}]+)\}',main))
    cited={key for group in re.findall(r'\\cite\{([^}]+)\}',alltex) for key in group.split(',')}
    need(bibliography==cited and len(cited)==68,'Reference coverage')
    labels=re.findall(r'\\label\{([^}]+)\}',alltex)
    referenced=set(re.findall(r'\\(?:eq)?ref\{([^}]+)\}',alltex))
    need(len(labels)==len(set(labels)) and set(labels)>=referenced,'Broken cross-reference')
    need(all(v in referenced for v in labels if v.startswith(('fig:','tab:'))),'Unreferenced exhibit')
    inputs=re.findall(r'\\input\{([^}]+)\}',main)
    need(len(inputs)==len(set(inputs)) and set(inputs)=={n for n in files if n.endswith('.tex') and n!='main.tex'},'Displayed components')
    graphics=re.findall(r'\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}',main)
    need(len(graphics)==6 and all(q in files for q in graphics),'Vector figures')
    figures=alltex.count(r'\begin{figure')
    tables=alltex.count(r'\begin{table')
    need(figures==alltex.count(r'\Description{')==8 and tables==33,'Accessible displays')
    return dict(citations=len(cited),figures=figures,tables=tables,labels=len(labels))


def text_checks(main,reported,evidence,timeline):
    d=ex.Data(reported)
    elements={}
    def check(tag,source,*snippets):
        need(tag not in elements and all(k and k in main for k in snippets), (tag,[q for q in snippets if q not in main]))
        elements[tag]=dict(source=source,anchors=list(snippets))
    def prior(tag):
        return evidence["evidence"][tag]['values']
    need(evidence['groups']==21,'Earlier evidence')
    first=d.fetch('wind_service',comparison=ex.BASE,scope='first')
    second=d.fetch('wind_service',comparison=ex.CURRENT,scope='first')
    check('D1 first coverage','second/wind_service, initial/scores',
          f"Only {first['verified']} of the 671 verified", 'contribute '+ex.f(first['contribution']),
          'just '+ex.f(second['contribution']), 'The replacement contribution is identical by design.')
    a=d.fetch('absolute',task='Wind',comparison=ex.BASE,support='nonnegative')
    check('D1 absolute bound','final/absolute, second/wind_limits',
          f"the {a['free']} missing targets",ex.f(a['gain_low'])+' and '+ex.f(a['gain_high'])+r'~nT',
          ex.f(d.fetch('wind_limits',comparison=ex.BASE)['full_upper'],2)+r'$~nT')
    full=d.band('Wind',ex.BASE)
    half=d.band('Wind',ex.BASE,'half')
    check('D1 sampling','final/stress_bands',ex.interval(full),ex.f(half['estimate'])+' '+ex.interval(half))
    keys=('24','72','24_minus_72')
    x,y,g=(d.band('Wind','matched_plasma',q,'complete')for q in keys)
    check('D1 matched increment','final/stress_bands, final/tail',
          ex.f(x['estimate'])+r' at 24~h and '+ex.f(y['estimate'])+r' at 72~h',
          ex.f(g['estimate'])+' '+ex.interval(g),'0.002 is sensitive to Monte Carlo rank',
          ex.f(d.fetch('tail',check='largest_loss_change')['mse_gain']))
    s=prior('D2 signed share')
    close(round(100*float(s[4])/float(s[5]),1),s[3],'Signed share')
    check('D2 coverage','earlier evidence, D2 signed share',f'{int(s[0]):,} targets',s[3]+r'\%',r'85.2\%',r'9.0\%')
    _,mix,within=prior('D2 sensitivity')
    check('D2 coverage change','earlier evidence, D2 sensitivity',
          '$+'+ex.f(mix)+'$ from composition and $+'+ex.f(within)+'$ within states')
    q=prior('D2 two-update test')
    check('D2 paired inputs','earlier evidence, D2 two-update test',ex.f(q[0])+' with Dst',ex.f(q[1])+' with wind',
          ex.f(q[2])+' with both','I='+ex.f(q[3]),f'all {q[4]} second additions')
    x,y,z=prior('D2 entry uncertainty')
    check('D2 whole years','earlier evidence, D2 entry uncertainty','$+'+ex.f(x)+'$',f'$[{ex.f(y)},{ex.f(z)}]$',
          'Ridge favors wind on both pooled events.')
    for task,name in (('solo','Orbiter'),('psp','PSP')):
        r=d.band(task,'read')
        v=d.bounds(task)
        a=d.fetch('absolute',task=task,comparison=ex.BASE,support='real')
        t=d.fetch('transfer_tips',task=task,comparison=ex.BASE,version='standard')
        observed=d.band(task,ex.BASE)
        check('D3 reading '+name,'final/stress_bands, final/fractions',
              f"{float(r['estimate']):,.0f} "+ex.interval(r,d=0)+f" on {name} ({r['verified']}",
              f"{observed['verified']} of {v['scheduled']} {name}")
        need(int(t['free'])==int(a['free']) and int(t['affected'])==int(v['affected']),'Affected targets')
    base=d.bounds('solo')
    wide=d.bounds('solo',version='wide')
    check('D3 support','final/fractions, second/transfer_tips',
          f"{float(base['half_low']):,.0f}",ex.f(base['safe_boundary'],4),ex.f(wide['safe_boundary'],4),
          '48 of 62 active missing targets','two of 44 on PSP','five of eleven orbit deletions')
    need(float(wide['half_low'])<0 and float(d.bounds('psp')['safe_boundary'])<0,'Transfer exceptions')
    t=timeline['counts']
    check('D4 and D5 copies','earlier message ledger, reproduced in trace.json',
          f"{t['slots']:,} nominal slots",f"{t['objects']:,} archived objects",f"{t['cells']:,} numerical cells",
          f"{t['schedule']:,} opportunities",r'35\% and 55\%')

    p=dict(comparison='P1',scope='calendar',period=ex.T,verifier='gfz')
    peaks,flat=(d.fetch('kp_events',**p,method=name,unit='day')for name in ('issued','mean'))
    phase=d.fetch('phase_warnings',**p,shift=0)
    need(int(flat['hits'])==8 and int(flat['false_alarms'])==7,'Flat warnings')
    check('D4 warnings','second/kp_events, final/phase_warnings',
          peaks['events']+' days reaching Kp 5',peaks['hits']+' with '+peaks['false_alarms']+' false alarms',
          'eight with seven false alarms','all '+phase['warnings']+' three-hour warnings',
          phase['hits']+' hits against a mean of '+phase['expected_hits'])
    k=d.band('Kp','P1','mse_gain','vs_flat',ex.T)
    q=d.band('Kp','P1','gain','total',ex.T)
    check('D4 profile and cycle','final/stress_bands, final/transport',ex.interval(k),'uncertain $'+ex.f(q['estimate'])+'$',
          '$+0.0027$ and $-0.0026$','3392/28529')
    need(float(q['low'])<0<float(q['high']) and float(k['high'])<0,'Different comparisons')
    for yy in (ex.T,'2026-Q3'):
        row=d.fetch('transport',period=yy,scope='calendar',reference='flat')
        close(row['beta'],3392/28529,'Frozen amplitude')
        need(ex.f(row['gain'],4) in main,'Out-of-period profile gain')
    paths=[]
    for k in (ex.DSF,ex.PRE):
        line=d.bounds('X',k,'wide',ex.T)
        tip=d.fetch('x_tips',comparison=k,period=ex.T,version='wide')
        service=d.fetch('utility',comparison=k,period=ex.T,version='wide',step='full')
        trials=10000*int(service['days'])
        need(int(tip['denominator'])==trials and tip['free']=='34' and tip['affected']=='7','Label count')
        if k==ex.DSF:
            need(tip['min_flips']=='2' and int(tip['best_with_one_fewer'])>0>=int(tip['attained']),'Two changed labels')
        else:
            need(tip['min_flips']=='' and int(tip['endpoint'])>0,'Positive label lower bound')
        low,high,movement=(Fraction(round(float(line[u])*trials),trials)for u in ('gain_low','gain_high','movement'))
        t=Fraction(3,5)
        paths.extend([t*low+t*(1-t)*movement,(1-t)*(t*movement-high)])
    check('D5 costs','final/utility',*(str(round(float(service[q])*100))+r'\%'for q in ('high_worse','nominal_better','nominal_worse')))
    check('D5 label sets','second/x_tips, final/fractions, final/shared',
          '34 days','Seven affect each comparison','Two label changes','8257/14368','1419/2051',ex.f(min(paths),7),
          'No common interval exists in the other three periods.')
    shared=d.fetch('shared',period=ex.T,version='wide')
    check('D5 paired controls','final/shared',ex.interval(shared,scale=1000),
          ex.interval(shared,keys=('separate_low','separate_high'),scale=1000),
          'both gains and their difference include zero')
    for v in (d.band('X','48_24',period=ex.T),d.band('X',ex.PRE,period=ex.T),
              d.band('X','PRE_minus_DSF','brier_gain_difference','shared',ex.T)):
        need(float(v['low'])<0<float(v['high']),'No sampling claim')
    a,b,c,e=prior('D6 adoption and fitting')
    check('D6 pairing','earlier evidence, D6 adoption and fitting',a+' solar flux units','forecast gives '+b,'from '+c+' to '+e)
    x,y=prior('D6 numerical revision')
    check('D6 substitution','earlier evidence, D6 numerical revision',x[0]+' and '+y[0]+' days',
          x[2]+' and '+y[2]+r'~sfu','Count zero difference when substitution is impossible.')
    f1,f2=prior('D6 93-contrast controls')[0]
    check('D6 fitting','earlier evidence, D6 93-contrast controls, Table of fixed policies',
          '$'+ex.f(f1)+'$ and $+'+ex.f(f2)+'$','Fixed saves 0.535','matches Split on 889 days','93-contrast family',
          'We cannot infer equivalence or a gain from continued fitting')
    g=prior('Joint and individual reversals')[1]
    check('D6 delivery','earlier evidence, Joint and individual reversals',f"{int(g['episodes']):,} decision dates",
          g['eligible']+' can','74 to '+g['max_separate'],r'\textbf{'+g['minimum']+'}', '506,521 intervals')
    h=prior('Calendar and effect size')[-1]
    check('D6 uncertainty and effect size','earlier evidence, Calendar and effect size', 'cost to '+h['relaxed_fields'],
          'requires '+h['every_field'],'minimum to '+h['exceed_10'],'892 days')
    proof=prior('Participant certificate')
    check('Joint entrant','earlier evidence, Participant certificate',
          f"{proof['ceiling']:,}",f"{proof['lower']:,}",f"list of {proof['minimum']}", '22, 25 and 123')
    bulletin=prior('Shared SWPC bulletin')
    check('Shared file','earlier evidence, Shared SWPC bulletin',
          f"{bulletin[1]['delay']} seconds",ex.f(bulletin[1]['gap_thirds_percent2'][0]/24),
          ex.f(-bulletin[1]['gap_thirds_percent2'][1]/10000,4),
          'four at IEM and six at NCEI')
    check('Clock and access limits','article scope',
          '15:09:54 UTC','15:28:13 UTC','2,032 current issue keys','We have no receiver log or prospective results.',
          'These results cannot support autonomous warnings.',r'\section*{Use of Generative AI}',
          r'\verb|python -IBS check.py out|',r'\verb|python -IB check.py rerun --mode replay|')
    return elements


def audit(files,previous,prior,reported,earlier,trace,build):
    result=content(files)
    need(set(files)==set(previous)|set(build) and set(previous).isdisjoint(build),'Source file roster')
    need({k for k in previous if previous[k]!=files[k]}=={'main.tex','README.md','conditional-fusion.tex','figures/joint.pdf'},
         'Unexpected change to prior material')
    # Only the no-op font setup of an inherited vector plot changed.
    # Pin both complete files, since there is no PDF renderer in this checker.
    old='d39aed73e0c1f0c495e8563d1175901d7636e97913e0a6596f7bfb9a340dde61'
    new='a046b6492c3930d2d5924a0a7ae270427aa2df85ebf455187badd86fecca408d'
    figure='figures/joint.pdf'
    need(sha256(previous[figure]).hexdigest()==old and sha256(files[figure]).hexdigest()==new,
         'Wrong edition of the inherited joint-delay figure')
    for key,data in build.items():
        need(data==files[key], 'Changed generated display '+key)
    result['oriented_flux_gains']=fusion(previous['conditional-fusion.tex'],files['conditional-fusion.tex'])
    result['schedules']=schedule(prior,reported)
    result['claims']=text_checks(files['main.tex'].decode(),reported,load(earlier/'evidence.json'),trace)
    result['generated_displays']=len(build)
    result['new_source_files']=len(files)
    return result

"""Two historical domains through the same three CSVs. All timestamps here are archive clocks."""
from portable import Path, inputs, seal, digest, evaluate, prepare, FIELDS, need, csv, json
from intervals import intervals, disconnected
from datetime import date
from zipfile import ZipFile
import sys
from feeds import ledger, rows, table, save

RECORDS='caae96368b06266abff10c6b421e4a7b508e170b20a700dbab0b82d39de03ecb'


def put(root,kind,items):
    with (root/(kind+'.csv')).open('x',encoding='utf-8',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(FIELDS[kind].split(','))
        w.writerows(items)


def convert_gb(archive,tmp):
    need(digest(archive)==RECORDS,'pinned Records archive')
    with ZipFile(archive) as z:
        z.extractall(tmp/'records')
    sys.path.insert(0,str(tmp/'records'))
    import issue, records
    issued=tmp/'issued'
    issue.issue(issued)
    root=tmp/'demand'
    root.mkdir()
    records.credit(root)
    schedule,choices,targets=[],[],{}
    for t in rows(issued/'candidates.csv'):
        if t['day']<'2022-01-01':
            continue
        day,lead=t['day'],t['lead']
        k=day+'/'+lead
        target=issue.stamp(issue.london_start(date.fromisoformat(t['target'])))
        targets[t['target']]=target
        back=t['fallback_mw']
        for j,pair in enumerate(filter(None,t['history'].split('|')),1):
            when,val=pair.split('=')
            if when[:10]<'2022-01-01':
                back=val
                break
            choices.append((k,j,when[:10],when,when,val))
        need(t['fallback_ready']<=t['deadline'] and t['lagged']<=t['deadline'],'late GB')
        schedule.append((k,t['deadline'],target,lead,t['lagged_mw'],back))
    put(root,'schedule',schedule)
    put(root,'options',choices)
    pin=seal(root)
    data=records.parse(records.source_data(['INDO.csv'])['INDO.csv'])
    put(root,'truth',[(targets[str(r['day'])],r['peak']) for r in issue.daily(data)
                      if str(r['day']) in targets and r['peak']!=''])
    return root,pin


def convert_kp(data,work,tmp):
    root=tmp/'kp'
    root.mkdir()
    times={t['file']:max(t['scheduled_utc'],t['issued_utc'])
           for t in rows(data/'experiments/kp/data/updates.csv')}
    schedule,opts,targets=[],[],set()
    for h in [24,48]:
        for t in json.loads((work/f'header-{h}.json').read_bytes()):
            if not t['issue'].startswith('2025'):
                continue
            k=t['issue']+'/'+str(h)
            # Canonicalize only the portable CSV copy across platform math libraries.
            ref=format(t['matched'],'.12f')
            schedule.append((k,t['issue'],t['target'],h,ref,ref))
            targets.add(t['target'])
            for j,(name,slot,pred) in enumerate(t['options'],1):
                opts.append((k,j,name,slot,times[name],format(pred,'.12f')))
    put(root,'schedule',schedule)
    put(root,'options',opts)
    pin=seal(root)
    book=ledger(data,work)
    lookup={t['target']:int(t['truth']) for h in (24,48) for t in book['2025','header',h]}
    need(targets==set(lookup),'Kp coverage')
    put(root,'truth',sorted(lookup.items()))
    return root,pin


def main(work,tmp):
    tmp.mkdir(parents=True)
    dest=tmp/'results'
    dest.mkdir()
    data=work/'data'
    kp,kpin=convert_kp(data,work,tmp)
    for b in (1,2):
        r=evaluate(kp,33,b,'brier','equal',pin=kpin)
        actual=[t for t in rows(work/'grid/curves.csv') if
                (t['clock'],t['period'],t['sample'],t['policy'],t['adjacency'],t['rate'],t['segments'])==
                ('header','2025','scheduled','chain','eligible','5',str(b))]
        need(len(actual)==1 and r['versions']==664 and r['verified']==5320,'Kp')
        for k,q in [('minimum','shared'),('nominal','nominal'),('separate','separate'),('additive','additive')]:
            need(abs(r[k]*1000-float(actual[0][q]))<1.1e-5,'Kp re-encoding '+q)
        save(dest/f'kp{b}.json',r)
        print('Kp',b,r['nominal'],r['minimum'],flush=True)
    gb,pin=convert_gb(data/'horizon/SpaceWx-Bench-Records.zip',tmp)
    for b in (1,2):
        r=evaluate(gb,14,b,pin=pin)
        need((r['versions'],r['verified'],r['scheduled'])==(1461,17484,17532)
             and round(r['nominal'],2)==56.30,'GB')
        save(dest/f'gb{b}.json',r)
        print('GB',b,r['nominal'],r['minimum'],flush=True)
    *_,den,pp,p=prepare(gb,'mae','pooled',pin)
    caps=[14,73,146]
    entries=intervals(p,caps)
    entries.update(intervals(p,caps,unrestricted=True))
    out=[]
    for (k,b),(value,ids) in entries.items():
        if k==14 and b in (1,2):
            need(value==json.loads((dest/f'gb{b}.json').read_bytes())['exact_ratio'][0],'GB replay')
        out.append(dict(cap=k,segments=b,used=len(ids),nominal=f'{p.gain/den:.9f}',
                        minimum=f'{value/den:.9f}',mask='|'.join(p.reports[i] for i in ids)))
        print(k,b,value/den)
    table(dest/'demand.csv',out)


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]))

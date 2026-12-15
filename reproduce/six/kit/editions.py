"""Reproduce the manuscript's edition comparison from the archived forecast-only ledger."""
from collections import Counter
from datetime import datetime, timedelta
from hashlib import sha256
from io import BytesIO, StringIO
from zipfile import ZipFile
import argparse
import csv
import json
from pathlib import Path

PACKAGE="82758238e08bc5256cd7b68f0220441fef096d10fe22f120f82f98e7027b4fb4"
MESSAGES="434f21c5cb2a3c648c80f9a054fa2591671dde2f590a42666ed8888d7f5a273e"
BEGIN=datetime(2023,1,1)
END=datetime(2026,10,1)
LIMIT=datetime(2026,12,13,15,9,54)
WATCH=("2025-05-31T12:30:00Z","2025-11-11T12:30:00Z")
DAY=timedelta(days=1)


def need(test,why):
    if not test:
        raise ValueError(why)


def pick(blob,*keys):
    for key in keys:
        with ZipFile(BytesIO(blob)) as z:
            need(z.namelist().count(key)==1,key)
            blob=z.read(key)
    return blob


def editions(archive):
    data=archive.read_bytes()
    need(sha256(data).hexdigest()==PACKAGE,"Expected the pinned earlier module")
    first=pick(data,'SpaceWx-Bench-Article.zip','SpaceWx-Bench-Joint.zip','inputs.zip','messages.csv')
    second=pick(data,'SpaceWx-Bench-Direction.zip','data/joint/inputs.zip','messages.csv')
    need(first==second and sha256(first).hexdigest()==MESSAGES,"Two ledgers must agree")
    return list(csv.DictReader(StringIO(first.decode('utf-8'))))


def stamp(t):
    return t.isoformat(timespec='seconds')+'Z'


def parse(s):
    t=datetime.strptime(s,'%Y-%m-%dT%H:%M:%SZ')
    need(stamp(t)==s and t<=LIMIT,'Time outside the source lock')
    return t


def records(rows):
    # The target day admits two nominal slots on each of the two previous days.
    slots,targets=set(),set()
    for day in (BEGIN+j*DAY for j in range((END-BEGIN).days)):
        for k in (1,2):
            slots.update(stamp(day-k*DAY+timedelta(hours=h,minutes=30)) for h in (0,12))
        targets.add(('D5',day))
        targets.update(('D4',day+timedelta(hours=h)) for h in range(0,24,3))
    checks=Counter()
    trace=[]
    for idx,r in enumerate(rows,1):
        time=max(parse(r['issued_utc']),parse(r['stamp_utc']))
        slot=r['scheduled_utc']
        numerical={k for k in r if k.startswith(('d1_', 'd2_'))}
        need(len(numerical)==18,"Two days per object")
        if not slot:
            need(not any(r[k] for k in numerical),'Values on unassigned object')
            checks['unassigned']+=1
            continue
        need(slot in slots,'Unexpected nominal date')
        date=parse(slot).replace(hour=0,minute=0)
        for k in (1,2):
            for field in ['kp%02d'%h for h in range(0,24,3)]+['r3']:
                raw=r['d%d_%s'%(k,field)]
                q=('D5',date+k*DAY) if field=='r3' else ('D4',date+k*DAY+timedelta(hours=int(field[-2:])))
                need(bool(raw)==(q in targets),'Different target support')
                if raw:
                    need(0<=int(raw)<=(27 if q[0]=='D4' else 100),'Domain')
                    checks['cells']+=1
        if slot in WATCH:
            deadline=parse(slot)+timedelta(minutes=5)
            trace.append(dict(index=idx,slot=slot,deadline=stamp(deadline),archive=r['archive'],file=r['member'],
                 source_sha256=r['sha256'],issued=r['issued_utc'],archive_time=r['stamp_utc'],ready=stamp(time),
                 eligible=time<=deadline,target=stamp(date+2*DAY),kp_thirds=int(r['d2_kp00']),r3_percent=int(r['d2_r3'])))
    counts=dict(slots=len(slots),targets=len(targets),schedule=4*len(targets),objects=len(rows),**checks)
    need(counts==dict(slots=2740,targets=12321,schedule=49284,objects=4243,unassigned=5,cells=76230),'Panel sizes')
    trace.sort(key=lambda r:(r['slot'],r['ready'],r['archive']))
    expected=[('iem',True,10,15),('ncei',False,23,15),('iem',False,23,15),
              ('iem',True,13,35),('ncei',False,20,55)]
    need([(r['archive'],r['eligible'],r['kp_thirds'],r['r3_percent'])for r in trace]==expected,'Version check')
    return dict(counts=counts,examples=trace,ledger=MESSAGES)


def display(result):
    text=[r'\begin{table}[t]',
        r'\caption{Two 2025 slots at 12:30 UTC. Only the first row in each group qualifies by 12:35. Values refer to the second forecast day, with Kp shown to two decimal places for the first three hours. Late values are shown solely to diagnose a join on filenames.}',
        r'\label{tab:edition}',r'\centering\footnotesize\setlength{\tabcolsep}{1.5pt}',
        r'\begin{tabular*}{\columnwidth}{@{\extracolsep{\fill}}llllrr@{}}',
        r'\toprule',r'Slot date & Copy & Printed & Archive & Kp & R3+\\',r'\midrule']
    last=None
    for r in result['examples']:
        if r['slot']!=last and last is not None:
            text.append(r'\midrule')
        kp=f'{r["kp_thirds"]/3:.2f}'
        date='31 May' if r['slot']==WATCH[0] else '11 Nov'
        # IEM supplies a WMO minute. NCEI supplies an HTTP timestamp in seconds.
        end=16 if r['archive']=='iem' else 19
        text.append(' & '.join((date if r['slot']!=last else '',r['archive'].upper(),r['issued'][11:16],
                                r['archive_time'][11:end],kp,str(r['r3_percent'])+r'\%'))+r'\\')
        last=r['slot']
    text.extend([r'\bottomrule',r'\end{tabular*}',r'\end{table}'])
    return ('\n'.join(text)+'\n').encode('utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('module',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    proof=records(editions(args.module))
    args.output.mkdir(parents=True,exist_ok=False)
    (args.output/'trace.json').write_bytes((json.dumps(proof,sort_keys=True,indent=2)+'\n').encode())
    (args.output/'six-editions.tex').write_bytes(display(proof))
    print(proof['counts'])


if __name__=='__main__':
    main()

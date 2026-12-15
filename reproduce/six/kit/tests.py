"""Run inside check.py. Exercise changes that leave well-formed, plausible-looking inputs."""
from copy import deepcopy

import crosscheck
import editions
import exhibits


def probe(files,previous,prior,reported,earlier,trace,figures,doc):
    seen=[]

    def reject(name,fn):
        try:
            fn()
        except ValueError:
            seen.append(name)
        else:
            raise ValueError('Test incorrectly passed: '+name)

    def attempt(changed):
        crosscheck.audit(changed,previous,prior,reported,earlier,trace,figures)

    bad=dict(files)
    bad['figures/joint.pdf']=previous['figures/joint.pdf']
    reject('old unembedded font setup',lambda:attempt(bad))
    bad=dict(files)
    bad['figures/joint.pdf']+=b'% changed\n'
    reject('changed vector asset',lambda:attempt(bad))
    for key in sorted(figures):
        candidate=dict(files)
        candidate[key]=b'% Unexpected edit to generated material\n'+files[key]
        reject('edited '+key,lambda:attempt(candidate))
    bad=dict(files)
    bad['conditional-fusion.tex']=previous['conditional-fusion.tex']
    reject('old sign convention',lambda:attempt(bad))
    bad=dict(files)
    bad['conditional-fusion.tex']=files['conditional-fusion.tex'].replace(b'$-0.477$',b'$+0.477$')
    reject('wrong sign for direct adoption',lambda:attempt(bad))
    bad=dict(files)
    bad['main.tex']=bad['main.tex'].replace(b'\\input{six-wind.tex}',b'')
    reject('omitted first-coverage table',lambda:attempt(bad))
    main=files['main.tex'].decode('utf-8')
    evidence=crosscheck.load(earlier/'evidence.json')
    for name,data in sorted(doc['claims'].items()):
        key=max(data['anchors'],key=len)
        changed=main.replace(key,'[redacted]')
        reject('missing passage '+name,lambda:crosscheck.text_checks(changed,reported,evidence,trace))
    # Use the already verified, included ledger in the parent edition.
    blob=(prior/'SpaceWx-Bench-Direction.zip').read_bytes()
    from io import StringIO
    import csv
    rows=list(csv.DictReader(StringIO(editions.pick(blob,'data/joint/inputs.zip','messages.csv').decode())))
    records=editions.records(rows)
    exhibits.require(records==trace,'Edition test fixture')
    late=records['examples'][1]
    earlier_copy=records['examples'][0]
    wrong=deepcopy(rows)
    wrong[late['index']-1]['stamp_utc']=earlier_copy['archive_time']
    wrong[late['index']-1]['issued_utc']=earlier_copy['issued']
    reject('rewound later edition',lambda: editions.records(wrong))
    absent=deepcopy(rows)
    absent[earlier_copy['index']-1]['d2_kp00']=''
    reject('missing bin inside report',lambda: editions.records(absent))
    reject('duplicate source object',lambda: editions.records(rows+rows[:1]))
    need=exhibits.require
    need(len(doc['claims'])==25 and len(seen)==42 and len(set(seen))==42,'Test case count')
    return seen

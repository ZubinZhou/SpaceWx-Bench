"""Audit this paper and the two immutable modules. Use CPython 3.11 -IBS for audit, -IB for replay."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import stat
import subprocess
import sys
from zipfile import ZipFile


HERE=Path(__file__).resolve().parent
PRIOR='SpaceWx-Bench-Submission.zip'
FRACTIONS='SpaceWx-Bench-Fractions.zip'
PDF='SpaceWx-Bench-KDD-2027-preview.pdf'
SOURCE='SpaceWx-Bench-KDD-2027-Overleaf.zip'
LOCKS={
    PRIOR:'82758238e08bc5256cd7b68f0220441fef096d10fe22f120f82f98e7027b4fb4',
    FRACTIONS:'934f89b5fb99b39b553f2b044c04e5bb97e5aa68e60e1818dca6c1c719dcacb4',
}
EXPECTED={
    'audit':'50e9a2cfa52c0bc20bf3e2e29dd6ddb70f9b4b07cf4709cb68eb9e14fb3fbefa',
    'replay':'8f592ba62b3e86fe469a2ae4c2a42a2f980051e57cfc413ae198e145aca02252',
    'fractions':'7d8bc49068ef385f533cc0fa123675a006ec7b468d6ff801cd42e166be9652bc',
}
ROOT_FILES={'check.py','crosscheck.py','editions.py','exhibits.py','README.md','EVIDENCE.md','LICENSE','SOURCES.md',
            'requirements.txt','tests.py','docs/UPDATE-SOURCES.md',PDF,SOURCE,PRIOR,FRACTIONS}


def need(value,why):
    if not value:
        raise ValueError(why)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def save(path,obj):
    with path.open('xb') as stream:
        stream.write((json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=True)+'\n').encode('ascii'))


def safe(name):
    parts=name.split('/')
    need(all(p and p not in ('.','..') and not p.endswith(('.',' '))and not any(s in p for s in ('\\','\x00',':')) for p in parts),'Unsafe member')
    return Path(*parts)


def members(archive,count):
    with ZipFile(archive)as z:
        paths=z.namelist()
        need(len(paths)==count==len({v.casefold() for v in paths}), 'Unexpected or duplicate ZIP member')
        for info in z.infolist():
            safe(info.filename)
            need(not stat.S_ISLNK(info.external_attr>>16),'Links are not package inputs')
        return {n:z.read(n) for n in sorted(paths)}


def extract(source,out,count):
    need(digest(HERE/source)==LOCKS[source],'Changed study')
    out.mkdir()
    for name,blob in members(HERE/source,count).items():
        dest=out/safe(name)
        dest.parent.mkdir(parents=True,exist_ok=True)
        with dest.open('xb')as f:
            f.write(blob)


def check_inputs(root=HERE):
    table=load(root/'MANIFEST.json')
    need(table['edition']=='six-20261215' and table['inputs']=={
        'prior_record':'4edda84f394ad9eabc66e0a3a1aa0be8c4f558e0',
        'code':'4c31bd038af6b959370e99e529b72c06a7541a38',
        'materials':'921fc68f6a14cd3ef5465f0f069eca12176c2866'},'Edition mismatch')
    items=table['files']
    need(set(items)==ROOT_FILES and items.items()>=LOCKS.items(),'Package inventory')
    for k,v in items.items():
        path=root/safe(k)
        need(path.is_file() and path.resolve().is_relative_to(root) and digest(path)==v,'Changed package member '+k)
    return digest(root/'MANIFEST.json')


def run(script,*args,numeric=False):
    env={k:v for k,v in os.environ.items() if k.upper()not in {'PYTHONHOME','PYTHONPATH'}}
    for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS'):
        env[k]='1'
    subprocess.run([sys.executable,'-IB' if numeric else '-IBS',script,*args],env=env,check=True)


def check_additional(four,work,active):
    code=four/'experiments/fractions'
    reported=four/'reported'
    run(code/'regroup.py',reported/'groups.csv',work/'sums','--results',reported/'final')
    totals=load(work/'sums/groups_check.json')
    need(totals=={'bounds':254,'columns':72,'groups':429},'Group reconstruction')
    run(code/'test_cases.py')
    run(code/'certificate.py','seal',code/'example/pair.csv',work/'sealed.json')
    for loss in ('squared','absolute'):
        run(code/'certificate.py','verify',code/'example/pair.csv',work/'sealed.json',code/'example/limits.csv',
            work/(loss+'.json'),'--metric',loss)
    control=load(work/'squared.json')['result']
    need(control['interior_beats_both']==['2/9','7/9'] and control['half_low']=='5/48'
         and control['finish_high']=='-5/48','Fraction example')
    record=dict(grouped=totals,example=control,mode='stored bands',physical_resampling='stored maxima')
    if active:
        run(four/'check.py',work/'replay',numeric=True)
        result=work/'replay/receipt.json'
        need(digest(result)==EXPECTED['fractions'],'Different four-task numerical receipt')
        record.update(mode='numerical',numerical=load(result),receipt=digest(result))
    return record


def main(out,mode):
    need(sys.version_info[:2]==(3,11) and sys.implementation.name=='cpython','Use CPython 3.11')
    active=mode=='replay'
    need(sys.flags.isolated and sys.dont_write_bytecode and (not active or not sys.flags.no_site),
         'Use -IBS for audit or -IB for replay')
    manifest=check_inputs()
    sys.path.insert(0,str(HERE))
    import crosscheck,editions,exhibits,tests
    out=out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    prior=out/'prior'
    study=out/'study'
    earlier=out/'earlier'
    extract(PRIOR,prior,22)
    extract(FRACTIONS,study,112)
    need(digest(HERE/'requirements.txt')==digest(prior/'requirements.txt')==
         digest(study/'experiments/fractions/requirements.txt'),'Dependency version mismatch')
    print('1/4  Checking earlier studies, models and certificates',flush=True)
    run(prior/'check.py',earlier,'--mode',mode,numeric=active)
    previous=digest(earlier/'complete.json')
    need(previous==EXPECTED[mode],'Earlier module changed')
    print('2/4  Checking the four studies and independent prediction interface',flush=True)
    work=out/'four'
    work.mkdir()
    record=check_additional(study,work,active)
    print('3/4  Matching the issue calendars and regenerating the displays',flush=True)
    reported=study/'reported'
    figures,details=exhibits.render(reported)
    save(out/'display-rows.json',details)
    trace=editions.records(editions.editions(HERE/PRIOR))
    save(out/'trace.json',trace)
    figures['six-editions.tex']=editions.display(trace)
    box=out/'tables'
    box.mkdir()
    for key,blob in figures.items():
        with (box/key).open('xb')as target:
            target.write(blob)
    if active:
        proof=load(work/'replay/labels/summary.json')
        common={v['period']:v['intersection'] for v in proof['common'] if v['version']=='wide'}
        need({k:v[2]for k,v in details['intervals'].items()}==common,'Model API disagrees with table bounds')
        need(len(proof['services'])==16,'Service and verification variants')
    files=members(HERE/SOURCE,46)
    old=members(prior/SOURCE,37)
    doc=crosscheck.audit(files,old,prior,reported,earlier,trace,figures)
    print('4/4  Testing text, evidence and failure cases',flush=True)
    negative=tests.probe(files,old,prior,reported,earlier,trace,figures,doc)
    save(out/'article.json',doc)
    save(out/'rejections.json',negative)
    need(manifest==check_inputs(),'Changed inputs')
    save(out/'environment.json',dict(platform=platform.system(),architecture=platform.machine(),python=platform.python_version(),mode=mode))
    result=dict(edition='six-20261215',status='verified',mode=mode,manifest=manifest,previous=previous,four=record,
                generated=len(figures),claim_groups=len(doc['claims']),cross_checks=len(negative),
                schedules=doc['schedules'],source=digest(HERE/SOURCE),pdf=digest(HERE/PDF),
                records={k:digest(out/k) for k in ('trace.json','display-rows.json','article.json','rejections.json')})
    save(out/'complete.json',result)
    print('Verified',mode,out/'complete.json')
    print('Receipt SHA-256',digest(out/'complete.json'))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out',type=Path)
    ap.add_argument('--mode',choices=('audit','replay'),default='audit')
    config=ap.parse_args()
    main(config.out,config.mode)

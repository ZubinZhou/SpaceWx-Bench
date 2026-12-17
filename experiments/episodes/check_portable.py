"""Small reproducible checks. Only synthetic examples and local files."""
import tempfile
from pathlib import Path
from example_data import example
from portable import evaluate, seal, inputs, need
from display_report import render


def main():
    total=0
    with tempfile.TemporaryDirectory() as temp:
        d=Path(temp)/'clinic'
        example(d)
        key=seal(d)
        a=evaluate(d,2,1,pin=key)
        b=evaluate(d,2,2,pin=key)
        need((a['scheduled'],a['verified'],a['minimum'],b['minimum'])==(10,9,2/9,-6/9)
             and a['passed'] and not b['passed'] and b['lost']==['batch-1','batch-4'],'worked example')
        need(not evaluate(d,0,0,threshold=2)['passed'] and evaluate(d,0,0,loss='mse')['minimum']==4
             and evaluate(d,2,0)['minimum']==2 and abs(evaluate(d,2,2,mode='equal')['minimum']+.7)<1e-10,'boundaries')
        truth=d/'truth.csv'
        truth.rename(d/'unseen')
        inputs(d,'mae')
        need(seal(d)==key,'issuance uses labels')
        (d/'unseen').rename(truth)
        for name,old,new in [
            ('options','batch-1','batch-2'),('options','batch-1,2025-01-01','batch-1,2025-01-05'),
            ('options','batch-1,2025-01-01T00:00:00Z,2025-01-01','batch-1,2025-01-01T00:00:00Z,2025-01-02'),
            ('options','1-1,1,','1-1,2,'),('options','3-1,2,','3-1,1,'),('options','1-1,1,','x,1,'),
            ('options','batch-2','extra'),('options',',10',',NaN'),('schedule',',1d,12',',1d,inf'),
            ('schedule','1-1,','1-2,'),('schedule','T00:00:00Z','T00:00:00'),
            ('schedule','2025-01-02','2024-01-02'),('truth','2025-01-02','2025-01-03'),
            ('truth','2025-01-02','2025-01-08'),('truth','observed','bad')]:
            f=d/(name+'.csv')
            olddata=f.read_bytes()
            f.write_bytes(olddata.replace(old.encode(),new.encode(),1))
            try:
                evaluate(d,1,1)
            except ValueError:
                total+=1
            else:
                raise RuntimeError((name,old,new))
            f.write_bytes(olddata)
        for bad in [dict(pin='bad'),dict(loss='brier'),dict(threshold=-1),dict(mode='x')]:
            try:
                evaluate(d,1,1,**bad)
            except ValueError:
                total+=1
            else:
                raise ValueError(bad)
        f=d/'options.csv'
        f.write_bytes(f.read_bytes().replace(b'batch-1',b'<img onerror=x>'))
        need('<img' not in render(evaluate(d,2,2)) and '&lt;img' in render(evaluate(d,2,2)),'HTML escaping')
        opts=f.read_bytes().splitlines(keepends=True)
        f.write_bytes(b''.join(s for s in opts if not s.startswith(b'1-1,')))
        need(evaluate(d,2,2)['no_version']==1,'decision without forecast')
    print('Portable example, chronology, labels, fixed input, HTML. Invalid inputs rejected:',total)


if __name__=='__main__':
    main()

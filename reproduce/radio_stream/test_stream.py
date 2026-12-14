"""Prove request order with synthetic rows, then exercise the failure paths."""
import csv
import io
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stream import KEY, PAST, allowed, reply, talk

TASK={"arm":"base","cutoff":"2023-12-05T00:00:00Z","older":False}


def step(day):
    r=dict(x="134",pair="1",latest_release=f"2024-01-{day:02d}T22:00:59Z",lead="21",
           decision_utc=f"2024-01-{day:02d}T23:00:00Z",target_utc=f"2024-01-{day+1:02d}T20:00:00Z")
    for k in PAST:
        r[k]="0"
        r[k+"_absent"]="0"
    return r


def result(row):
    return dict(key=[row[k] for k in KEY],as_of_utc=row["latest_release"],prediction=132)


def need(yes):
    if not yes:
        raise AssertionError("Issue-by-issue invariant")


class Partner:
    def __init__(self):
        self.state="new"
        self.sent=[]
        self.replies=0

    def write(self,line):
        need(self.state in ("new","ack"))
        self.sent.append(json.loads(line))
        self.state="pending"

    def flush(self):
        need(self.state=="pending")
        self.state="flushed"

    def readline(self,n):
        need(self.state=="flushed")
        self.state="ack"
        self.replies+=1
        if self.replies==1:
            need(self.sent==[dict(task=TASK,train=[])])
            return '{"ready":true}\n'
        need(self.sent[-1]==step(self.replies-1))
        return json.dumps(result(self.sent[-1]))+"\n"

    def close(self):
        need(self.state=="ack")
        self.state="closed"

    def read(self,n):
        need(self.state=="closed")
        return ""


def run():
    channel=Partner()
    written=io.StringIO()
    def ordered():
        for day in range(1,5):
            need(channel.replies==day and channel.state=="ack")
            yield step(day)
            need(len(written.getvalue().splitlines())==day)
    n=talk(channel,channel,TASK,[],ordered(),21,csv.writer(written))
    need(channel.replies==5 and n==4)
    r=step(1)
    base=result(r)
    def attempt(why,fn):
        try:
            fn()
        except ValueError:
            refused.append(why)
        else:
            raise AssertionError(why)
    refused=[]
    for name,fields in (
            ("future clock",dict(latest_release=r["target_utc"])),
            ("hidden step",dict(step="10")),
            ("test target",dict(observed="111")),
            ("unoffered forecast",dict(old1="2")),
            ("sibling",dict(other2="2"))):
        attempt(name,lambda:allowed(dict(r,**fields),TASK,False,21))
    attempt("label at cutoff",lambda:allowed(dict(step(1),target_utc="2023-12-04T20:00:00Z",
            latest_release="2023-12-03T22:00:59Z",decision_utc="2023-12-03T23:00:00Z",
            observed="133",label_release=TASK["cutoff"]),TASK,True,21))
    def send(changes,item=r):
        return reply(json.dumps(dict(base,**changes))+"\n",item)
    need(send({})[-1]=="132.000000000000")
    for name,changes in [
            ("next answer",dict(key=result(step(2))["key"])),
            ("future cutoff",dict(as_of_utc=r["target_utc"])),
            ("early cutoff",dict(as_of_utc=TASK["cutoff"])),
            ("nan",dict(prediction=float("nan"))),
            ("boolean",dict(prediction=True)),
            ("extra",dict(extra=1))]:
        attempt(name,lambda:send(changes))
    attempt("fallback",lambda:send({},dict(r,pair="0")))
    dup=json.dumps(base)[:-1]+',"prediction":135}\n'
    attempt("duplicate field",lambda:reply(dup,r))
    attempt("truncated line",lambda:reply(json.dumps(base),r))
    for label,items,extra in (("duplicate issue",[r,r],""),("reverse",[step(2),r],""),("extra answer",[r],"x")):
        fake=io.StringIO('{"ready":true}\n'+"".join(json.dumps(result(x))+"\n" for x in items)+extra)
        attempt(label,lambda:talk(fake,io.StringIO(),TASK,[],iter(items),21,csv.writer(io.StringIO())))
    need(len(refused)==18)
    print(json.dumps(dict(confirmed_issues=n,rejections=refused),sort_keys=True))


if __name__=="__main__":
    run()

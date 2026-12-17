"""A synthetic demand stream. No internet or measured observations needed."""
import csv
from pathlib import Path


def example(root):
    root.mkdir(parents=True)
    def write(key,columns,rows):
        with (root/(key+'.csv')).open('x',encoding='utf8',newline='') as f:
            w=csv.writer(f,lineterminator='\n')
            w.writerow(columns.split(','))
            w.writerows(rows)
    def time(d):
        return f'2025-01-{d:02d}T00:00:00Z'
    schedule,opts=[],[]
    for i in range(1,6):
        for h in (1,2):
            key=f'{i}-{h}'
            schedule.append((key,time(i),time(i+h),str(h)+'d',12,16 if i in (1,4) else 12))
            opts.append((key,1,'batch-'+str(i),time(i),time(i),10))
            if i==3:
                opts.append((key,2,'batch-2',time(2),time(2),11))
    write('schedule','key,issue,target,lead,reference,fallback',schedule)
    write('options','key,rank,report,scheduled,available,prediction',opts)
    write('truth','target,observed',[(time(i),10) for i in range(2,7)])


if __name__=='__main__':
    import sys
    example(Path(sys.argv[1]))

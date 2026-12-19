"""Draw the paired comparisons from the packaged summary tables. Requires ReportLab."""
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import reportlab
import csv,sys
for k,suffix in [('Text',''),('Strong','Bd')]:
 pdfmetrics.registerFont(TTFont(k,str(Path(reportlab.__file__).parent/'fonts'/('Vera'+suffix+'.ttf'))))
root=Path(__file__).resolve().parent
out=Path(sys.argv[1]);out.mkdir(exist_ok=True,parents=True)
def rows(f):return list(csv.DictReader((root/'results'/(f+'.csv')).read_text(encoding='utf8').splitlines()))
navy='#132F46';blue='#255784';teal='#006E67';amber='#A44513';dark='#344E60';grey='#C4D0D8';pale='#EFF4F6';light='#E1F3EF';sand='#FCECE0'
def begin(name,w,h):
 global c,H
 H=h;c=Canvas(str(out/(name+'.pdf')),pagesize=(w,h),invariant=1,initialFontName='Text')
 c.setTitle(name.replace('-',' ').title());c.setAuthor('SpaceWx-Bench')
def s(x,y,t,z=8,col=navy,b=False,align=0):
 font='Strong' if b else 'Text'
 width=pdfmetrics.stringWidth(str(t),font,z)
 target=pdfmetrics.stringWidth(str(t),'Helvetica-Bold' if b else 'Helvetica',z)
 c.saveState();c.translate(x,H-y);c.scale(min(1,target/width),1)
 c.setFont(font,z);c.setFillColor(HexColor(col))
 [c.drawString,c.drawCentredString,c.drawRightString][align](0,0,str(t))
 c.restoreState()
def l(x,y,x2,y2,col=grey,w=.55):
 c.setLineWidth(w);c.setStrokeColor(HexColor(col));c.line(x,H-y,x2,H-y2)
def rect(x,y,w,h,col):c.setFillColor(HexColor(col));c.rect(x,H-y-h,w,h,stroke=0,fill=1)
def circ(x,y,r,col):c.setFillColor(HexColor(col));c.circle(x,H-y,r,stroke=0,fill=1)
def arrow(x,y,x2,col=dark):
 l(x,y,x2,y,col,1);l(x2-3,y-2.5,x2,y,col,1);l(x2-3,y+2.5,x2,y,col,1)
begin('storm-overlap',242,119)
s(1,8,'Service',8,dark,True);s(190,8,'Hits',8,dark,True,2);s(241,8,'False h',8,dark,True,2)
s(111,8,'Storms detected',8,dark,True,1)
groups=[r for r in rows('r1_threeway') if r['scope']=='all' and r['n']!='0' and r['n']!='63']
groups.sort(key=lambda r:(-int(r['n']),-int(r['Always_cal']),-int(r['Bulletin'])))
assert [int(r['n']) for r in groups]==[18,15,5,1,1,1]
g=61
for j,r in enumerate(groups):
 n=int(r['n']);width=16.8
 s(g+width/2,21,n,8,navy,True,1)
 for i,k in enumerate(['Always_cal','Bulletin','Combined']):
  y=25+i*15
  rect(g,y,width,11,[blue,amber,teal][i] if int(r[k]) else pale)
  if int(r[k]):
   x=g+width/2
   l(x-3,y+5,x-.7,y+7.4,'#FFFFFF',1.25);l(x-.7,y+7.4,x+3.1,y+3.1,'#FFFFFF',1.25)
 g+=width+1
for j,r in enumerate(rows('r1_summary')[:3]):
 y=33+j*15;cl=[blue,amber,teal][j]
 s(1,y,['Always Native','Bulletin','Combined'][j],8,cl,True)
 s(190,y,r['hits'],9,cl,True,2);s(241,y,f"{int(r['false_hours']):,}",9,cl,True,2)
l(0,71,242,71);s(1,82,'Combined vs.',8,dark,True)
for j,k in enumerate(['Shared','Gained','Lost','Changed']):s([100,144,177,238][j],82,k,8,dark,True,2)
for i,r in enumerate([v for v in rows('r1_overlap') if v['scope']=='all']):
 y=96+15*i;s(1,y,['Always Native','Bulletin'][i],8,[blue,amber][i],True)
 for j,k in enumerate(['shared','added','lost']):s([100,144,177][j],y,r[k],8.5,navy,False,2)
 s(238,y,int(r['added'])+int(r['lost']),9,teal,True,2)
c.save()
begin('deadline',508,124)
for x,w,title,col in [(0,122,'1   Fix the request',blue),(132,119,'2   Select inputs',blue),(261,118,'3   Compare forecasts',teal),(389,119,'4   Score outcomes',teal)]:
 rect(x,0,w,18,col);s(x+6,12,title,9,'#FFFFFF',True)
 if x:arrow(x-8,9,x-2)
for x in [127,256,384]:l(x,23,x,119)
s(4,32,'A target and a deadline',8.6,navy,True)
s(4,45,'Keep the request even if',8.4);s(4,56,'measurements are missing.',8.4)
s(138,32,'One clock per task',8.6,navy,True)
s(138,45,'Apply the observation lag',8.4);s(138,56,'or issue-time rule.',8.4)
s(267,32,'Seven tasks',8.6,navy,True)
s(267,45,'Change the sample, input',8.4);s(267,56,'or model one at a time.',8.4)
s(395,32,'A common test set',8.6,navy,True)
s(395,45,'Pair errors on the same',8.4);s(395,56,'verified targets.',8.4)
rect(0,64,508,60,pale)
s(5,77,'Storm replay',8.6,navy,True);s(5,92,'One file serves several',8.3);s(5,103,'requests at two leads.',8.3);s(5,115,'Remove it for both services.',8.3)
s(138,77,'Eligible editions',8.6,navy,True)
for y,k in [(90,'48 h'),(109,'24 h')]:
 s(138,y+3,k,8.2,navy,True)
 rect(164,y-7,29,13,sand);s(178,y+2.5,'First',8,amber,False,1);l(166,y+5,191,y-6,amber,1.1)
 arrow(197,y,205);rect(209,y-7,42,13,'#CFE6E2');s(230,y+2.5,'Backup',8,teal,True,1)
s(267,77,'Recompute each alert',8.6,navy,True)
s(267,92,'Use the next eligible file',8.3);s(267,103,'or the service fallback.',8.3);s(267,115,'Combine both leads.',8.3)
s(395,77,'Count each storm once',8.6,navy,True)
s(395,92,'Record hits and false hours.',8.3);s(395,103,'Find the missing files that',8.3);s(395,115,'most change the difference.',8.3)
for x in [127,256,384]:l(x,68,x,119)
c.save()
begin('paired-inputs',505,111)
q=rows('d2_direct')[0];r=rows('d6_scores')[0]
s(1,9,'a    Dst at 24 h',9.7,navy,True);s(238,9,'RMSE (nT)',8.5,dark,False,2)
s(259,9,'b    Radio flux across three leads',9.7,navy,True);s(503,9,'MAE (sfu)',8.5,dark,False,2)
l(249,1,249,109)
for i,k in enumerate(['Last observation','Ridge','LightGBM']):s([1,128,207][i],28,k,8.2,navy,True,min(i,1))
for i,k in enumerate(['older','newer']):
 y=46+i*34
 s(1,y+3,['8 h before issue','2 h before issue'][i],8.4,navy,False)
 for j,v in enumerate(['ridge','tree']):
  x=[128,207][j];rect(x-24,y-10,48,20,[pale,light][i]);s(x,y+3,'%.3f'%float(q[k+'_'+v]),9.3,navy,True,1)
 arrow(155,y,180);s(168,y-4,'%.3f'%(float(q[k+'_tree'])-float(q[k+'_ridge'])),7.3,blue,True,1)
s(1,105,'Gain from newer data',8.2,teal,True)
for j,key in enumerate(['ridge','tree']):s([128,207][j],105,'%.3f'%(float(q['older_'+key])-float(q['newer_'+key])),9.2,teal,True,1)
def x(v):return 331+float(v)*4.25
for v in [0,10,20,30,40]:
 l(x(v),38,x(v),93);s(x(v),105,v,8,dark,False,1)
for j,k in enumerate(['ridge','lstm','cnn']):
 y=44+j*21;s(259,y+3,['Ridge','LSTM','CNN-LSTM'][j],8.3,navy,True)
 a,b=[float(r[k+'_'+t]) for t in ('level','change')]
 if j==0:rect(x(a)-2.9,y-6,5.8,5.8,amber);circ(x(b),y+3.2,3.2,teal)
 else:l(x(a),y,x(b),y,grey,2.5);rect(x(a)-3,y-3,6,6,amber);circ(x(b),y,3.2,teal)
 s(x(b)-6,y+2.8,'%.2f'%b,8,teal,True,2);s(x(a)+6,y+2.8,'%.2f'%a,8,amber,True)
rect(261,21,6,6,amber);s(271,27,'Predict the level',8.2,amber,True);circ(362,24,3.2,teal);s(369,27,'Predict the change',8.2,teal,True)
c.save()
begin('credit',242,124)
def X(x):return 27+x*1.42
def Y(y):return 73-y*.133
for t in [-100,0,100,200,300]:
 l(27,Y(t),235,Y(t),dark if t==0 else grey);s(23,Y(t)+2.5,t,7.5,dark,False,2)
s(1,8,'Net gain from Combined (hours)',8.6,navy,True)
s(1,21,'vs. Always Native',8,blue,True);s(118,21,'vs. Bulletin',8,amber,True)
l(X(48),26,X(48),94,grey,1)
for v in [0,48,96,144]:s(X(v),104,v,8,dark,False,1)
for a,b,col in [(318,3,blue),(57,1,amber)]:
 if b==1:c.setDash(4,2)
 l(X(0),Y(a),X(144),Y(a-b*144),col,1.65);c.setDash()
 circ(X(a/b),Y(0),2.6,col);s(X(a/b)+3,Y(0)-6,round(a/b),8.7,col,True)
 circ(X(48),Y(a-b*48),2,col)
s(130,119,'Credit per timely hit (hours)',8.5,navy,True,1)
c.save()
begin('reliability',241,133)
for j,key in enumerate(['Always_cal','Bulletin','Combined']):
 left=21+j*75
 s(left+33,9,['Always Native','Bulletin','Combined'][j],8.3,navy,True,1)
 for tick in [0,20,40]:
  yy=108-2.18*tick
  l(left,yy,left+62,yy)
  if not j:s(left-3,yy+2,tick,7.4,dark,False,2)
 for tick in [0,6,12]:s(left+tick*5.15,119,tick,7.3,dark,False,1)
 l(left,108,left+62,108-12*2.18,dark,.9)
 for v in rows('r1_bins'):
  if v['lead']==v['year']=='both' and v['model']==key:
   circ(left+float(v['forecast'])*515,108-218*float(v['observed']),2.3,[blue,amber,teal][j])
s(127,131,'Mean forecast probability (%)',8,dark,False,1)
c.save()


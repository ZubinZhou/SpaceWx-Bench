"""Draw a schematic forecast trace. Run from the source root with ReportLab 5.0.1."""
import csv,sys
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor as col
from reportlab.pdfbase.pdfmetrics import stringWidth
import reportlab
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
for key,f in [('B','VeraBd'),('R','Vera')]:
 fm.registerFont(TTFont(key,str(Path(reportlab.__file__).parent/'fonts'/(f+'.ttf'))))
E=Path.cwd()
F=E/'findings'
out=Path(__file__).resolve().parent.parent/'figures'
def rows(f):
 with f.open(encoding='utf-8-sig') as z:return list(csv.DictReader(z))
navy='#172D43';gray='#455C70';teal='#00695C';blue='#235E99';rust='#A23B13';line='#B9C8CE';ice='#EBF2F8';mint='#E2F3EF';peach='#FAEDE4'
def start(name,h):
 global c,H
 H=h;c=Canvas(str(out/(name+'.pdf')),pagesize=(506,h),invariant=True,initialFontName="R")
 c.setTitle(name);c.setLineCap(1)
def text(x,y,s,z=8.5,k=navy,b=0,a='l',width=510):
 font='B' if b else 'R';s=str(s);w=.87*stringWidth(s,font,z)
 assert w<=width and 0<=x-w*{'l':0,'c':.5,'r':1}[a]<=506-w,(s,w,x)
 c.saveState();c.translate(x,H-y);c.scale(.87,1);c.setFont(font,z);c.setFillColor(col(k))
 {'l':c.drawString,'r':c.drawRightString,'c':c.drawCentredString}[a](0,0,s);c.restoreState()
def box(x,y,w,h,k):
 c.setFillColor(col(k));c.rect(x,H-y-h,w,h,stroke=0,fill=1)
def seg(x,y,X,Y,k=line,w=.7):
 c.setStrokeColor(col(k));c.setLineWidth(w);c.line(x,H-y,X,H-Y)
def dot(x,y,k,r=3):
 c.setFillColor(col(k));c.circle(x,H-y,r,stroke=0,fill=1)
def arrow(x,y,X,Y,k):
 seg(x,y,X,Y,k,1.25)
 for s in [1,-1]:seg(X,Y,X-4,Y+s*2.5,k,1.25)
def head(x,y,label,name):
 text(x,y,label,10,teal,1);text(x+16,y,name,10,navy,1)
def end():c.showPage();c.save()
start('schedule',142)
def node(x,y,w,h,title,items,bg,ink):
 box(x,y,w,h,bg)
 box(x,y,w,2,ink)
 text(x+6,y+14,title,9.4,ink,1,width=w-9)
 for j,v in enumerate(items):text(x+6,y+27+10*j,v,8.6,navy,width=w-8)
node(0,1,83,52,'1   Schedule',['Task, split, issue','Target and lead','Keep every call'],ice,blue)
node(96,1,98,52,'2   Check editions',['Covers the target','Issued by deadline','Order newest first'],ice,blue)
node(207,1,89,52,'3   Predict',['One prediction','per eligible input','Plus a fallback'],mint,teal)
node(309,1,91,52,'4   Route',['Same lost files','for both services','Use first survivor'],mint,teal)
node(413,1,93,52,'5   Verify',['Pair by target','Merge lead alerts','Count events once'],peach,rust)
for x in [84,195,297,401]:arrow(x+1,27,x+9,27,gray)
text(0,68,'Two calls for one Kp target',9.6,navy,1)
text(506,68,'Illustrative times in hours before the target bin',8.4,gray,0,'r')
seg(0,74,506,74)
for x,t in [(4,'Deadline'),(76,'Eligible editions'),(199,'Intact'),(267,'Lose B'),(336,'Lose A and B'),(435,'Outcome')]:
 text(x,85,t,8.6,gray,1)
for j,(t,r,a,b) in enumerate([('48 h','A  (54 h)','A','A'),('24 h','B  (30 h)   then   A','B','A')]):
 y=90+j*17
 box(0,y,419,16,'#F2F5F7' if j==0 else ice)
 for x,v,k,bld in [(4,t,navy,1),(76,r,navy,0),(199,a,teal,1),(267,b,rust if j else teal,1),(336,'Fallback',gray,0)]:
  text(x,y+11,v,8.7,k,bld)
seg(422,97,426,97,gray);seg(426,97,426,115,gray);seg(422,115,426,115,gray);arrow(426,106,434,106,gray)
text(438,102,'One verified',8.7,rust,1);text(438,113,'3 h bin',8.7,rust,1)
text(0,137,'Rescore the same calls',8.6,blue,1)
text(126,137,'Change the information',8.6,teal,1)
text(260,137,'Replay losses across all uses of each edition',8.6,rust,1)
end()

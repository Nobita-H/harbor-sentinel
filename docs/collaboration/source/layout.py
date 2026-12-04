from reportlab import rl_config
rl_config.useA85=0
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from pathlib import Path
from PIL import Image
import re,os,subprocess
for n,f in [('zh','SimHei'),('en','Times New Roman'),('bold','Times New Roman:style=Bold'),('mono','DejaVu Sans Mono')]:
 fm.registerFont(TTFont(n,subprocess.check_output(['fc-match','-f','%{file}',f]).decode()))
W,H=A4
L=39; A=W-2*L
ink='#142C40'; dim='#3D5263'; blue='#0756A1'; teal='#00665D'; red='#E5332B'
url='https://github.com/Nobita-H/harbor-sentinel'
sdir=Path('docs/collaboration/screenshots')
c=canvas.Canvas('docs/collaboration/PR_GUIDE.pdf',pagesize=A4,pageCompression=1)
c.setTitle('航迹哨兵 GitHub 协作教程');c.setAuthor('武子恒');c.setSubject('加入仓库、分支交付、审核与合并')
def box(x,y,w,h,color,edge=None,r=5,lw=1):
 c.setFillColor(HexColor(color or '#ffffff'));c.setStrokeColor(HexColor(edge or color));c.setLineWidth(lw)
 c.roundRect(x,H-y-h,w,h,r,fill=bool(color),stroke=bool(edge))
def runs(t,size,b=False,mono=False):
 return [(a,'mono' if mono and a.isascii() else ('bold' if b else 'en') if a.isascii() else 'zh',size) for a in re.findall(r'[\x00-\x7f]+|[^\x00-\x7f]+',t)]
def width(t,size,b=False,mono=False):return sum(fm.stringWidth(*v) for v in runs(t,size,b,mono))
def txt(x,y,t,size=13,col=ink,b=False,mono=False,link=None,limit=None):
 start=x
 c.setFillColor(HexColor(col))
 for a,f,s in runs(t,size,b,mono):
  c.setFont(f,s);c.drawString(x,H-y-s*.84,a);x+=fm.stringWidth(a,f,s)
 if x>W-L+1 or (limit and x>start+limit):print('OVER',round(x,1),t)
 if link:
  rect=(start,H-y-size-3,x,H-y+2)
  if link.startswith('#'):c.linkRect('',link[1:],rect,relative=0,thickness=0)
  else:c.linkURL(link,rect,relative=0,thickness=0)
  c.setStrokeColor(HexColor(col));c.setLineWidth(.5);c.line(start,H-y-size-1,x,H-y-size-1)
 return x
def lines(y,ss,x=L,size=13.2,lead=22,col=ink,limit=None):
 for s in ss:txt(x,y,s,size,col,limit=limit);y+=lead
 return y
def head(n,role,title):
 c.bookmarkPage('p'+str(n));c.addOutlineEntry(title,'p'+str(n))
 txt(L,28,role,12,teal)
 txt(W-L-31,28,str(n)+' / 7',12,dim)
 box(L,51,A,1,'#A7C2C9',r=0)
 txt(L,70,title,24,ink,True)
def sub(y,t):txt(L,y,t,16,teal,True)
def code(y,cmds,sz=10.7,step=20):
 h=21+len(cmds)*step;box(L,y,A,h,'#EDF3F7',r=5)
 for i,t in enumerate(cmds):txt(L+12,y+12+i*step,t,sz,ink,mono=True,limit=A-23)
 return y+h
def note(y,ss):
 box(L,y,A,22+len(ss)*21,'#E9F5F2');box(L,y,3,22+len(ss)*21,teal,r=1)
 lines(y+12,ss,L+13,12.6,21,ink,A-25)
def link(x,y,t,u,sz=13):return txt(x,y,t,sz,blue,False,False,u)
def shot(n,y,w=A,x=None,marks=()):
 p=sdir/(n+'.png');a,b=Image.open(p).size;k=w/a;h=b*k
 if x is None:x=(W-w)/2
 c.drawImage(str(p),x,H-y-h,w,h)
 box(x,y,w,h,None,'#C2D0D9',r=2,lw=.7)
 for u,v,xx,yy in marks:box(x+u*k,y+v*k,(xx-u)*k,(yy-v)*k,None,red,r=2.5,lw=1.65)
 if y+h>815:print('LOW',n,y+h)
 return y+h
def page():c.showPage()

"""Event-level checks for the reference route. No HUD amounts as simulation inputs."""
from decimal import Decimal as D
from pathlib import Path
from itertools import product
import csv,json
root=Path(__file__).resolve().parent
def read(key):
 path=root/(key+'.json')
 if not path.exists():path=root.parent/'work'/path.name
 return json.loads(path.read_text())
def num(o):return D(str(o['Value']))
rope=next(x for x in read('RelicMainAffixConfig') if x['GroupID']==56 and x['Property']=='SPRatioBase')
lc=next(x for x in read('EquipmentSkillConfig') if x['SkillID']==23058 and x['Level']==1)
p=list(map(num,lc['ParamList']))
R=1+num(rope['BaseValue'])+15*num(rope['LevelAdd'])+p[3]+min(480-p[4],p[6])//10*p[5]
class Model:
 def __init__(s,gross=False,refund=True):
  s.e=s.f=s.cb=D(240)
  s.gross=gross;s.refund=refund
  s.b=s.pt=D(0);s.up=s.ready=False
 def award(s,q):
  s.cb+=q
  if s.up:
   s.pt+=q
   if s.pt>=480:s.ready=True;s.pt%=480
 def energy(s,q,kind='base'):
  if kind=='cb':s.award(q);q=min(q,100)
  if kind in ('cb','base'):q*=R
  real=min(480-s.e,q)
  s.e+=real
  if (kind!='refund' or getattr(s,'carry',False)) and s.up:s.b=min(240,s.b+q-real)
  if kind!='refund' or s.refund:s.f+=min(240,q if s.gross else real)
  if kind in ('base','break'):s.award(real)
 def echo(s,x):s.energy(D(x),'cb')
 def elation(s):s.energy(5);s.echo(15)
 def settle(s,x,mark):
  s.echo(x)
  for _ in range(2+mark):s.echo(x//2)
 def fox(s):
  if s.f<240:raise ValueError('Fox unavailable')
  s.f-=240;s.energy(10)
 def ult(s):
  if s.e<240:raise ValueError('Ult unavailable')
  s.ready=False;s.e-=240;s.energy(5)
  refund=s.b;s.b=D(0);s.energy(refund,'refund')
  return refund
def replay(gross=False,refund=True,mark=True,extra=False,kill=False,second=True,late=False,hits=2,*,shield=False,owners=None,carry=False):
 s=Model(gross,refund);rows=[]
 s.carry=carry
 def credit(i,t):
  if owners is not None and owners[i]:
   s.energy(10);log(t,'Eva kill credit '+str(i+1))
 def block(loss,t):
  # Diagnostic using independently observed HP loss, never Fox readings.
  if shield:
   s.echo(D(loss)*D('0.60')/D('0.40')/200/2)
   log(t,'Repellency spent, conditional CB recovery')
 def log(t,event):
  rows.append([t,event,s.e,s.f,s.f/ D('2.4'),s.b,s.cb,s.pt,s.ready])
 def u(t):
  log(t,'Ult check')
  n=s.ult();log(t,'Ult done; bank released '+str(n))
 def natural():s.echo('2.5')
 def br(t):
  s.energy(480-s.e,'break');log(t,'full refill hypothesis')
 try:
  s.energy(20);s.echo(20);s.echo(10);log('0:10','entry')
  s.fox();log('0:14','Fox 1')
  s.elation();s.settle(20,mark);s.elation();log('0:24','Instant plus E1')
  block(3817-3460,'0:27')
  u('0:30')
  s.echo(10);s.echo(15)
  if extra:natural()
  s.echo('7.5');log('0:43','YG turn plus expiry')
  s.fox();s.elation();log('0:46','Fox 2 and E1')
  s.elation();log('1:04','before settlement')
  s.settle(40,mark);s.up=True;log('1:05','settlement and ascension')
  if kill:s.energy(10);log('1:10','conditional kill credit')
  credit(0,'1:10');credit(1,'1:10')
  u('1:12')
  log('1:17','Fox check')
  s.fox();log('1:17','Fox 3')
  if not late:s.elation();log('1:17','immediate E1 hypothesis')
  u('1:18');br('1:25')
  s.fox();s.elation();log('1:29','Fox 4 and E1')
  if late==1:s.elation();log('1:29','deferred E1 hypothesis')
  u('1:31')
  log('1:36','Aha U2')
  if late==3:
   s.energy(5);log('1:47','deferred Elation attack')
   s.echo(15);log('1:48','E1 CB')
  for i in range(hits):s.energy(10);log('1:49-54','boss energy packet '+str(i+1))
  block(sum([3421-2699,3460-2764,3497-2751,3523-3136]),'1:55')
  natural();log('1:56','Aha Skill')
  natural();s.energy(30);log('2:01','Eva Skill')
  s.echo(10);log('2:08','Pearl Ult')
  s.elation();log('2:18','before settlement')
  s.settle(40,mark);log('2:21','Instant settlement')
  log('2:21','Fox check')
  s.fox();log('2:22','Fox 5 candidate')
  if extra:natural()
  s.echo(30);s.energy(30);s.cb-=27;log('2:25','inserted Skill')
  s.elation();log('2:26','E1 after Skill hypothesis')
  credit(2,'2:31');credit(3,'2:33')
  u('2:34')
  if second:
   log('2:41','Fox check')
   s.fox();log('2:41','Fox 6 candidate')
   s.elation();log('2:43','Elation Skill')
  u('2:47')
  if kill:s.energy(10);log('2:52','conditional kill credit')
  credit(4,'2:52')
  u('2:54')
  natural();s.energy(30);log('3:01','Eva Skill')
  br('3:04');u('3:09')
 except ValueError as ex:log(rows[-1][0],str(ex))
 return rows
def write(name,head,rows):
 with (root/name).open('w',newline='') as f:
  w=csv.writer(f);w.writerow(head);w.writerows(rows)
if __name__=='__main__':
 m=Model();m.up=True;m.energy(240,'break');m.fox();assert m.f==240
 m.energy(30);assert m.b==40*R
 c=m.cb;f=m.f;b=m.b;m.ult()
 assert m.cb-c==5*R and m.f-f==b+5*R and not m.b
 header=['time','event','energy','Fox','Fox pct','overflow','gross CB less Pearl removal','PT residual','boost queued']
 configs=list(product(*([[0,1]]*6),[0,1,2,3],[1,2,5,9]));summary=[];log=[]
 for config in configs:
  rows=replay(*config)
  summary.append([*config,*rows[-1][:4]])
  log.extend([*config,*r] for r in rows)
 flags=['gross gain to Fox','refund to Fox','Aha transfers','extra turn Pearl','kill sensitivity','2:43 Fox','E1 timing','hit packets']
 write('fox-scenarios.csv',flags+header[:4],summary)
 write('fox-ledger.csv',flags+header,log)
 from collections import Counter
 print(Counter((r[8],r[9][:8]) for r in summary))
 ref=replay(False,True,True,False,True,True,3,2)
 write('reference-branch.csv',header,ref)
 checks=[r for r in ref if r[1]=='Ult check']
 assert len(checks)==8 and ref[-1][1].startswith('Ult done')
 stats=[]
 for row,n in zip(checks,[3,1,1,1,3,3,2,2]):
  b={1:9,2:7,3:6}[n]
  for k in range(b if n==1 else 0,b+1):
   boost=D('2.5') if row[-1] else D(1)
   atk=(D('1.60')+D('1.20')*k)*boost
   el=(D('0.24')+D('0.28')*k)*boost
   stats.append([row[0],n,b,k,boost,atk,atk*3206,el])
 write('direct-hit-cases.csv',['time','assumed live enemies at cast','bounces','boss hits','boost','direct coefficient','direct at sheet ATK before modifiers','talent coefficient before modifiers'],stats)
 print('checked',len(checks),'casts and',len(stats),'direct hit cases')

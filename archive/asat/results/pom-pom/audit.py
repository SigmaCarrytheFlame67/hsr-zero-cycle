"""King Pom-Pom resource audit. No measured energy, damage or HUD inputs.
Run with py -3.12 audit.py in outputs next to king_replay.py.
The downstream probes start from independent stated hypotheses.
"""
from decimal import Decimal as D
from pathlib import Path
import csv,json
base=Path(__file__).resolve().parent
def table(n):return json.loads(((base if (base/(n+'.json')).exists() else base.parent/'work')/(n+'.json')).read_text())
rope=next(i for i in table('RelicMainAffixConfig') if i['GroupID']==56 and i['Property']=='SPRatioBase')
val=lambda v:D(str(v['Value']))
lc=next(i for i in table('EquipmentSkillConfig') if i['SkillID']==23058 and i['Level']==1)
pars=list(map(val,lc['ParamList']))
rate=1+val(rope['BaseValue'])+15*val(rope['LevelAdd'])+pars[3]+min(480-pars[4],pars[6])//10*pars[5]
print('rate',rate,'old shortfall revised',480-330*rate)
import king_replay as core
class State(core.Eva):
 def __init__(s):
  super().__init__()
  s.cb=s.energy
 def gain(s,x,external=False):
  if external:s.cb_gain(x)
  amount=rate*(min(x,100) if external else x)
  delta=min(480-s.energy,amount)
  s.energy+=delta
  if s.up:s.bank=min(D(240),s.bank+amount-delta)
  s.fox+=min(240,amount)
  if not external:s.cb_gain(delta)
 def echo(s,x):s.gain(x,True)
 def elation(s):s.gain(5);s.echo(15)
 def follow(s):
  if s.fox<240:return False
  s.fox-=240;s.gain(10);s.elation()
  return True
 def instant(s,n,mark):
  s.elation()
  s.echo(n)
  for _ in range(2+mark):s.echo(n//2)
out=[]
def record(name,action,s):
 out.append([name,action,s.energy,s.cb,s.fox,s.bank,s.pt,s.ready])
def opener(mark,turn,expiry):
 s=State()
 name=f'Aha={mark} Pearl5={turn} YGrem={expiry}'
 log=lambda x:record(name,x,s)
 log('spawn')
 s.echo(20);s.echo(10);log('techniques')
 s.fox-=240;s.gain(10);log('first Fox')
 s.instant(20,mark);s.elation();log('opening Instant and deferred E1')
 assert s.ult();log('Eva U1')
 s.echo(10);s.echo(15)
 if turn:s.echo(D('2.5'))
 log('YG extra turn begins')
 s.echo(D(expiry)/2)
 log('YG temporary CB removed')
 if not s.follow():
  log('STOP Fox missing');return
 log('second Fox and E1')
 s.instant(40,mark);log('fixed 40 Instant')
 s.ascend();log('Aha U1')
 for k in (2,3):
  if not s.ult():log('STOP cannot afford U'+str(k));return
  log('Eva U'+str(k))
for mark in (0,1):
 for turn in (0,1):
  for expiry in (0,15,30):
   opener(mark,turn,expiry)
   print(out[-1][:3])
with (base/'unfitted-opener.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['scenario','event','Energy','CB gross before unmodeled expiries','Fox units','overflow','PT progress','boost']);w.writerows(out)
# Separate necessary-energy checks. These do not continue a failed branch.
# Nominal direct damage coefficients exclude talent, elation, DEF and buffs.
with (base/'ult-checks.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['phase','live targets at cast','bounces','possible boss bounces','boss direct ATK coefficient pre boost','hypothesis only - internal stance if 15 plus 5 per bounce','min starting Energy for chain with no bank or other gains','chain length'])
 for phase,n,chain in [(1,3,1),(1,1,2),(1,1,1)]+[(2,n,c) for n in range(1,6) for c in (1,2,3)]:
  b=5+(4 if n==1 else 2 if n==2 else 1)
  for k in range(b if n==1 else 0,b+1):
   w.writerow([phase,n,b,k,D('1.6')+D('1.2')*k,15+5*k,240*chain-(chain-1)*5*rate,chain])
# For full bank the 1st refund can clip. Two later U casts need 480-5*rate.
print('U2+U3 minimum',480-5*rate,'3-chain at 480 minimum bank',240-10*rate)
print('opening charge percent',(240+30*rate)/D('2.4'))
print('post instant charge percent',130*rate/D('2.4'))
print('minimum missing base in old branch',480/rate-330)

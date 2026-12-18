"""Isolated scenario checks, independent of HUD values. NOT an exact combat sim."""
import csv,contextlib,io
with contextlib.redirect_stdout(io.StringIO()):
 from audit import State,rate,D,base
out=[]
def run(entry,mark,turn,refill,drain):
 s=State()
 scenario=f'{entry}/{mark}/{turn}/{refill}/{drain}'
 def log(a):
  out.append([scenario,a,s.energy,s.cb,s.fox,s.bank,s.pt,s.ready])
 def pending():
  if drain:
   while s.fox>=240:
    assert s.follow()
    log('hypothetical queued Fox plus E1')
 def ult(a):
  log(a+' before')
  if not s.ult():log('STOP energy');return False
  log(a+' after')
  return True
 def replenish():
  gain=max(D(0),D(refill)-s.energy)
  s.energy+=gain
  s.cb_gain(gain)
  s.fox+=min(240,gain)
  log('break refill')
 s.echo(10);s.echo(20)
 if entry=='Eva_attack':s.gain(20) # user-specified initiating hit, independent of CB
 log('entry')
 s.fox-=240;s.gain(10);log('Fox 1')
 s.instant(20,mark);s.elation();log('Instant 20 plus E1')
 if not ult('P1 U1'):return
 s.echo(10);s.echo(15)
 if turn:s.echo(D('2.5'))
 log('YG Basic before expiry')
 s.echo(D('7.5'));log('YG temporary CB ends')
 if not s.follow():log('STOP Fox');return
 log('Fox 2 plus E1')
 s.elation();log('YG Instant before settlement')
 s.echo(40)
 for _ in range(2+mark):s.echo(20)
 s.ascend();log('Aha U1')
 if not ult('P1 U2') or not ult('P1 U3'):return
 replenish()
 if not s.follow():log('STOP Fox');return
 log('Fox 3 plus E1')
 pending()
 if not ult('P1 U4'):return
 s.ascend();log('Aha U2')
 s.gain(10);log('P2 AoE')
 pending()
 log('Aha skill')
 s.gain(30);log('Eva skill')
 s.echo(10);log('Pearl ultimate transfer')
 s.instant(40,mark);log('Instant 40')
 s.echo(30);s.gain(30);log('Eva extra skill')
 s.cb-=27
 pending()
 for n in range(1,4):
  if not ult('P2 U'+str(n)):return
  pending()
 s.gain(30);log('Eva natural skill')
 replenish()
 if ult('P2 U4'):log('end of resource check')
for entry in ('no_hit_credit','Eva_attack'):
 for m in (0,1):
  for t in (0,1):
   for r in (240,480):
    for d in (0,1):run(entry,m,t,r,d)
    print(*out[-1][:3])
with open(base/'entry-check.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['entry/aha_transfer/pearl_turn/refill/drain','event','Energy','gross CB except Pearl removal','Fox units incl pending','overflow','PT progress','boost pending']);w.writerows(out)

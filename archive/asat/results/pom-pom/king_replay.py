"""Partial King Pom-Pom event replay. No observed HUD amounts used as inputs.
Inputs: 50% start, displayed ERR, four Elation units. All external CB
acquisitions separate. No unverified entry, kill, or expiry rewards.
Stops at first unaffordable Ultimate. Branches are sensitivity tests."""
from decimal import Decimal as D
import csv
class Eva:
 def __init__(s):
  s.energy=s.fox=D(240)
  s.bank=s.cb=s.pt=D(0)
  s.up=s.ready=False
 def cb_gain(s,x):
  s.cb+=x
  if s.up:
   s.pt+=x
   if s.pt>=480:
    s.ready=True
    s.pt%=480
 def gain(s,x,external=False):
  if external:s.cb_gain(x)
  q=D('1.402')*(min(x,100) if external else x)
  received=min(480-s.energy,q)
  if s.up:s.bank=min(D(240),s.bank+q-received)
  s.energy+=received
  s.fox+=min(240,q)
  if not external:s.cb_gain(received)
 def ult(s):
  if s.energy<240:return False
  s.ready=False
  s.energy-=240
  s.gain(5)
  s.energy=min(D(480),s.energy+s.bank)
  s.bank=D(0)
  return True
 def ascend(s):s.up=True
def replay(mark,expiry,writer):
 s=Eva()
 def log(label):
  writer.writerow([mark,expiry,label,s.energy,s.cb,s.fox,s.bank,s.pt,s.ready])
 def echo(amount):s.gain(amount,True)
 def skill():
  s.gain(5)
  echo(15)
 def fox():
  if s.fox<240:raise ValueError("Fox unavailable")
  s.fox-=240
  s.gain(10)
  skill()
 def instant(n):
  skill()
  echo(n)
  for _ in range(2+mark):echo(n//2)
 log('start')
 echo(20);echo(10)
 log('Eva technique and Pearl transfer')
 fox()
 log('Fox incl deferred E1')
 instant(20)
 log('opening Instant')
 assert s.ult()
 log('Eva U1')
 echo(10);echo(15)
 if expiry:echo(15)
 log('Pearl U on YG and temporary CB transfer')
 if s.fox<240:
  log('STOP insufficient Fox charge')
  return
 fox()
 log('Fox incl E1')
 instant(40)
 log('YG Instant')
 s.ascend()
 log('Aha U1')
 for i in (2,3):
  if not s.ult():
   log('STOP cannot cast U'+str(i))
   return
  log('Eva U'+str(i))
 log('STOP missing verified break refill and pending trigger order')
if __name__=='__main__':
 s=Eva();s.ascend();s.gain(400)
 before=s.energy,s.cb,s.bank,s.fox
 s.ascend()
 assert before==(s.energy,s.cb,s.bank,s.fox)
 assert s.bank==240 and s.ult() and s.bank==0 and s.energy==D(480)
 s=Eva();s.ascend();s.cb_gain(479);assert not s.ready
 s.cb_gain(1);assert s.ready and s.pt==0
 with open('branch-ledger.csv','w',newline='') as f:
  w=csv.writer(f);w.writerow(['aha_mark','YG_expiry_transfer','event','energy','held_CB_before_other_expiries','Fox_units','bank','PT_progress','boost_ready'])
  for m in (False,True):
   for end in (False,True):replay(m,end,w)

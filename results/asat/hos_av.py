"""HoS I097o7uXkRw conditional AV replay. Python 3.10+, no dependencies.
Run python hos_av.py to regenerate the four adjacent CSV files.
The speed search fits the filmed branch. This is inverse calibration, not a blind prediction.
Clock times in the turn list are global, not rounded gaps added together.
Gauges are integrated analytically between events at constant speed. Extra turns do
not reset the regular gauge. A 5% delay adds 500 gauge, a 30% pull removes 3000.
s,y,p,a = SW999, Yao Guang, Pearl, playable Aha in combat. I = Aha Instant.
The film shows 173/199/160/160. +12 flat from Aha's Big Help is applied once.
Use 5-star relic speed roll lattice, not a claim to know hidden relic inventory.
The search allows speed or non-speed boots. It ignores other stats' roll budgets.
Sources:
https://www.youtube.com/watch?v=I097o7uXkRw
https://www.hsrarchive.cc/endgame/aa/11/
https://www.hoyolab.com/article/47394097?reply=1
https://hsr.cduyzh.top/en/
https://hohzuki-tries.com/hsr-aha-speed-formula/
https://hsr.keqingmains.com/misc/speed-guide/

Gauge ledger on the recorded branch, in thousands:
A1 3; A2 3+10-3+1.5; A3 +10.5; A4 +11; A5 +13.
P1 11; P2 +10.5; P3 +10.5; P4 +12.5.
Y1 11; Y2 +11; Y3 +10-3+1. Y4 clamped to S3 by Pearl's ult.
Y5 +11; Y6 +10-3+3. S1 clamped to A2 by SW ult. S2 +11; S3 +10.
S4 clamped to Y5 by SW ult. The stage assist forces the final window.
Instant cumulative 10,18,26,36,44,54 before the last ult. The last advance clips.
Net gauge changes are fitted. This does not identify each overlapping attack or proc.
Big uses an approximate 80 AV stage timer. Its late anchors are measured separately.
"""
import csv
from pathlib import Path
import math,itertools
def fit(s,y,p,a):
 i=106+.2*y+.1*s+.05*max(a,p)+.025*min(a,p)
 b=10000/184.8
 m=10000/220.44
 t1=3000/a
 y1=11000/y
 p1=11000/p
 a2=11500/a
 s1=12500/s
 y2=22000/y
 p2=21500/p
 s2=a2+11000/s
 a3=22000/a
 y3=30000/y
 s3=s2+10000/s
 p3=32000/p
 a4=33000/a
 y5=s3+11000/y
 p4=44500/p
 a5=46000/a
 y6=y5+10000/y
 return dict(A1=t1,M1=m,Y1=y1,B1=b,I1=10000/i,P1=p1,A2=a2,preSW=s1,I2=18000/i,Y2=y2,B2=2*b,P2=p2,S2=s2,A3=a3,Y3=y3,I3=26000/i,M2=s2+m,S3=s3,F2=s2+b,P3=p3,A4=a4,I4=36000/i,Big=s2+80,Y5=y5,I5=44000/i,P4=p4,A5=a5,Y6=y6,I6=54000/i)

def rnd(x):return math.ceil(x-1e-8)
def data(s,y,p,a):
 t=fit(s,y,p,a);v=locals().copy();v.update(t)
 rows={
 'A1':[('Y1base',30),('sbase',37),('B1',37),('I1',39),('pbase',41),('Abase',58)],
 'Y1':[('B1',3),('I1',4),('splus',8),('pplus',9),('aplus',9)],
 'B1':[('I1',2),('splus',6),('pplus',7),('aplus',7),('Ypre',46)],
 'I1':[('P1',9),('A2',12),('preSW',12),('Y2',49),('B2',53)],
 'P1':[('A2',3),('preSW',4),('Y2',41),('B2',45),('Ipre2',48)],
 'A2':[('preSW',1),('Y2',38),('B2',42),('I2',34),('Ppre2',55)],
 'I2':[('Y2',4),('B2',9),('Spre2',21),('Ppre2',22),('Apre3',25)],
 'Y2':[('B2',5),('Spre2',17),('Ppre2',18),('Apre3',21),('Ypre3',34)],
 'P2':[('S2',2),('A3',4),('Y3',18)],
 'S2':[('A3',2),('Y3',16),('I3',19),('S3',54),('Ppre3',57)],
 'A3':[('Y3',15),('I3',18),('S3',53),('P3',58)],
 'Y3':[('I3',3),('S3',39),('F2',39),('P3',44),('Apre4',44),('Ypre4',48)],
 'I3':[('S3',36),('F2',36),('P3',41),('Apre4',41),('Ypre4',45)],
 'M2':[('S3',9),('F2',9),('P3',14),('Apre4',15),('Ypre4',18)],
 'S3':[('F2',1),('P3',6),('Apre4',6),('Ypre4',10),('I4',21),('Big',26)],
 'P3':[('A4',7),('I4',15),('Big',21),('Ypre5',42)],
 'A4':[('I4',9),('Big',15),('Ypre5',36)],
 'I4':[('Big',6),('Ypre5',27)],
 'Big':[('Ypre5',22)],
 'Y5':[('Pafter',21),('Aafter',27),('I5',13)],
 'I5':[('P4',13),('A5',22),('Ytemp',30)],
 'P4':[('A5',10),('Ytemp',17)],
 'A5':[('Ytemp',8)],
 }
 v.update(Y1base=10000/y,sbase=10000/s,pbase=10000/p,Abase=13000/a,splus=11000/s,pplus=10500/p,aplus=10500/a,Ypre=21000/y,Ipre2=t['I1']*2,Ppre2=21000/p,Spre2=t['A2']+10000/s,Apre3=21500/a,Ypre3=29000/y,Ppre3=31500/p,Apre4=32000/a,Ypre4=40000/y,Ypre5=t['S3']+10000/y,Pafter=43500/p,Aafter=44500/a,Ytemp=t['Y5']+9000/y)
 er=[(k,tar,n,rnd(v[tar]-v[k]),round(v[tar]-v[k],3)) for k in rows for tar,n in rows[k] if rnd(v[tar]-v[k])!=n]
 fl=dict(A1=17,Y1=51,I1=55,P1=63,A2=66,I2=100,Y2=103,P2=124,S2=125,A3=127,Y3=141,I3=144,M2=171,S3=179,F2=179,P3=185,A4=191,I4=200,Big=205,Y5=231,I5=244,P4=257,A5=266,Y6=278)
 fe=[(k,val,round(v[k],3)) for k,val in fl.items() if math.floor(v[k])!=val]
 return fe,er,fl,rows,v
def rolls(base,show):
 return sorted({round(base+boots+n*2+0.3*j,3) for boots in [25,0] for n in range(31) for j in range(2*n+1) if show<=round(base+boots+n*2+0.3*j,3)<show+1})
speeds=[rolls(131,185),rolls(101*1.24+9+12,211),rolls(99*1.06+9+12,172),rolls(106*1.12+5+12,172)]

def write(name,fields,entries):
 with Path(__file__).with_name(name).open('w',newline='',encoding='utf-8-sig') as stream:
  writer=csv.writer(stream)
  writer.writerow(fields)
  writer.writerows(entries)

def main():
 results=[]
 for sp in itertools.product(*speeds):
  fe,er,*_=data(*sp)
  results.append((len(fe),len(er),sp))
 results.sort()
 c,r,sp=results[0]
 fe,er,fl,checks,v=data(*sp)
 best=[z for k,j,z in results if (k,j)==(c,r)]
 print(len(results),'speed combinations. Tied best in-combat fits',best)
 print('Mismatched elapsed markers',fe,'Mismatched queue labels',er)
 s,y,p,a=sp
 print('Instant SPD',10000/v['I1'])
 print('Order margins',v['A2']-v['P1'],v['preSW']-v['A2'],v['F2']-v['S3'])
 qs=[]
 for k in checks:
  for tar,n in checks[k]:
   gap=v[tar]-v[k]
   qs.append((k,tar,n,round(gap,4),rnd(gap),rnd(gap)-n))
 print('Queue checks',len(qs)-len(er),'of',len(qs))
 write('queue.csv',['Window','Projected turn at that snapshot','Video AV to turn','Model gap','Model display','Difference'],qs)
 ledger=[]
 def action(sec,key,desc,comment='',anchor=None):
  t=v.get(key)
  obs=fl.get(key)
  if anchor is not None: obs=anchor
  status=('Approximate' if key in ('Spawn','Stage') else 'Measured input') if t is None else 'Estimate' if obs is None else 'Matched' if math.floor(t)==obs else 'Mismatch'
  ledger.append((f'{sec//60}:{sec%60:02}',key,desc,obs if obs is not None else '',300-obs if obs is not None else '',round(t,3) if t is not None else '',rnd(300-t) if t is not None else '',status,comment,'https://www.youtube.com/watch?v=I097o7uXkRw&t='+str(sec)+'s'))
 action(44,'Start','Opening technique Instant',anchor=0)
 action(55,'A1','Aha skill on YG','70% total opening advance')
 action(61,'M1','Comedian Ensemble','All four affected. SW 10%, YG 10%, Pearl 5%, Aha 5%',45)
 action(62,'Y1','YG basic and ult')
 action(72,'Y1','Pearl ult on Aha','30% advance plus extra turn')
 action(79,'Y1','YG bonus Instant')
 action(86,'Y1','Aha bonus skill on Pearl')
 action(91,'B1','Mocked Gaze on SW','10% delay',54)
 action(92,'B1','Existential Farce','SW 5%, YG 10%, Pearl 5%, Aha 10%',54)
 action(94,'I1','Scheduled Instant 1')
 action(103,'P1','Pearl enhanced basic')
 action(106,'Spawn','Purple add spawn','Between Pearl and Aha. Rounded queue constrains this to about 66.',65)
 action(107,'A2','SW ult then Aha ult','SW would have acted at %.3f before her 100%% advance'%v['preSW'])
 action(122,'A2','Aha skill on SW')
 action(130,'A2','SW EBA 1')
 action(138,'I2','Scheduled Instant 2')
 action(148,'Y2','YG skill')
 action(152,'Y2','Pearl ult on YG')
 action(159,'Y2','YG bonus skill')
 action(164,'B2','Asat attack and Meme setup','Net SW 10%, YG 10%, Pearl 5%, Aha 5%',108)
 action(167,'P2','Pearl skill')
 action(172,'P2','Manual Meme detonation')
 action(177,'S2','Aha ult on SW turn start')
 action(183,'S2','SW EBA 2 and phase change')
 action(195,'S2','Dice choice and bonus Instant')
 action(212,'A3','Remaining Meme detonations','Between P2 and Y3 Pearl gains an extra 5% delay. Source uncertain.')
 action(218,'A3','Aha skill on SW')
 action(226,'Y3','YG skill and ult plus bonus Instant')
 action(244,'I3','Scheduled Instant 3')
 action(254,'M2','Ensemble countdown','No extra delay needed on SW between EBA 2 and 3')
 action(255,'S3','SW EBA 3')
 action(264,'S3','Pearl ult on YG','YG natural turn is less than 30% gauge away')
 action(270,'S3','YG bonus basic')
 action(277,'S3','YG natural basic')
 action(280,'F2','Phase 2 boss turn','Aha gains 10% delay')
 action(286,'Spawn2','Purple add action','Clock read from video',183)
 action(287,'P3','Pearl enhanced basic and cleanse')
 action(293,'A4','Aha skill on SW')
 action(300,'I4','Scheduled Instant 4')
 action(310,'Big','Stage attack','Approximate +80 timer. One queue projection differs by one.')
 action(312,'Ensemble3','Comedian Ensemble','SW, YG, Pearl and Aha show 3 AV delay each',228)
 action(313,'Y5','SW ult during YG turn')
 action(318,'Y5','YG skill and ult')
 action(326,'Y5','Aha ult and bonus Instant')
 action(343,'Y5','Pearl ult on YG')
 action(349,'Y5','YG bonus skill')
 action(355,'Y5','SW EBA 4 and phase change')
 action(368,'Y5','Transition attacks','Inferred net delays from incoming attacks here are SW 10%, YG 20%, Pearl 10%, Aha 15%.')
 action(372,'I5','Scheduled Instant 5')
 action(381,'P4','Pearl skill')
 action(385,'Dice3','Phase 3 dice turn and bonus Instant','Stage timing anchored',258)
 action(406,'A5','Aha skill on SW. Hold ultimate.')
 action(413,'Face','Phase 3 face attacks','Stage timing anchored. SW is pushed back 15% across the combo and YG 10%.',271)
 action(418,'Y6','YG skill')
 action(424,'Spawn3','Purple add action','Stage timing anchored',282)
 action(426,'Stage','Stage animation around 291','Approximate from the previous countdown. Cycle label obscured.')
 action(431,'Last','Asat attack and Meme setup','SW reads 18 while the deadline reads 6',294)
 action(433,'Last','Himeko assist','All four move to 0. No independent prediction of charge.',294)
 action(439,'Last','YG ult and bonus Instant',anchor=294)
 action(457,'Last','Aha ult','Clips final Instant to now. Unadvanced due %.3f'%v['I6'],294)
 action(468,'Last','Scheduled Instant 6',anchor=294)
 action(475,'Last','Pearl ult on SW',anchor=294)
 action(483,'Last','SW attacks into Voracity',anchor=294)
 action(491,'Last','Remaining SW attack sequence and suppression',anchor=294)
 action(505,'Last','Battle over',anchor=294)
 write('timeline.csv',['Video','Window','Action','Film elapsed bucket','Film remaining','Model elapsed','Model remaining','Basis','Interpretation','Source'],ledger)
 print('Distinct model clocks',len(fl)+3,'Rows',len(ledger))
 # Check an interval without relying on a guessed exact phase timer.
 # The UI shows ceil(target - now)=n, hence now+n-1 < target <= now+n.
 big_lo=max(v[key]+n-1 for key,n in [('S2',80),('S3',26),('P3',21),('A4',15),('I4',6)])
 big_hi=min(v[key]+n for key,n in [('S2',80),('S3',26),('P3',21),('A4',15),('I4',6)])
 print('Stage attack inferred interval',big_lo,big_hi,'duration',big_lo-v['S2'],big_hi-v['S2'])
 # Reconstruct the final normal turns BEFORE Himeko. Enumerate net delay in units of 5%.
 # Intersect the late clock readings and the displayed final waits.
 late=[]
 for totals in itertools.product(range(0,16),repeat=4):
  turns=[v[k]+(10000+500*delta)/speed for k,delta,speed in zip(['Y5','Y6','P4','A5'],totals,sp)]
  pairs=list(zip(turns+[v['I6']],[18,37,36,45,6]))
  lo=max([294,v['I5']+50,v['A5']+28,v['Y6']+15]+[t-n for t,n in pairs])
  hi=min([295,v['I5']+51,v['A5']+29,v['Y6']+16]+[t-n+1 for t,n in pairs])
  if lo<hi:late.append(([5*x for x in totals],turns,lo,hi))
 print('Late feasible totals and pre-assist turn times (SW,YG,P,A), final time range:',late)
 assert len(late)==1
 totals,turns,lo,hi=late[0]
 write('late.csv',['Character','Last gauge reset','Net delay percent since reset','Projected natural AV','Film wait before assist','Fitted event AV lower bound','Fitted event AV upper bound'],[(c,k,d,round(t,4),w,round(lo,4),round(hi,4)) for c,k,d,t,w in zip(['SW','YG','Pearl','Aha'],['SW ult 2','YG skill at 278','Pearl skill at 257','Aha skill at 266'],totals,turns,[18,37,36,45])])
 print('Observed opener sums and complete delay scenario counts conditional on SW target:')
 odds(s,y,p,a)

def odds(s,y,p,a):
 from collections import Counter
 counts=Counter()
 # Condition on all four taking the opening group hit and on Mocked Gaze hitting SW.
 # Values are multiples of 5%. Assumes the add spawn is between 65 and 66.
 for sw1,yg1,p1,a1,st,sw2,yg2,p2,a2 in itertools.product((1,2),repeat=9):
  ta=(10000+500*(a1+a2))/a
  tp=(10000+500*(p1+p2))/p
  ts=(10000+500*(sw1+st+sw2))/s
  if max(tp,65.9)<ta<ts:
   counts['Initial order']+=1
   if (a1+a2,p1+p2,sw1+st+sw2)==(3,2,5) and yg1+yg2==4:
    counts['Opening totals, same order']+=1
   if (a1,a2,p1,p2,sw1,st,sw2,yg1,yg2)==(1,2,1,1,2,2,1,2,2):
    counts['Exact opening delay sequence']+=1
   for sr,pr,ar,yr in itertools.product((1,2),repeat=4):
    pt=tp+(10000+500*pr)/p
    stime=ta+(10000+500*sr)/s
    at=ta+(10000+500*ar)/a
    if pt<stime<at:counts['Initial order plus P2 before SW2 before A3']+=1
 rows=[]
 for k,z in counts.items():
  d=8192 if 'P2' in k else 512
  rows.append((k,z,d,100*z/d,25*z/d))
 print(rows)
 write('scenarios.csv',['Condition (no damage or energy checks)','Passing','Enumerated given SW targeted','Percent if independent fair delays given SW target','Percent adding 25% SW targeting, add coverage fixed'],rows)
if __name__=='__main__':
 main()

"""Reproduce the counterfactuals in the answer. Run with Python 3.10+.
Reads hos_av.py from the same directory. No downloads or dependencies.
Fixed recorded branch with rerolled delay magnitudes, energy and damage checks.
This is not a damage engine for arbitrary teams or a whole-run probability.
"""
from pathlib import Path
import math, itertools, csv, sys
sys.dont_write_bytecode = True
from hos_av import fit

def save(file, header, rows):
    with Path(__file__).with_name(file+'.csv').open('w',encoding='utf-8-sig',newline='') as fp:
        w=csv.writer(fp)
        w.writerow(header)
        w.writerows(rows)

# Each delay is in percentage points. U = ST, X = initial add, F = first AoE, B = second AoE.
keys='SW_X YG_X P_X A_X SW_U SW_F YG_F P_F A_F SW_B YG_B P_B A_B'.split()
observed=(10,10,5,5,10,5,10,5,10,10,10,5,5)

def route(r, y):
    s,p,a=185.7,172.84,172.62
    t=fit(s,y,p,a)
    sx,yx,px,ax,u,sf,yf,pf,af,sb,yb,pb,ab=r
    add=t['M1']
    # All hits connect with the same four targets as in the film. Preserve
    # the natural turn sequence and avoid anyone overtaking an incoming hit.
    before=((10000+100*sx)/s, (10000+100*px)/p, (13000+100*ax)/a)
    y1=(10000+100*yx)/y
    if not (add < y1 < t['B1'] < min(before[0],before[1],before[2]-3000/a)): return
    p1=(10000+100*(px+pf))/p
    a2=(10000+100*(ax+af))/a
    sw0=(10000+100*(sx+u+sf))/s
    # Spawn constrained to [65,66), so these criteria avoid relying on its decimal.
    if not (t['I1'] < p1 < 65 and 66 < a2 < sw0): return
    y2=y1+(10000+100*yf)/y
    if not (t['I2'] < y2 < t['B2'] < min(p1+10000/p,a2+10000/a,a2+10000/s)): return
    p2=p1+(10000+100*pb)/p
    s2=a2+(10000+100*sb)/s
    a3=a2+(10000+100*ab)/a
    y3=y2+(7000+100*yb)/y
    s3=s2+10000/s
    y4=y3+10000/y
    if not (p2 < s2 < a3 < y3 < t['I3'] < s3 < s2+10000/184.8): return
    # S1 is pulled to the current Aha turn. YG's upcoming regular turn
    # is clamped to 'now' at S3 by Pearl, erasing the prior YG timing.
    if not (0 < y4-s3 < 3000/y): return
    # Strict sufficient family. Preserve all other post-clamp clocks, no
    # shifted phase changes, no claims that rejected branches all fail.
    if max(abs(val-t[key]) for key,val in [('P1',p1),('A2',a2),('P2',p2),('S2',s2),('A3',a3),('S3',s3)])>1e-7: return
    return [round(z,4) for z in [sw0,y1,y2,y3,y4,s3]]

rows=[]
for r in itertools.product([5,10],repeat=len(keys)):
    result=route(r,211.74)
    if result and route(r,211.84):
        rows.append([*r,*result,'; '.join(k for k,x,z in zip(keys,r,observed) if x!=z) or 'Recorded'])
save('equivalent_delays',keys+['SW before advance','YG1','YG2','YG3','YG4 before advance','YG4 after advance','Changed rolls'],rows)
assert len(rows)==48 and route(observed,211.74)
print(len(rows),'same-state delay patterns including the recorded one. Single changes:')
print([r[-1] for r in rows if ';' not in r[-1]])

# Each interval starts after the preceding ult. Previous 5-energy ult refund
# belongs to this interval. Instant counts include extra and dice Instants.
# The 90 fixed Pearl refund is keyed to YG / Aha / YG / YG / YG in order.
# Technique is included for YG at entry. U1 uses the recorded half-full start.
rope=.194394015
yr=1+rope+.05+.12
pr=1+rope
rows=[]
def interval(who,idx,av,rate,base,fixed,instant_count,examples):
    base+=instant_count*5
    subtotal=base*rate+fixed
    gap=max(0,(180-subtotal)/rate)
    for label,amounts in examples:
        raw=subtotal+sum(amounts)*rate
        rows.append([who,idx,av,instant_count,base,fixed,round(rate,6),round(subtotal,3),
            round(gap,4),math.ceil(gap/5)*5,label,sum(amounts),round(raw,3),round(min(180,raw),3),raw>=180])
    print(who, idx, 'pre-hit',round(subtotal,3),'needs',math.ceil(gap/5)*5)
no=[('No incoming energy',[])]
ten=no+[('One normal boss hit',[10]),('Two normal boss hits',[10,10])]
nuke=no+[('One normal hit only',[10]),('Normal plus add',[10,5]),('Stage nuke alone',[20]),('Nuke and add',[20,5])]
interval('YG',1,51,yr,60,105,1,no)
interval('YG',2,141,yr,95,0,4,ten+[('Normal plus add',[10,5])])
interval('YG',3,231,yr,95,12,3,nuke)
interval('YG',4,294,yr,65,12,3,no+[('Four normal hits',[10]*4),('40 plus one add',[20,10,10,5]),
    ('Two transition hits plus one face hit plus stage',[10,10,10,20]),('As before plus last AoE',[10,10,10,20,10])])
interval('Pearl',1,51,pr,0,90+90+10,1,no)
interval('Pearl',2,103,pr,35,90+30,3,ten)
interval('Pearl',3,179,pr,35,90+30,3,ten)
interval('Pearl',4,231,pr,35,90+20,2,nuke)
interval('Pearl',5,294,pr,35,90+40,4,no)
save('energy_checks',['Unit','Ult','AV window','Instants','Scaled base before hits','Fixed / opening energy','ERR multiplier','No-hit raw','Minimum extra base','Minimum rounded to 5','Scenario','Hit or kill energy before ERR','Uncapped energy','At deadline','Ready'],rows)

# Local damage replay. One measured 30,344 bounce, not calibrated on final total.
# 240% / 100 per bounce. 90% per box. 100% finisher. Sword adds 20% of one box.
# All bounces aimed at shared HP. Freeze crit/buffs, no gain credited to replacements.
unit=30344/2.4
box=90*unit
finish=100*unit
naked=240*unit+3*box
# Use the HUD to estimate an effective HP scale. 49% at 1,031,637, 3% at
# 6,903,269. Allow a full point on either reading (possible drop 44-48pp).
# Treat staggered UI updates and special damage as limitations of this proxy.
voracity=(6903269-1031637)/.44
# At 6,903,269 shown the HP display is ~3%. Allow 4% of the refill
# to still be needed, ignoring any extra suppression benefit.
limit=6903269+.04*voracity
rows=[]
for swords in range(4):
    pre=naked+swords*.2*box
    damage=pre+finish
    rows.append([swords,round(pre),round(finish),round(damage),round(limit),round(damage-limit),damage>limit])
save('final_damage',['Sword-equivalent rolls','Before finisher','Finisher','Full EBA','Conservative required if <=4% refill remains','Margin','Clears this check'],rows)
print('Last EBA',rows)
assert abs(rows[2][1]-6903269)<20 and abs(rows[2][3]-8167604)<20
assert rows[0][-1]
print('Max remaining refill fraction with no swords:',(naked+finish-6903269)/voracity)
# Independent phase checks. Report both margins instead of implying a full
# clear from a single bar. P1 starts at the 22% HUD read as the EBA begins.
# P2 last observed step 2,352,842 -> 3,288,890 with 2% showing. Use a +/-1pp
# uncertainty allowance. Test a range of HP scales for P2 as a sensitivity.
checks=[]
def phase(tag,base,hpp,available,loss,which):
    low=available-loss-(hpp+.01)*base
    high=available-loss-(hpp-.01)*base
    result='pass' if low>0 else ('fail' if high<0 else 'uncertain')
    checks.append([tag,round(base),which,available,round(loss),round(low),round(high),result])
for which,loss in [('Filmed',0),('Sword bonus removed',788240/6),('Entire box removed',788240)]:
    phase('P1',16768365,.22,4095139,loss,which)
for factor in (1,1.2):
    for which,loss in [('Filmed',0),('Entire 5:54 box removed',531610)]:
        phase('P2',16768365*factor,.02,3288890-2352842,loss,which)
save('phase_checks',['Local window','Assumed HP scale','Change','Available damage after checkpoint','Loss','Lower margin','Upper margin','Local result'],checks)
print(checks)
# Extra SP boxes in phase one after the 2:18 reset. Conditional on three
# eligible 1-SP spends, no other reset, same SP availability and no EBA boxes.
# An exact item probability needs the game's state-dependent weights.
branches=[(1.0,1.0,'')]
for _ in range(3):
    states=[]
    for prob,trigger,word in branches:
        if trigger<1: states.append((prob*(1-trigger),trigger,word+'-'))
        states.append((prob*trigger,trigger*.2,word+'B'))
    branches=states
assert math.isclose(sum(q for q,_,_ in branches),1)
print('Y skill, bonus Y skill, Pearl skill (B is a proc)',[(w,round(q,5)) for q,_,w in branches])
print('Pearl proc without second YG proc',sum(q for q,_,w in branches if w=='B-B'))
# What if we missed an attack credit? The observed charged icon says >=100,
# not whether spare raw charge reached 102. Do not equate it to a definite fail.
print('Missing any 2pp charged attack costs the assist iff gross charge is in [100,102).')
# Phase 3 assist. Pin released BattleEventConfig at 957e082a26122ad5a9f41d7b7746a363c7fcef25.
# 60061: 30 initial, DelayToCharge 8 (0.8/AV), no charge per minion death.
# 20050: 120 base SPD with stage scaling. Supreme Joy: 2 per credited attack.
# Keep both interpretations of whether the phase transition continuation counts.
elapsed=10000/(120*1.32)
assist=[]
for y in (211.74,211.84):
    t=fit(185.7,y,172.84,172.62)
    start=t['Y5']
    for carry in (0,1):
        for box_proc in (0,1):
            attacks=2*3+1+2+carry+box_proc # 2 Instants, Aha follow-up, 2 guaranteed boxes
            charge=30+.8*elapsed+2*attacks
            assist.append([y,carry,box_proc,attacks,round(start,4),round(start+elapsed,4),
                round(charge,4),charge>=100,round(start+(70-2*attacks)/.8,4)])
save('assist',['YG SPD','Credit phase carry attack','Credit late YG box','Attacks','Phase starts','Asat AV','Gross charge at Asat','Available there','First AV threshold if another event occurs'],assist)
print('Assist sensitivity:',assist)
assert all(row[7]==(row[3]>=10) for row in assist)

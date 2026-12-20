"""Branch on Eva vs other last hits. Timing of kills is a hypothesis."""
from fox import replay,write,R,D
from itertools import product

def run(mask,shield,carry):
    return replay(False,True,True,False,False,True,3,2,
                  shield=shield, owners=mask, carry=carry)

def checkpoints(rows):
    times=('0:30','1:56','2:18','2:52','2:54','3:09')
    return [next((round(r[4],5) for r in rows if r[0]==t),None) for t in times]

if __name__=='__main__':
    result=[]
    for mask in product((0,1),repeat=5):
        for shield,carry in product((False,True),repeat=2):
            rows=run(mask,shield,carry)
            result.append([*mask,shield,carry,*checkpoints(rows),rows[-1][0],rows[-1][1]])
    write('kill-branches.csv',['P1 first','P1 second','P2 early A','P2 early B','P2 Quantum','shield recovery','rebank excess refund','0:30','1:56','2:18','2:52 after credited kill','2:54','3:09','last time','last event'],result)
    for mask in [(1,0,0,0,1),(1,0,1,1,1)]:
        for shield,carry in product((False,True),repeat=2):
            print(mask,shield,carry,checkpoints(run(mask,shield,carry)))
    assert len(result)==128
    assert checkpoints(run((1,0,0,0,1),False,False))==checkpoints(replay(False,True,True,False,True,True,3,2))
    assert checkpoints(run((1,0,0,0,1),True,False))[1:3]==checkpoints(run((1,0,1,1,1),True,False))[1:3]
    print('per kill',R*10,'shield team',D(2551)*D('1.5')/400*R)

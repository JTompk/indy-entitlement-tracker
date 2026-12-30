import pickle,math,numpy as np
R=20037508.342789244
def ll(x,y):return round(math.degrees(2*math.atan(math.exp(y/R*math.pi))-math.pi/2),5),round(x/R*180,5)
S={}
for f in('4269_6216','4270_6216','4270_6215','4269_6215','4269_6217','4270_6217'):
    for q in pickle.load(open(f'out/{f}.pkl','rb'))[0]:
        a=S.setdefault(q['i'],dict(p=q['p'],h=0,A=q['A'],n=0));a['h']=max(a['h'],q['h']);a['n']+=1
        if not q['b']:a['p']=q['p']
L=[]
for i,a in S.items():
    la,lo=ll(*a['p'].centroid.coords[0])
    if 39.757<la<39.783 and -86.1735<lo<-86.143 and (a['h']>38 or a['h']>16 and a['A']>500 or a['A']>1800):L.append((round(a['h']),i,a['A'],a['n'],la,lo))
if __name__=='__main__':
    L.sort(reverse=True);print(len(L));[print(*l) for l in L]

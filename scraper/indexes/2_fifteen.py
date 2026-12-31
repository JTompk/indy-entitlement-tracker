"""
Step 2. The 15-minute index: ten daily needs, ten points each. Ten points within a 5-minute walk, five at 15 minutes, none
past 25. Needs: groceries, health, school, child care, park or trail, places to eat (3 or more), shops and services (5 or
more), community and culture, work (2,000 jobs), and transit (a rapid bus station; a regular stop counts half).
"""
import os,pathlib
DATA=str(pathlib.Path(__file__).resolve().parents[2]/'docs/data')+'/'      # run from the work folder; LOTS is the folder scraper/parcels.py works in
LOTS=os.environ.get('LOTS','../lots')
import walk as K,numpy as np,json,pickle,glob,math,collections
M={}
for k,(P,n) in K.NEED.items():
    sn,so=K.snap([p[:2] for p in P]);M[k]=K.near(K.ptr,K.dst,K.ww,K.n,sn,so,n,30.)[:,n-1]
T=json.load(open(DATA+'transit.json'))
rap=[K.XY(q[:2]) for s in T['stations'] if not s.get('f') for q in s['p']];bus=[K.pt(f) for f in K.L('stops') if f.get('geometry')]
for k,P in(('rapid',rap),('bus',bus)):sn,so=K.snap(P);M[k]=K.near(K.ptr,K.dst,K.ww,K.n,sn,so,1,30.)[:,0]
B=json.load(open('blocks.json'));J=json.load(open('jobs.json'));miss=sum(v for k,v in J.items() if k not in B);print('jobs without a block',miss)
ks=[k for k in J if k in B];sn,so=K.snap([K.XY(B[k][:2]) for k in ks],900);C=np.cumsum(K.jobs(K.ptr,K.dst,K.ww,K.n,sn,so,np.array([J[k] for k in ks],np.float32),30.,1.),1)
GOAL=2000;w=np.where(C[:,-1]>=GOAL,(C>=GOAL).argmax(1)+.5,99.);M['work']=w
NAMES=['groceries','health','school','child care','park','food','shops','community','work','rapid','bus']
A=np.stack([M[k] for k in NAMES],1);np.save('node_min.npy',A)
def minutes(xy):
    sn,so=K.snap(xy);out=np.full((len(sn),len(NAMES)),99.)
    for z in(0,1):
        ok=sn[:,z]>=0;out[ok]=np.minimum(out[ok],A[sn[ok,z]]+so[ok,z][:,None])
    return np.minimum(out,99)
f=lambda m:np.clip((25-m)/20,0,1)*10            # 10 points within 5 minutes, half at 15, none past 25
def points(m):
    p=f(m);tr=np.maximum(p[:,9],p[:,10]/2);return np.c_[p[:,:9],tr]
if __name__=='__main__':
    rows=[];seen=set()
    for g in sorted(glob.glob(LOTS+'/raw/*.json')):
        for q in json.load(open(g)):
            G=q.get('geometry')
            if not G or not G['coordinates']:continue
            r=np.array(G['coordinates'][0] if G['type']=='Polygon' else G['coordinates'][0][0]);rows.append((str(q['properties']['PARCEL_C']),(r[:,0].min()+r[:,0].max())/2,(r[:,1].min()+r[:,1].max())/2))
    m=minutes([K.XY(r[1:]) for r in rows]);p=points(m);s=p.sum(1)
    pickle.dump(dict(rows=rows,m=m.astype(np.float32),p=p.astype(np.float32),s=s.astype(np.float32)),open('lots15.pkl','wb'));print(len(rows),np.percentile(s,[5,10,25,50,75,90,95,99]).round())
    bl=[v for v in B.values() if v[2]>0];mb=minutes([K.XY(v[:2]) for v in bl]);pb=points(mb);pop=np.array([v[2] for v in bl]);sb=pb.sum(1);full=((mb[:,:9]<=15).sum(1)+(mb[:,9]<=15))
    print('people',pop.sum(),'mean',(sb*pop).sum()/pop.sum(),'within 15 min of >=8:',pop[full>=8].sum()/pop.sum(),'all 10',pop[full==10].sum()/pop.sum(),{NAMES[i]:round(float(pop[mb[:,i]<=15].sum()/pop.sum()),3) for i in range(11)})
    o=np.argsort(sb);cw=np.cumsum(pop[o])/pop.sum();print('people percentiles',[round(float(sb[o][np.searchsorted(cw,q)])) for q in(.05,.1,.25,.5,.75,.9,.95,.99)])
    pickle.dump((bl,mb,pb),open('blocks15.pkl','wb'))
    # for the "what if" switches: lots within a 10-minute walk of a Red, Purple or coming Blue Line station
    sn,so=K.snap([K.XY(q[:2]) for t in T['stations'] for q in t['p']]);R=K.near(K.ptr,K.dst,K.ww,K.n,sn,so,1,30.)[:,0]
    ln,lo=K.snap([K.XY(r[1:]) for r in rows]);d10=np.min([np.where(ln[:,z]>=0,R[ln[:,z]]+lo[:,z],99) for z in(0,1)],0);json.dump((d10<=10).astype(int).tolist(),open('near.json','w'));print('near rapid transit',int((d10<=10).sum()))

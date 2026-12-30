# models.pkl -> docs/data/towers.json (drawn as is) and tier list for the far-view tiles
import pickle,json,math,sys
R=20037508.342789244
ll=lambda x,y:[round(x/R*180,7),round(math.degrees(2*math.atan(math.exp(y/R*math.pi))-math.pi/2),7)]
INFO={207137:dict(name='Salesforce Tower',tall=213.7,pub=1),211087:dict(name='OneAmerica Tower'),195859:dict(name='Signia Hilton',tall=134.4,pub=1,new=1),201414:dict(name='JW Marriott'),189473:dict(name='Lucas Oil Stadium')}
A=pickle.load(open('models.pkl','rb'));out=[]
for i,ps in A.items():
    o=dict(id=int(i),**INFO.get(i,{}),parts=[])
    for q in ps:
        d=dict(r=[ll(*c) for c in list(q['p'].exterior.coords)[:-1]],b=round(float(q['b']),1),h=round(float(q['h']),1))
        hs=[[ll(*c) for c in list(k.coords)[:-1]] for k in q['p'].interiors]
        if hs:d['holes']=hs
        if 'z' in q:d['z']=[round(float(v),1) for v in q['z']]
        if q.get('top') is not None:d['t']=[ll(*c) for c in list(q['top'].exterior.coords)[:-1]]
        o['parts'].append(d)
    out.append(o)
json.dump(out,open(sys.argv[1],'w'),separators=(',',':'));print(len(out),'buildings',sum(len(o['parts']) for o in out),'parts')

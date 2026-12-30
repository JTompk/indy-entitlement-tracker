# all county footprints, web mercator, as gzip'd json chunks by OBJECTID range
import json,gzip,os,time,urllib.request as u,urllib.parse as q
from concurrent.futures import ThreadPoolExecutor
U='https://gis.indy.gov/server/rest/services/OpenData/OpenData_Boundaries/MapServer/12/query?'
os.makedirs('foot',exist_ok=True)
ids=json.load(u.urlopen(U+q.urlencode({'where':'1=1','returnIdsOnly':'true','f':'json'}),timeout=120))['objectIds'];ids.sort();print(len(ids),flush=True)
def job(k):
    f=f'foot/{k:04d}.json.gz'
    if os.path.exists(f):return 0
    a=ids[k*1000:(k+1)*1000]
    for t in range(5):
        try:
            d=q.urlencode({'where':f'OBJECTID>={a[0]} AND OBJECTID<={a[-1]}','outFields':'OBJECTID','outSR':3857,'geometryPrecision':2,'maxAllowableOffset':0.25,'f':'json'}).encode()
            j=json.load(u.urlopen(U,d,timeout=120))
            if 'features' not in j or len(j['features'])<len(a):raise Exception(str(j)[:100]+str(len(j.get('features',[]))))
            gzip.open(f,'wt').write(json.dumps([[x['attributes']['OBJECTID'],x['geometry']['rings']] for x in j['features'] if x.get('geometry')],separators=(',',':')));return 1
        except Exception as e:err=e;time.sleep(2*t+1)
    print('FAIL',k,err,flush=True)
with ThreadPoolExecutor(4) as ex:
    for i,_ in enumerate(ex.map(job,range((len(ids)+999)//1000))):
        if i%50==0:print(i,flush=True)
print('done')

"""
Step 1. Downloads for both indexes: streets, sidewalks, trails, zoning, floodplain, parks, schools, child care, libraries
and bus stops from the city; groceries (USDA), pharmacies (Indiana Department of Health), jobs and blocks (Census).
"""
import requests,json,time,sys,os
from concurrent.futures import ThreadPoolExecutor
S=requests.Session();B='https://gis.indy.gov/server/rest/services/'
L={'streets':('MapIndy/Zoning/MapServer/30','FULL_STNAME,T_FARE,PROP_ROW'),'center':('OpenData/OpenData_Transportation/MapServer/13','TFARE,STRLEVEL,STRSUBTYPE,OPER_STATUS,FULL_STNAME'),
'trails':('OpenData/OpenData_Transportation/MapServer/9','NAME,OPER_STATUS,TRAILCLASS'),'walks':('OpenData/OpenData_Transportation/MapServer/16','PHOTOYEAR,CONDITION'),
'zoning':('MapIndy/Zoning/MapServer/6','LABEL'),'compact':('MapIndy/Zoning/MapServer/21','COMPACTCONTEXTAREA'),'tod':('MapIndy/Zoning/MapServer/32','OBJECTID'),'ihpc':('MapIndy/Zoning/MapServer/18','OBJECTID'),
'flood':('OpenData/OpenData_PlanningZoning/MapServer/5','FLDCODE,FLOOD_ZONE'),'parks':('OpenData/OpenData_Recreation/MapServer/0','NAME,CLASS'),
'stops':('OpenData/OpenData_Transportation/MapServer/4','IDENTIFIER'),
'lib':('sde_Education/sde_Education/MapServer/0','NAME'),'day':('sde_Education/sde_Education/MapServer/1','FACILITY_NAME,PROVIDERTYPE'),'school':('sde_Education/sde_Education/MapServer/2','SCHOOLNAME,TYPE')}
def q(u,p):
    for t in range(7):
        try:
            r=S.post(B+u+'/query',data=p,timeout=150);j=r.json()
            if 'error' not in j:return j
            e=j['error']
        except Exception as x:e=x
        time.sleep(4*(t+1))
    raise SystemExit(f'{u} {e}')
for k,(u,f) in L.items():
    if os.path.exists(k+'.json'):continue
    oid=[x['name'] for x in S.get(B+u+'?f=json',timeout=60).json()['fields'] if x['type']=='esriFieldTypeOID'][0]
    ids=sorted(q(u,dict(where='1=1',returnIdsOnly='true',f='json'))['objectIds']);n=1000 if k not in('flood','zoning') else 400
    def part(i):
        c=ids[i:i+n];return q(u,dict(where=f'{oid}>={c[0]} AND {oid}<={c[-1]}',outFields=f,outSR=4326,geometryPrecision=6,f='geojson')).get('features',[])
    with ThreadPoolExecutor(4) as p:F=[x for r in p.map(part,range(0,len(ids),n)) for x in r]
    json.dump(F,open(k+'.json','w'));print(k,len(ids),len(F),flush=True)

# federal grocery list (stores that take SNAP), state pharmacy list, census jobs and blocks
def pages(u,p):
    out=[]
    while 1:
        f=S.get(u+'/query',params={**p,'outSR':4326,'resultOffset':len(out),'resultRecordCount':1000,'f':'geojson'},timeout=120).json().get('features',[]);out+=f
        if len(f)<1000:return out
json.dump(pages('https://services1.arcgis.com/RLQu0rK7h4kbsBq5/arcgis/rest/services/snap_retailer_location_data/FeatureServer/0',dict(where="State='IN' AND County='MARION'",outFields='Store_Name,Store_Type')),open('snap.json','w'))
json.dump(pages('https://services5.arcgis.com/f2aRfVsQG7TInso2/arcgis/rest/services/Indiana_Pharmacies/FeatureServer/0',dict(where='1=1',geometry='-86.34,39.62,-85.92,39.94',geometryType='esriGeometryEnvelope',inSR=4326,outFields='Pharmacy_Name,Secondary')),open('pharm.json','w'))
import csv,gzip,io,collections
r=S.get('https://lehd.ces.census.gov/data/lodes/LODES8/in/wac/in_wac_S000_JT00_2023.csv.gz',timeout=300);J=collections.Counter()
for q_ in csv.DictReader(io.TextIOWrapper(gzip.open(io.BytesIO(r.content)))):
    if q_['w_geocode'].startswith('18097'):J[q_['w_geocode']]=int(q_['C000'])
json.dump(J,open('jobs.json','w'))
T='https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/tigerWMS_Census2020/MapServer';lid=[l['id'] for l in S.get(T+'?f=json',timeout=60).json()['layers'] if l['name']=='Census Blocks'][0];out={};n=0
while 1:
    F=S.get(f'{T}/{lid}/query',params=dict(where="STATE='18' AND COUNTY='097'",outFields='GEOID,INTPTLAT,INTPTLON,POP100',returnGeometry='false',resultOffset=n,resultRecordCount=5000,orderByFields='GEOID',f='json'),timeout=120).json().get('features',[]);n+=len(F)
    for f in F:a=f['attributes'];out[a['GEOID']]=(float(a['INTPTLON']),float(a['INTPTLAT']),a['POP100'])
    if not F:break
json.dump(out,open('blocks.json','w'));print('blocks',len(out),'jobs',sum(J.values()))

import json,urllib.request as u,urllib.parse as q
U='https://gis.indy.gov/server/rest/services/sde_Parks/sde_Parks/MapServer/2/query?'
K=[('ball',('softball','softfball','baseball')),('grass',('soccer','football')),('court',('tennis','basket','baskt','volleyball','badminton')),('pool',('pool','spray','water slide','beach','fountain')),('play',('playground','swing','skate','bmx'))]
j=json.load(u.urlopen(U+q.urlencode({'where':'1=1','outFields':'TYPE','outSR':4326,'geometryPrecision':6,'maxAllowableOffset':0.000005,'f':'geojson'}),timeout=100));o=[]
for f in j['features']:
    t=(f['properties']['TYPE']or'').lower();k=next((k for k,w in K if any(x in t for x in w)),None)
    if k and f['geometry']:o.append({'type':'Feature','properties':{'k':k},'geometry':f['geometry']})
json.dump({'type':'FeatureCollection','features':o},open('../../docs/data/park_fields.geojson','w'),separators=(',',':'));print(len(j['features']),len(o))

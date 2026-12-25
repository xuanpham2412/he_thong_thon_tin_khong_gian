"""Trích mạng đường từ XML OpenStreetMap bằng thư viện chuẩn Python 3."""
from pathlib import Path
import xml.etree.ElementTree as ET
import json
base=Path(__file__).resolve().parent
root=ET.parse(base/'map.osm').getroot()
points={}
for node in root.findall('node'):
    x,y=float(node.get('lon')),float(node.get('lat'))
    if 105.845<=x<=105.854 and 21.031<=y<=21.039:
        points[node.get('id')]=[x,y]
ids={}
edges=[]
classes='primary secondary tertiary residential unclassified living_street primary_link secondary_link tertiary_link'.split()
for way in root.findall('way'):
    tags={t.get('k'):t.get('v') for t in way.findall('tag')}
    if tags.get('highway') not in classes: continue
    access=next((tags[k] for k in ('motorcar','motor_vehicle','vehicle','access') if k in tags),'yes')
    if access in ('private','no','customers','delivery','destination'): continue
    direction=tags.get('oneway','yes' if tags.get('junction')=='roundabout' else 'no')
    refs=[n.get('ref') for n in way.findall('nd')]
    if direction=='-1': refs.reverse()
    for a,b in zip(refs,refs[1:]):
        if a not in points or b not in points or points[a]==points[b]: continue
        i=ids.setdefault(a,len(ids))
        j=ids.setdefault(b,len(ids))
        edges.append([i,j,tags.get('name','Đường chưa có tên'),direction in ('yes','1','true','-1')])
nodes=[points[k] for k in ids]
net=dict(nodes=nodes,edges=edges,title='Phố cổ Hà Nội',source='© OpenStreetMap contributors • ODbL 1.0')
(base/'data.js').write_text('window.NET='+json.dumps(net,ensure_ascii=False)+';\n',encoding='utf-8')
print(len(nodes),len(edges),sum(e[3] for e in edges),len(set(e[2] for e in edges)))
print(edges[:8])

from pathlib import Path
import csv, math, networkx as nx, platform
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
 b=pw.chromium.launch(channel="chrome");p=b.new_page(offline=True)
 p.goto(Path("index.html").resolve().as_uri())
 net=p.evaluate('NET');pts=net['nodes'];g=nx.DiGraph()
 print(platform.python_version(),nx.__version__,b.version)
 def dist(i,j):
  a,x=map(math.radians,pts[i]);c,y=map(math.radians,pts[j])
  return 6371000*math.atan2(math.hypot(math.cos(y)*math.sin(c-a),math.cos(x)*math.sin(y)-math.sin(x)*math.cos(y)*math.cos(c-a)),math.sin(x)*math.sin(y)+math.cos(x)*math.cos(y)*math.cos(c-a))
 for i,j,name,one in net['edges']:
  g.add_edge(i,j,weight=dist(i,j))
  if not one:g.add_edge(j,i,weight=dist(i,j))
 print(len(g),g.size(),sorted(map(len,nx.strongly_connected_components(g)),reverse=True)[:6],nx.number_weakly_connected_components(g))
 with open('all.csv','w',newline='') as f:
  w=csv.writer(f);w.writerow(['A','B','NetworkX_m','Dijkstra_nodes','Astar_nodes'])
  for i in range(len(pts)):
   d=nx.single_source_dijkstra_path_length(g,i)
   rows=p.evaluate("""i=>N.map((_,j)=>[false,true].map(flag=>{
    const r=solve(i,j,flag),v=r.path;
    if(i===j&&(v.length!==1||r.distance!==0||r.count!==1))throw Error('same');if(!v.length){if(r.distance!==Infinity)throw Error('unreachable')}
    else if(v[0]!==i||v.at(-1)!==j||Math.abs(v.slice(1).reduce((s,u,k)=>s+G[v[k]].find(x=>x[0]===u)[1],0)-r.distance)>1e-5)throw Error('path')
    return [r.distance,r.count]}))""",i)
   for j,((a,x),(h,y)) in enumerate(rows):
    if j in d: assert max(abs(a-d[j]),abs(h-d[j]))<1e-5
    else:assert a==h==float('inf') or a==h==None
    w.writerow([i,j,round(d[j],6) if j in d else '',x,y])
 print('OK')


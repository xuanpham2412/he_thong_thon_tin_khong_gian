from pathlib import Path
from playwright.sync_api import sync_playwright
import networkx as nx,math,json,csv
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome',headless=True)
 p=b.new_page(viewport={'width':1360,'height':850});p.on('pageerror',lambda e:print(e))
 p.goto(Path('index.html').resolve().as_uri())
 n=p.evaluate('NET'); pts=n['nodes']
 def dist(i,j):
  a,x=map(math.radians,pts[i]);c,y=map(math.radians,pts[j])
  return 6371000*math.atan2(math.hypot(math.cos(y)*math.sin(c-a),math.cos(x)*math.sin(y)-math.sin(x)*math.cos(y)*math.cos(c-a)),math.sin(x)*math.sin(y)+math.cos(x)*math.cos(y)*math.cos(c-a))
 g=nx.DiGraph()
 for i,j,name,one in n['edges']:
  g.add_edge(i,j,weight=dist(i,j))
  if not one:g.add_edge(j,i,weight=dist(i,j))
 r=p.evaluate('run()');s,t=r['s'],r['t'];print(r)
 p.wait_for_timeout(500);p.screenshot(path='capture.png',full_page=True)
 d=dict(nx.all_pairs_dijkstra_path_length(g))
 u,v=max(((i,j) for i,j in g.edges if i in d[j] and dist(i,j)>40),key=lambda z:d[z[1]][z[0]]-dist(*z))
 pairs=[[s,t],[t,s],[u,v],[v,u],[s,s],next([i,j] for i in g for j in g if j not in d[i])]
 pairs.extend([[i,(i*37+11)%len(pts)] for i in range(len(pts))])
 rows=[]
 for (i,j),(a,h) in zip(pairs,p.evaluate('pairs=>pairs.map(([i,j])=>[solve(i,j,false),solve(i,j,true)])',pairs)):
  ref=d[i].get(j)
  for x in (a,h):
   path=x['path']
   if ref==None:assert not path
   else:assert path[0]==i and path[-1]==j and abs(x['distance']-ref)<1e-5 and abs(sum(g[m][k]['weight'] for m,k in zip(path,path[1:]))-ref)<1e-5
  rows.append([i,j,round(dist(i,j),2),round(ref,2) if ref!=None else '-',a['count'],h['count']])
 print(rows[:6])
 with open('test.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['A','B','Truc tiep m','NetworkX m','Dijkstra nodes','A* nodes']);w.writerows(rows)


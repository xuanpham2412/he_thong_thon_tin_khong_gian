from pathlib import Path
import csv,networkx as nx, json, math
net=json.loads(Path('data.js').read_text(encoding='utf8')[11:-2])
g=nx.DiGraph()
def cost(i,j):
 a,x=map(math.radians,net['nodes'][i]);b,y=map(math.radians,net['nodes'][j])
 return 12742000*math.asin(math.sqrt(math.sin((x-y)/2)**2+math.cos(x)*math.cos(y)*math.sin((a-b)/2)**2))
for i,j,name,one in net['edges']:
 g.add_edge(i,j,w=cost(i,j))
 if not one:g.add_edge(j,i,w=cost(i,j))
ug=g.to_undirected()
for i,j in [(232,404),(1,0),(0,2),(404,232)]:
 print(i,j,'undirected',nx.shortest_path_length(ug,i,j,weight='w'))
 if nx.has_path(g,i,j):
  a=nx.single_source_shortest_path(g,i)[j];b=nx.dijkstra_path(g,i,j,weight='w')
  print('bfs',len(a)-1,nx.path_weight(g,a,'w'),'optimal',len(b)-1,nx.path_weight(g,b,'w'))
for i in g:
 for j,a in nx.single_source_shortest_path(g,i).items():
  if len(a)>8:continue
  b=nx.dijkstra_path(g,i,j,weight='w')
  if len(b)>len(a) and nx.path_weight(g,a,'w')>1.4*nx.path_weight(g,b,'w'):
   print('example',a,b,nx.path_weight(g,a,'w'),nx.path_weight(g,b,'w'));quit()

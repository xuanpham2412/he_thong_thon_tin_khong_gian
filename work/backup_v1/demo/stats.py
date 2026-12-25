import csv,statistics as st
r=[(float(z) if z else None,int(a),int(b)) for i,j,z,a,b in list(csv.reader(open('all.csv')))[1:] if i!=j]
for lo,hi in [(0,500),(500,1000),(1000,1500),(1500,1e6),(0,1e6),(-1,0)]:
 v=[(a,b) for z,a,b in r if lo<=(z if z else -1)<hi]
 x,y=zip(*v); print(lo,hi,len(v),sum(a>b for a,b in v),sum(a<b for a,b in v),*[round(k,2) for k in [st.mean(x),st.mean(y),st.median(x),st.median(y),100*(1-sum(y)/sum(x))]])

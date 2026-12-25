from pathlib import Path
t=Path("work/old/index.html").read_text(encoding='utf8')
t=t.replace("done=[],q=[]","done=[],order=[],q=[]").replace("done[u]=true;count++","done[u]=true;order.push(u);count++").replace("count,path:path.reverse()","count,order,path:path.reverse()")
Path('demo/index.html').write_text(t,encoding='utf8')
t=t.replace('</style>',"""header{padding:13px 3%}main{margin:14px auto;gap:14px}article,aside{padding:15px}article{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap}h2{font-size:20px}#stats{font-size:13px;margin:0}select{padding:9px;color:#123647;border:1px solid #b4c8cf;background:white;border-radius:8px;font:inherit}nav{display:flex;align-items:center;gap:6px;flex-wrap:wrap;padding:9px 14px;background:#f4f8fa;font-size:13px}nav button{padding:5px 11px}button[aria-pressed=true]{background:#0c7168;color:white}#step{flex:1;min-width:80px;accent-color:#007e72}svg{background:#edf3f4;height:clamp(360px,55vh,720px)}figure{background:#edf3f4}#coords{font:12px/1.6 Consolas,monospace}output{margin:8px 0}hr{margin:10px 0}td,th{padding:6px 3px}details{margin:8px 0;max-height:220px;overflow:auto}summary{cursor:pointer;font-weight:bold}#roads{margin-bottom:5px}#hint{font-size:13px}footer{padding:9px 14px}.zoom{position:absolute;right:12px;bottom:10px;display:grid;gap:4px}.zoom button{padding:6px 10px}#meter{position:absolute;bottom:12px;left:14px;font-size:12px;text-align:center;border:2px solid #284959;border-top:0}#count{min-width:68px}#cases{max-width:100%}</style>""")
t=t.replace('<small>MẠNG ĐƯỜNG</small>','<div>').replace('</article>',"""</div><select aria-label="Tình huống" id="cases"><option value="">Chọn tình huống</option><option value="232,404">01 · Tuyến xuyên khu phố</option><option value="404,232">02 · Hành trình về</option><option value="0,1">03 · Phố Mã Mây</option><option value="1,0">04 · Vòng tránh một chiều</option><option value="232,232">05 · Trùng hai điểm</option><option value="0,2">06 · Không có tuyến</option></select></article>""")
t=t.replace('</figure>',"""<div id="meter">100 m</div><div class="zoom"><button id="plus" aria-label="Phóng to">＋</button><button id="minus" aria-label="Thu nhỏ">−</button><button id="home">1×</button></div></figure>
<nav><b>Đỉnh chốt</b><button id="off">Ẩn</button><button id="dj">Dijkstra</button><button id="ast">A*</button><button id="play">▶ Phát</button><input type="range" min="0" value="0" id="step" aria-label="Bước chốt"><span id="count"></span></nav>""")
t=t.replace('<button id="reset">','<details><summary>Chi tiết từng cung</summary><table><thead><tr><th>Cung</th><th>Mét</th><th>Cộng dồn</th></tr></thead><tbody id="legs"></tbody></table></details><div id="coords"></div><button id="reset">').replace('<g id="route"','<g id="visited" pointer-events="none"></g><g id="route"')
t=t.replace('function run(s=A,t=B){',"""
let current,mode='off',timer=null,z=1,center=[420,250];
function zoom(v,focus=center){
 z=Math.max(1,Math.min(4,v));
 center=z===1?[420,250]:focus;
 svg.setAttribute('viewBox',[center[0]-420/z,center[1]-250/z,840/z,500/z].join(' '));
 const scale=svg.getScreenCTM().a;
 $('meter').style.width=100*k/(6371000*rad)*scale+'px';
}
window.addEventListener('resize',()=>zoom(z));
$('plus').onclick=()=>zoom(z*1.4,current?P[current.s].map((x,i)=>(x+P[current.t][i])/2):center);
$('minus').onclick=()=>zoom(z/1.4);$('home').onclick=()=>zoom(1);
svg.onwheel=e=>{e.preventDefault();const pt=new DOMPoint(e.clientX,e.clientY).matrixTransform(svg.getScreenCTM().inverse());zoom(z*(e.deltaY<0?1.3:1/1.3),[pt.x,pt.y])};
function stop(){clearInterval(timer);timer=null;$('play').textContent='▶ Phát'}
function show(){
 const m=+$('step').value,arr=current&&mode!=='off'?current[mode].order:[];
 $('count').textContent=arr.length?m+' / '+arr.length:'';
 $('visited').innerHTML=arr.slice(0,m).map((i,j)=>'<circle cx="'+P[i][0]+'" cy="'+P[i][1]+'" r="'+(j===m-1?6:3.8)+'" fill="'+(j===m-1?'#b4214d':mode==='dj'?'#155dba':'#d95010')+'" opacity=".78"/>').join('')
}
function layer(id){
 stop();mode=current?id:'off';
 for(const x of ['dj','ast','off'])$(x).setAttribute('aria-pressed',x===mode);
 $('step').disabled=mode==='off';$('step').max=mode==='off'?0:current[mode].count;$('step').value=$('step').max;show()
}
for(const id of ['dj','ast','off'])$(id).onclick=()=>layer(id);
$('step').oninput=()=>{stop();show()};
$('play').onclick=()=>{
 if(!current)return;if(timer)return stop();if(mode==='off')layer('dj');
 const v=$('step');if(+v.value>=+v.max)v.value=0;
 $('play').textContent='Ⅱ Dừng';timer=setInterval(()=>{v.value=+v.value+1;show();if(+v.value>=+v.max)stop()},28)
};
$('cases').onchange=e=>{if(e.target.value)run(...e.target.value.split(',').map(Number))};
function run(s=A,t=B){""")
t=t.replace(' return {s,t,dijkstra:d,astar:a}',"""
 current={s,t,dj:d,ast:a};layer('off');zoom(1);
 $('cases').value=[...$('cases').options].some(o=>o.value===[s,t].join(','))?[s,t].join(','):'';
 let sum=0;$('legs').innerHTML=d.path.slice(1).map((v,j)=>{const u=d.path[j],w=dist(u,v);sum+=w;return '<tr><td>'+u+' → '+v+'</td><td>'+w.toFixed(2)+'</td><td>'+sum.toFixed(2)+'</td></tr>'}).join('');
 $('coords').textContent='Trực tiếp '+dist(s,t).toFixed(2)+' m'+(ok&&s!==t?' · Hệ số vòng '+(sum/dist(s,t)).toFixed(2):'');
 return {s,t,dijkstra:d,astar:a}""")
t=t.replace("pending=true;","current=null;layer('off');$('cases').value='';$('coords').textContent=$('legs').textContent='';pending=true;")
Path('demo/index.html').write_text(t,encoding='utf8')
t=t.replace('</select>', '<option value="8,430">07 · Ít cung hay ít mét?</option></select>').replace('<small>LỘ TRÌNH DIJKSTRA','<label><input style="display:inline;width:auto" type="checkbox" id="bfs"> So với BFS (ít cung nhất)</label><p id="compare"></p><small>LỘ TRÌNH DIJKSTRA')
t=t.replace('function run(s=A,t=B){',"""
function compare(){
 $('compare').textContent='';$('alt')?.remove();
 if(!current||!$('bfs').checked||!current.dj.path.length)return;
 const {s,t,dj}=current,prev=[],q=[s];prev[s]=-1;
 for(const u of q){if(u===t)break;for(const [v] of G[u])if(prev[v]===undefined){prev[v]=u;q.push(v)}}
 let path=[],sum=0;
 for(let v=t;v!==-1;v=prev[v]){path.push(v);if(v!==s)sum+=dist(prev[v],v)}
 $('compare').textContent='BFS (tím) · '+(path.length-1)+' cung · '+sum.toFixed(2)+' m. Dijkstra · '+(dj.path.length-1)+' cung.';
 $('route').insertAdjacentHTML('afterbegin','<polyline id="alt" fill="none" stroke="#862ac3" stroke-width="10" points="'+path.map(v=>P[v]).join(' ')+'"/>')
}
$('bfs').onchange=compare;
function run(s=A,t=B){""").replace("current={s,t,dj:d,ast:a};","current={s,t,dj:d,ast:a};$('bfs').checked=s===8&&t===430;compare();").replace("current=null;layer","current=null;compare();layer")
Path('demo/index.html').write_text(t,encoding='utf8')
t=t.replace('</style>',"""#teach{color:#fff;background:#205368;border:1px solid #7095a6;padding:6px 18px}#lesson{display:none}.talk #lesson{display:flex;flex-direction:column;justify-content:center;gap:2vh;padding:3vw 2.4vw}.talk main{grid-template-columns:55% 1fr;gap:0;background:white;margin:0 auto;width:100%;max-width:none}.talk section,.talk aside{border:0;border-radius:0}.talk #panel,.talk #cases,.talk header small{display:none}.talk svg{height:60vh}.talk #lesson h2{font-size:clamp(25px,2.8vw,52px);line-height:1.15}.talk #lesson p{font-size:clamp(17px,1.55vw,32px);color:#2f4c60}.talk #lesson b{color:#087368;font-size:clamp(19px,2vw,35px)}.talk #lesson button{font-size:18px;margin-right:10px}.talk #lesson button:last-child{background:#116f65;color:white}.talk #map{pointer-events:none}.talk .zoom{display:none}@media(max-width:840px){.talk main{display:flex;flex-direction:column-reverse}.talk svg{height:42vh}header h1{font-size:17px}#teach{font-size:13px}}</style>""").replace('</header>','<button id="teach">Trình chiếu</button></header>').replace('<aside><form','<aside id="panel"><form').replace('</aside></main>',"""</aside><aside id="lesson"><small id="pos"></small><h2 id="subject"></h2><b id="key"></b><p id="explain"></p><div><button id="back">← Trước</button><button id="next">Tiếp →</button></div></aside></main>""")
t=t.replace('</script></html>',"""
const lessons=[
 [232,404,'off','Tìm đường ngắn nhất ở Phố cổ Hà Nội','Hệ thống thông tin không gian','Làm thế nào để tìm tuyến ngắn nhất khi một số đoạn phố chỉ cho phép đi một chiều?'],
 [0,1,'off','Đi 115,60 m, về bao xa?','Phố Mã Mây','Hai đầu đoạn phố có tọa độ cố định. Thuộc tính oneway của OpenStreetMap cho phép đi trực tiếp từ nút 0 tới nút 1.'],
 [1,0,'off','Đường về dài 864,37 m','Chênh lệch 748,77 m','Từ nút 1, tuyến về đi qua Hàng Bạc, Hàng Ngang, Hàng Buồm, Hàng Giầy và Lương Ngọc Quyến. Nếu bỏ chiều lưu thông, ta sẽ chọn nhầm lối đi ngược.'],
 [404,232,'off','Từ đoạn phố đến đồ thị','352 + 2 × 227 = 806 cung','Mỗi đoạn một chiều tạo một cung. Mỗi đoạn hai chiều tạo hai cung. Chương trình dùng tọa độ WGS 84 và công thức Haversine để tính chiều dài từng cung theo mét.'],
 [8,430,'off','Tuyến ít cung hơn lại dài hơn','6 cung dài 324,75 m','BFS chọn tuyến tím có ít cung nhất. Dijkstra và A* đi qua 7 cung, tổng cộng 221,92 m. Đi thêm một cung giúp giảm 102,83 m.'],
 [232,404,'dj','Dijkstra ưu tiên quãng đường đã đi','409 đỉnh đã chốt','Từ nút 232, thuật toán lấy đỉnh có chi phí đã biết nhỏ nhất. Khi chốt đỉnh 404, chiều dài tối ưu là 1.416,06 m.'],
 [232,404,'ast','A* dùng vị trí đích để định hướng','124 đỉnh đã chốt','A* cộng thêm khoảng cách trực tiếp tới đích vào chi phí đã đi. Ước lượng này không vượt quá chi phí còn lại. Tuyến vẫn dài 1.416,06 m.'],
 [0,2,'ast','Tại sao không tới được nút 2?','450 đỉnh có thể tới từ nút 0','Trong bản trích, nút 2 không có cung đi vào. Cả hai thuật toán xét hết miền đến được. Nếu bỏ hướng, hai nút nối lại bằng một đường dài 962,46 m.'],
 [232,404,'off','Kiểm chứng trên toàn mạng','531 × 531 = 281.961 cặp','Dijkstra và A* khớp với NetworkX. Có 201.330 cặp khác điểm có tuyến, 80.100 cặp không có tuyến và 531 cặp trùng điểm.'],
 [232,404,'ast','A* giảm 62,80% số đỉnh chốt','225,26 so với 83,80 đỉnh','Đây là số trung bình trên các cặp khác điểm có tuyến. Thời gian chạy còn phụ thuộc chi phí tính toán. Mô hình chưa xét cấm rẽ, lịch phố đi bộ và giao thông thực tế.']
];
let pos=-1;
function teach(i){
 pos=i>=lessons.length?-1:Math.max(-1,i);document.body.classList.toggle('talk',pos>=0);
 $('teach').textContent=pos<0?'Trình chiếu':'Về demo';
 if(pos<0){run();return}
 const [s,t,id,title,key,txt]=lessons[pos];run(s,t);layer(id);
 if(pos===4)zoom(2.2,P[s].map((x,j)=>(x+P[t][j])/2));
 $('subject').textContent=title;$('key').textContent=key;$('explain').textContent=txt;
 $('pos').textContent='CHUYÊN ĐỀ GIS     /     '+(pos+1)+' TRÊN '+lessons.length;
 $('back').disabled=pos===0;$('next').textContent=pos===lessons.length-1?'Mở demo':'Tiếp →'
}
$('teach').onclick=()=>teach(pos<0?0:-1);$('back').onclick=()=>teach(pos-1);$('next').onclick=()=>teach(pos+1);
document.addEventListener('keydown',e=>{if(pos<0)return;if(e.key==='Escape')teach(-1);if(e.target.id==='step')return;if(e.key==='ArrowRight')teach(pos+1);if(e.key==='ArrowLeft'&&pos)teach(pos-1)});
if(location.hash==='#trinhchieu')teach(0);
</script></html>""")
t=t.replace('→ Một chiều','<b style="color:#862ac3">━ BFS</b>　→ Một chiều').replace('Đỉnh chốt là số nút đã xác định khoảng cách tối ưu khi kết thúc tìm kiếm, tính cả đích nếu đến được.','Mỗi đỉnh chốt đã có chi phí tối ưu. Số đếm gồm cả đích nếu tới được.')
Path('demo/index.html').write_text(t,encoding='utf8')

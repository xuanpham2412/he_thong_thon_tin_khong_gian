from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome');p=b.new_page(viewport={'width':1320,'height':840},offline=True);p.on('pageerror',lambda e:print(e))
 p.goto(Path('index.html').resolve().as_uri())
 for a in ['dj','ast']:
  p.click('#'+a);p.locator('figure').screenshot(path='../work/'+a+'.png');print(p.inner_text('#count'))
 p.click('#play');p.wait_for_timeout(250);p.click('#play');print(p.inner_text('#count'))
 for i,v in enumerate(['0,1','1,0','232,232','0,2','404,232','232,404']):
  p.select_option('#cases',v);print(p.inner_text('#results'))
  if i<2:p.locator('figure').screenshot(path='../work/f%d.png'%i)
 p.click('#plus');p.click('#home');p.click('#swap');p.click('#reset')
 print(p.evaluate('run(1,0).dijkstra.path'),p.inner_text('#roads'))
 p.evaluate('run()');p.screenshot(path='capture.png',full_page=True)
 p.click('summary');print(p.inner_text('#legs')[:120])
 import pymupdf as f
 f.Pixmap(f.Pixmap('capture.png'),620,404).save('../work/preview.png')
 p.select_option('#cases','8,430');print(p.inner_text('#compare'))
 p.click('#plus');p.click('#plus');p.locator('figure').screenshot(path='../work/bfs.png')
 for fn in ['dj','ast','f0','f1','bfs']:
  img=f.Pixmap('../work/'+fn+'.png');print(fn,img.width,img.height)
  if fn!='bfs':
   doc=f.open();pg=doc.new_page(width=img.width,height=img.height);pg.insert_image(pg.rect,pixmap=img)
   pg.get_pixmap(clip=f.Rect(165,0,img.width-165,img.height)).save('../work/'+fn+'c.png')
 p.set_viewport_size({'width':1050,'height':390})
 p.set_content('<style>body{margin:28px;font:21px Arial;color:#12364b}b{font-size:18px}div{display:flex;align-items:center;margin:15px 0}span{width:190px}section{height:24px;margin:5px;background:#153d5b;color:white;text-align:right;padding:3px 10px}section+section{background:#08766a}</style><b>ĐỈNH CHỐT TRUNG BÌNH　 /　 Dijkstra (xanh đậm) và A* (xanh lá)</b>'+''.join(f'<div><span>{s}</span><article><section style="width:{a*1.7}px">{a}</section><section style="width:{b*1.7}px">{b}</section></article></div>' for s,a,b in [('Dưới 500 m',68.15,24.75),('500 – dưới 1.000 m',241.28,76.76),('1.000 – dưới 1.500 m',372.43,168.42),('Từ 1.500 m',435.81,278.68)]))
 p.screenshot(path='../work/chart.png',full_page=True)

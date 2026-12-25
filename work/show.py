from pathlib import Path
from playwright.sync_api import sync_playwright
import pymupdf as f
with sync_playwright() as w:
 b=w.chromium.launch(channel='chrome');p=b.new_page(offline=True,viewport={'width':1366,'height':768})
 p.on('pageerror',lambda e:print(e))
 p.goto(Path('demo/index.html').resolve().as_uri()+'#trinhchieu')
 m=f.Pixmap(f.csRGB,(0,0,820,1160),False);m.clear_with(225)
 for i in range(10):
  print(i,p.evaluate('[pos,document.body.scrollHeight]'));assert i==p.evaluate('pos')
  a=f.Pixmap(f.Pixmap(p.screenshot()),405,228);a.set_origin(i%2*410,i//2*232);m.copy(a,a.irect)
  p.keyboard.press('ArrowRight')
 m.save('work/show.png')
 assert p.evaluate('pos')==-1
 p.set_viewport_size({'width':1320,'height':840});p.screenshot(path='demo/capture.png',full_page=True)

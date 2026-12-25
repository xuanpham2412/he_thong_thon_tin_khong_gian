import pymupdf as f
d=f.open('Bao-cao.pdf');m=f.Pixmap(f.csRGB,(0,0,1000,4*330),False);m.clear_with(225)
for i,p in enumerate(d):
 print(i+1,len(p.get_text()),p.get_text()[-32:].strip())
 a=p.get_pixmap(matrix=f.Matrix(.38,.38));a.set_origin(i%4*250,i//4*330);m.copy(a,a.irect)
m.save('work/m.png')

import pymupdf as f
d=f.open('Bao-cao.pdf')
for n in range(3):
 m=f.Pixmap(f.csRGB,(0,0,900,960),False);m.clear_with(221)
 for i,p in enumerate(list(d)[n*12:n*12+12]):
  a=p.get_pixmap(matrix=f.Matrix(.37,.37));a.set_origin(i%4*225,i//4*320);m.copy(a,a.irect)
 m.save('work/out%d.png'%n)
print(201330/281430,864.371/115.60392)
print(d[23].get_text()[300:620])

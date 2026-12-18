import sys, fitz
# side2.py orig.pdf new.pdf offset prefix pages...  (new page = orig page - offset)
a=fitz.open(sys.argv[1]); b=fitz.open(sys.argv[2]); off=int(sys.argv[3]); prefix=sys.argv[4]
print('new pages', b.page_count)
for spec in sys.argv[5:]:
    na=int(spec); nb=na-off
    pa=fitz.Pixmap(fitz.csRGB,a[na-1].get_pixmap(dpi=62))
    pb=fitz.Pixmap(fitz.csRGB,b[nb-1].get_pixmap(dpi=62)) if 0<nb<=b.page_count else fitz.Pixmap(fitz.csRGB,fitz.IRect(0,0,10,10),False)
    out=fitz.Pixmap(fitz.csRGB, fitz.IRect(0,0,pa.width+pb.width,max(pa.height,pb.height)), False); out.clear_with(255)
    pa.set_origin(0,0); pb.set_origin(pa.width,0); out.copy(pa,pa.irect); out.copy(pb,pb.irect)
    out.save(f'{prefix}{na}.png')

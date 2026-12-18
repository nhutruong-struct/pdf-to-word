import sys, fitz
a=fitz.open(sys.argv[1]); b=fitz.open(sys.argv[2]); prefix=sys.argv[3]
for spec in sys.argv[4:]:
    na,nb=map(int,spec.split(':'))
    pa=fitz.Pixmap(fitz.csRGB,a[na-1].get_pixmap(dpi=55)); pb=fitz.Pixmap(fitz.csRGB,b[nb-1].get_pixmap(dpi=55))
    out=fitz.Pixmap(fitz.csRGB, fitz.IRect(0,0,pa.width+pb.width,max(pa.height,pb.height)), False); out.clear_with(255)
    pa.set_origin(0,0); pb.set_origin(pa.width,0); out.copy(pa,pa.irect); out.copy(pb,pb.irect)
    out.save(f'{prefix}{na}.png')

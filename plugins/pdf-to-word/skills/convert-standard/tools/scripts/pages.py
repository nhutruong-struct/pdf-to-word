import sys, fitz
d=fitz.open(sys.argv[1]); prefix=sys.argv[2]; dpi=int(sys.argv[3]) if len(sys.argv)>3 else 50
a=int(sys.argv[4]) if len(sys.argv)>4 else 1; b=int(sys.argv[5]) if len(sys.argv)>5 else d.page_count
per=6
pages=list(range(a,b+1))
for g in range(0,len(pages),per):
    grp=pages[g:g+per]
    pix=[d[n-1].get_pixmap(dpi=dpi) for n in grp]
    tw,th=pix[0].width,pix[0].height
    o=fitz.Pixmap(fitz.csRGB,fitz.IRect(0,0,3*tw+20,2*th+10),False); o.clear_with(110)
    for k,p in enumerate(pix):
        r,c=divmod(k,3); p.set_origin(c*(tw+10),r*(th+10)); o.copy(p,p.irect)
    o.save(f'{prefix}{grp[0]:02d}.png')

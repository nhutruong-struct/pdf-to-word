import sys, fitz
a=fitz.open(sys.argv[1]); b=fitz.open(sys.argv[2]); prefix=sys.argv[3]; dpi=int(sys.argv[4]) if len(sys.argv)>4 else 38
pages=list(range(1, a.page_count+1))
per=4
for g in range(0, len(pages), per):
    grp=pages[g:g+per]
    tiles=[]
    for n in grp:
        pa=fitz.Pixmap(fitz.csRGB,a[n-1].get_pixmap(dpi=dpi)); pb=fitz.Pixmap(fitz.csRGB,b[n-1].get_pixmap(dpi=dpi))
        tiles.append((pa,pb))
    tw=tiles[0][0].width; th=tiles[0][0].height
    W=4*tw+30; H=2*th+10
    o=fitz.Pixmap(fitz.csRGB,fitz.IRect(0,0,W,H),False); o.clear_with(120)
    for k,(pa,pb) in enumerate(tiles):
        r,c=divmod(k,2)
        x=c*(2*tw+30); y=r*(th+10)
        pa.set_origin(x,y); o.copy(pa,pa.irect); pb.set_origin(x+tw+2,y); o.copy(pb,pb.irect)
    o.save(f'{prefix}{grp[0]:02d}.png')

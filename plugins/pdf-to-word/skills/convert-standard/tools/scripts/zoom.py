import sys, fitz
# zoom.py orig new out page[:page2] x0 y0 x1 y1 [dpi] [--rect2 x0 y0 x1 y1]
# Crops the same region of two PDFs, one above the other.  "page:page2" takes page2 of the second
# PDF (out.pdf pages are not source pages, and in a lane out.pdf starts at the lane's first page);
# --rect2 crops another region there.  To find a place by its text in both PDFs, use
# qa/reviewsheet.py with a line "p<page> | <source text>".
args=sys.argv[1:]; r2=None
if "--rect2" in args:
    i=args.index("--rect2"); r2=fitz.Rect(*map(float, args[i+1:i+5])); del args[i:i+5]
a=fitz.open(args[0]); b=fitz.open(args[1]); out=args[2]
n, _, n2 = args[3].partition(":"); n=int(n); n2=int(n2) if n2 else n
r=fitz.Rect(*map(float, args[4:8])); dpi=int(args[8]) if len(args)>8 else 90
pa=fitz.Pixmap(fitz.csRGB,a[n-1].get_pixmap(dpi=dpi,clip=r)); pb=fitz.Pixmap(fitz.csRGB,b[n2-1].get_pixmap(dpi=dpi,clip=r2 or r))
o=fitz.Pixmap(fitz.csRGB,fitz.IRect(0,0,max(pa.width,pb.width),pa.height+pb.height+6),False); o.clear_with(90)
pa.set_origin(0,0); o.copy(pa,pa.irect); pb.set_origin(0,pa.height+6); o.copy(pb,pb.irect); o.save(out)

import os
import sys, fitz
out = sys.argv[1]; names = sys.argv[2:]
d = fitz.open(); W = 560
imgs = [fitz.Pixmap(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ex", "img", n + ".png")) for n in names]
H = sum(p.height * W / p.width + 14 for p in imgs) + 4
pg = d.new_page(width=W + 40, height=H)
y = 2
for n, p in zip(names, imgs):
    h = p.height * W / p.width
    pg.insert_text((2, y + 9), n, fontsize=8, color=(1, 0, 0))
    pg.insert_image(fitz.Rect(36, y + 12, 36 + W, y + 12 + h), pixmap=p)
    pg.draw_rect(fitz.Rect(36, y + 12, 36 + W, y + 12 + h), color=(0.8, 0.8, 1), width=0.3)
    y += h + 14
pg.get_pixmap(dpi=200).save(out)

"""Render the project icon as a multi-resolution Windows ICO. Requires Pillow."""
from pathlib import Path
from PIL import Image, ImageDraw

folder = Path(__file__).resolve().parent
im = Image.new("RGBA", (1024, 1024))
d = ImageDraw.Draw(im)
def pts(values):
    return tuple(v * 4 for v in values)
d.rounded_rectangle(pts((8, 8, 248, 248)), radius=192, fill="#14263b")
d.polygon([pts(x) for x in [(48,65),(124,65),(148,89),(148,191),(48,191)]], fill="#e9f4ff")
d.polygon([pts(x) for x in [(124,65),(124,89),(148,89)]], fill="#8fb9db")
for y in (117,137,157):
    d.rounded_rectangle(pts((61,y-4,94,y+4)), radius=16, fill="#537b9c")
d.rectangle(pts((108,109,198,197)), fill="#32c5ad")
d.line([pts(x) for x in [(108,109),(153,134),(198,109)]], fill="#14263b", width=32, joint="curve")
d.line([pts((153,134)),pts((153,197))], fill="#14263b", width=32)
im = im.resize((256,256), Image.Resampling.LANCZOS)
im.save(folder / "icon.png")
im.save(folder / "icon.ico", sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])

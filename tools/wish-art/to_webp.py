"""Turns tools/wish-art/out/*.png into trimmed WebP files in softcard/web/assets/images/wish-art/."""
import pathlib, sys
from PIL import Image
here = pathlib.Path(__file__).parent
dest = here.parent.parent / "softcard" / "web" / "assets" / "images" / "wish-art"
dest.mkdir(parents=True, exist_ok=True)
names = sys.argv[1:]
for f in sorted((here / "out").glob("*.png")):
    if names and f.stem not in names:
        continue
    im = Image.open(f).convert("RGBA")
    box = None  # keep the canvas size: designs place art by its full picture
    if box:
        pad = 6
        im = im.crop((max(0, box[0] - pad), max(0, box[1] - pad), min(im.width, box[2] + pad), min(im.height, box[3] + pad)))
    im.save(dest / (f.stem + ".webp"), quality=86, method=6)
    print(f.stem, im.size, (dest / (f.stem + ".webp")).stat().st_size // 1024, "KB")

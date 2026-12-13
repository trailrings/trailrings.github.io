"""Resize + recompress referenced images; copy other referenced files. Prints size stats."""
import json, os, sys, shutil
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, ImageOps

ASSETS, UPLOADS, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
MAX_EDGE = int(os.environ.get("MAX_EDGE", 1600))
QUALITY = int(os.environ.get("QUALITY", 80))


def work(job):
    src, dst = job
    sp, dp = os.path.join(UPLOADS, src), os.path.join(OUT, dst)
    os.makedirs(os.path.dirname(dp), exist_ok=True)
    try:
        im = Image.open(sp)
        im = ImageOps.exif_transpose(im)
        im.thumbnail((MAX_EDGE, MAX_EDGE), Image.LANCZOS)
        if dst.endswith(".png"):
            im.save(dp, optimize=True)
        else:
            if im.mode != "RGB":
                im = im.convert("RGB")
            im.save(dp, "JPEG", quality=QUALITY, optimize=True, progressive=True)
        # never make a file bigger than its source
        if os.path.getsize(dp) > os.path.getsize(sp) and os.path.splitext(src)[1].lower() == os.path.splitext(dst)[1]:
            shutil.copyfile(sp, dp)
    except Exception as e:
        return src, os.path.getsize(sp), 0, str(e)
    return src, os.path.getsize(sp), os.path.getsize(dp), None


if __name__ == "__main__":
    a = json.load(open(ASSETS))
    with ProcessPoolExecutor() as ex:
        res = list(ex.map(work, a["images"].items(), chunksize=8))
    fs = 0
    for src, dst in a["files"].items():
        dp = os.path.join(OUT, dst)
        os.makedirs(os.path.dirname(dp), exist_ok=True)
        shutil.copyfile(os.path.join(UPLOADS, src), dp)
        fs += os.path.getsize(dp)
    errs = [r for r in res if r[3]]
    print(f"images: {len(res)}  before {sum(r[1] for r in res)/1e6:.0f} MB  after {sum(r[2] for r in res)/1e6:.0f} MB")
    print(f"other files (gpx etc): {len(a['files'])}  {fs/1e6:.0f} MB")
    print("errors:", errs)

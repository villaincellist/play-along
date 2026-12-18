# make a phone-photo-like copy: crop, tilt, uneven light, slight blur, jpeg
import sys, random
from PIL import Image, ImageOps, ImageFilter, ImageChops
import numpy as np
for n in ["bach", "bella", "waltz"]:
    im = ImageOps.expand(Image.open(n + ".png").convert("L"), 300, fill=255)
    bb = ImageOps.invert(im).getbbox(); im = im.crop((bb[0]-120, bb[1]-150, bb[2]+120, bb[3]+250)); im.save(n + "_clean.png")
    w, h = im.size
    p = im.rotate(1.6, resample=Image.BICUBIC, expand=True, fillcolor=255).resize((int(w*0.62), int(h*0.62)), Image.LANCZOS)
    a = np.asarray(p).astype(float)
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    light = 0.78 + 0.2 * (xx / a.shape[1]) + 0.05 * np.sin(yy / 90.0)
    a = a * light + np.random.default_rng(1).normal(0, 6, a.shape)
    p = Image.fromarray(np.clip(a, 0, 255).astype("uint8")).filter(ImageFilter.GaussianBlur(0.8)).convert("RGB")
    p.save(n + "_photo.jpg", quality=78)
    print(n, im.size, p.size)

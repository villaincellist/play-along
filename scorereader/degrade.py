"""Turn a clean rendered score page into a realistic phone-photo-like image.

Levels:
  scan  - flat scan: slight rotation, grey paper, mild blur and JPEG
  photo - handheld phone photo: perspective tilt, page curl, side shadow, uneven light
  hard  - poor photo: stronger tilt/curl, dark corner shadow, low light, motion blur, noise
"""
import cv2
import numpy as np

LEVELS = ["scan", "photo", "hard"]


def _params(level, r):
    if level == "scan":
        return dict(rot=r.uniform(-1.5, 1.5), persp=0.0, curl=0.0, shadow=0.0, light=r.uniform(0.9, 1.0),
                    blur=r.uniform(0.3, 0.8), motion=0, noise=r.uniform(2, 5), jpeg=r.randint(75, 90), scale=r.uniform(0.85, 1.0))
    if level == "photo":
        return dict(rot=r.uniform(-4, 4), persp=r.uniform(0.02, 0.06), curl=r.uniform(4, 14), shadow=r.uniform(0.15, 0.35),
                    light=r.uniform(0.7, 0.95), blur=r.uniform(0.6, 1.3), motion=0, noise=r.uniform(4, 8), jpeg=r.randint(65, 85), scale=r.uniform(0.75, 0.95))
    return dict(rot=r.uniform(-8, 8), persp=r.uniform(0.05, 0.10), curl=r.uniform(10, 28), shadow=r.uniform(0.3, 0.55),
                light=r.uniform(0.45, 0.7), blur=r.uniform(1.0, 2.0), motion=r.randint(3, 7), noise=r.uniform(7, 14), jpeg=r.randint(45, 70), scale=r.uniform(0.6, 0.75))


def degrade(src, dst, level="photo", seed=0):
    r = np.random.default_rng(seed)
    import random
    pr = random.Random(seed)
    p = _params(level, pr)
    img = cv2.imread(src, cv2.IMREAD_COLOR)
    h, w = img.shape[:2]
    # paper tint
    tint = np.array([pr.uniform(0.86, 0.97), pr.uniform(0.9, 0.98), pr.uniform(0.93, 1.0)])  # BGR
    img = (img.astype(np.float32) * tint)
    # ink not perfectly black
    img = np.clip(img + pr.uniform(10, 35) * (img < 100), 0, 255)
    # page curl: vertical displacement varying smoothly across x (book spine bend)
    if p["curl"] > 0:
        xs = np.arange(w, dtype=np.float32)
        side = pr.choice([0, 1])
        t = xs / w if side else 1 - xs / w
        dy = p["curl"] * (t ** 2) * pr.choice([-1, 1])
        ys = np.arange(h, dtype=np.float32)
        mapx, mapy = np.meshgrid(xs, ys)
        mapy = mapy + dy[None, :] * (0.5 + mapy / h)
        mapx = mapx + 0.3 * p["curl"] * np.sin(np.pi * mapy / h) * t[None, :]
        img = cv2.remap(img, mapx, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(245, 245, 245))
    # place on a background (table) with margin
    m = int(0.08 * max(h, w))
    bg_col = np.array([pr.uniform(40, 160), pr.uniform(40, 140), pr.uniform(30, 120)], np.float32)
    canvas = np.ones((h + 2 * m, w + 2 * m, 3), np.float32) * bg_col
    canvas += r.normal(0, 6, canvas.shape)
    canvas[m:m + h, m:m + w] = img
    H, W = canvas.shape[:2]
    # rotation + perspective
    d = p["persp"] * W
    src_pts = np.float32([[0, 0], [W, 0], [W, H], [0, H]])
    jit = lambda: pr.uniform(-d, d)
    dst_pts = np.float32([[jit(), jit()], [W + jit(), jit()], [W + jit(), H + jit()], [jit(), H + jit()]])
    M = cv2.getPerspectiveTransform(src_pts, dst_pts)
    R = np.vstack([cv2.getRotationMatrix2D((W / 2, H / 2), p["rot"], 1.0), [0, 0, 1]])
    canvas = cv2.warpPerspective(canvas, R @ M, (W, H), borderMode=cv2.BORDER_REPLICATE)
    # uneven light + shadow
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = pr.uniform(0, W), pr.uniform(0, H)
    light = 1 - 0.35 * (((xx - cx) ** 2 + (yy - cy) ** 2) / (W ** 2 + H ** 2))
    if p["shadow"] > 0:
        ang = pr.uniform(0, 2 * np.pi)
        proj = (xx - W / 2) * np.cos(ang) + (yy - H / 2) * np.sin(ang)
        edge = pr.uniform(0.1, 0.4) * max(W, H)
        soft = pr.uniform(40, 200)
        sh = 1 - p["shadow"] / (1 + np.exp(-(proj - edge) / soft))
        light = light * sh
    canvas = canvas * (light * p["light"])[..., None]
    # blur
    if p["blur"] > 0:
        canvas = cv2.GaussianBlur(canvas, (0, 0), p["blur"])
    if p["motion"]:
        k = np.zeros((p["motion"], p["motion"]), np.float32)
        k[p["motion"] // 2, :] = 1
        Mk = cv2.getRotationMatrix2D((p["motion"] / 2 - 0.5, p["motion"] / 2 - 0.5), pr.uniform(0, 180), 1)
        k = cv2.warpAffine(k, Mk, k.shape)
        canvas = cv2.filter2D(canvas, -1, k / max(k.sum(), 1e-6))
    # downscale to phone-ish resolution, sensor noise, jpeg
    s = p["scale"]
    canvas = cv2.resize(canvas, (int(W * s), int(H * s)), interpolation=cv2.INTER_AREA)
    canvas += r.normal(0, p["noise"], canvas.shape)
    canvas = np.clip(canvas, 0, 255).astype(np.uint8)
    cv2.imwrite(dst, canvas, [cv2.IMWRITE_JPEG_QUALITY, p["jpeg"]])

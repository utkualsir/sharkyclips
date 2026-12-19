"""Where the people (or the main thing) are in a photo, and how the photo goes into a 9:16 picture without ever
cutting them (1.2.117, photo slideshow 2.0). Two small free models that ship with the app (assets/vision, CPU,
about 50 ms a photo): YuNet finds faces (MIT), NanoDet finds people, animals and things (Apache-2.0).

  find()    the boxes to keep: [[x0, y0, x1, y1, kind], ...] in 0..1 of the photo, kind "face" | "body" | "thing"
  layout()  how the photo sits in the frame:
              fill  an upright photo is cropped to 9:16, only as far as everything to keep stays inside
              fit   anything else is shown whole; a blurred, darker copy of it fills the rest (no black bars)
  motion()  the slow zoom: towards the faces, and only so far that nothing to keep leaves the frame

Nothing here is a guess the user has to fix: whenever it isn't sure, the photo is shown whole.
"""

from __future__ import annotations

import threading
from pathlib import Path

import numpy as np

MODELS = Path(__file__).resolve().parent / "assets" / "vision"
YUNET = MODELS / "face_detection_yunet_2023mar.onnx"
NANODET = MODELS / "object_detection_nanodet_2022nov.onnx"
SIDE = 640  # the photo is looked at in this size

# COCO classes worth keeping whole: people and animals always, things only when nobody is in the photo
PERSON = 0
ANIMALS = frozenset(range(14, 24))
THINGS = frozenset({1, 2, 3, 4, 5, 6, 7, 8, 25, 28, 33, 36, 37, 38, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 58, 74, 75, 77})

# About & licenses (web/app.py api_licenses); the licence texts are next to the models
_ZOO = "https://github.com/opencv/opencv_zoo"
LICENSES = [{"name": "YuNet", "by": "Shiqi Yu, OpenCV Zoo", "license": "MIT",
             "license_url": f"{_ZOO}/blob/main/models/face_detection_yunet/LICENSE",
             "source_url": f"{_ZOO}/tree/main/models/face_detection_yunet"},
            {"name": "NanoDet", "by": "RangiLyu, OpenCV Zoo", "license": "Apache-2.0",
             "license_url": f"{_ZOO}/blob/main/models/object_detection_nanodet/LICENSE",
             "source_url": f"{_ZOO}/tree/main/models/object_detection_nanodet"}]

ZOOM = 1.06  # the slow zoom at most
UPRIGHT = 0.86  # width / height up to this is an upright photo (3:4, 4:5, 2:3, 9:16)
MIN_RATIO = 0.52  # taller than 9:17.3 (a long screenshot): shown whole

_lock = threading.Lock()
_nets: dict[str, object] = {}


def _faces(bgr: np.ndarray) -> list[list]:
    import cv2

    h, w = bgr.shape[:2]
    net = _nets.get("faces")
    if net is None:
        net = _nets["faces"] = cv2.FaceDetectorYN.create(str(YUNET), "", (320, 320), 0.72, 0.3, 200)
    net.setInputSize((w, h))
    _, found = net.detect(bgr)
    out = []
    for f in found if found is not None else []:
        x, y, fw, fh = (float(v) for v in f[:4])
        if fh >= h * 0.018 and fw >= 8:
            out.append([x / w, y / h, (x + fw) / w, (y + fh) / h, float(f[-1])])
    return out


def _objects(bgr: np.ndarray) -> list[list]:
    """NanoDet (416 x 416): [x0, y0, x1, y1, score, class] in 0..1."""
    import cv2

    net = _nets.get("things")
    if net is None:
        net = _nets["things"] = cv2.dnn.readNet(str(NANODET))
    h, w = bgr.shape[:2]
    s = 416 / max(h, w)
    nw, nh = max(1, round(w * s)), max(1, round(h * s))
    ox, oy = (416 - nw) // 2, (416 - nh) // 2
    pad = np.zeros((416, 416, 3), np.uint8)
    pad[oy:oy + nh, ox:ox + nw] = cv2.resize(bgr, (nw, nh), interpolation=cv2.INTER_AREA)
    x = (pad.astype(np.float32) - (103.53, 116.28, 123.675)) / (57.375, 57.12, 58.395)
    net.setInput(cv2.dnn.blobFromImage(x.astype(np.float32)))
    outs = net.forward(net.getUnconnectedOutLayersNames())
    boxes, scores, classes = [], [], []
    for stride, cls, reg in zip((8, 16, 32, 64), outs[::2], outs[1::2]):
        cls, reg = cls.reshape(-1, 80), reg.reshape(-1, 8)
        best = cls.max(axis=1)
        keep = np.flatnonzero(best > 0.4)
        if not len(keep):
            continue
        n = 416 // stride
        e = np.exp(reg - reg.max(axis=1, keepdims=True))
        d = ((e / e.sum(axis=1, keepdims=True)) @ np.arange(8)).reshape(-1, 4) * stride
        for i in keep:
            cx, cy = (i % n) * stride + 0.5 * (stride - 1), (i // n) * stride + 0.5 * (stride - 1)
            boxes.append([cx - d[i, 0], cy - d[i, 1], cx + d[i, 2], cy + d[i, 3]])
            scores.append(float(best[i]))
            classes.append(int(cls[i].argmax()))
    if not boxes:
        return []
    keep = cv2.dnn.NMSBoxes([[b[0], b[1], b[2] - b[0], b[3] - b[1]] for b in boxes], scores, 0.4, 0.6)
    out = []
    for i in np.asarray(keep).reshape(-1):
        b = boxes[i]
        box = [(b[0] - ox) / nw, (b[1] - oy) / nh, (b[2] - ox) / nw, (b[3] - oy) / nh]
        box = [min(1.0, max(0.0, float(v))) for v in box]
        if box[2] - box[0] > 0.01 and box[3] - box[1] > 0.01:
            out.append([*box, scores[i], classes[i]])
    return out


def find(rgb: np.ndarray) -> list[list]:
    """The boxes that must stay in the picture (see the module text). Never raises: [] when nothing is sure."""
    import cv2

    try:
        h, w = rgb.shape[:2]
        s = min(1.0, SIDE / max(h, w))
        bgr = rgb[:, :, ::-1]
        if s < 1:
            bgr = cv2.resize(bgr, (max(1, round(w * s)), max(1, round(h * s))), interpolation=cv2.INTER_AREA)
        bgr = np.ascontiguousarray(bgr)
        if min(bgr.shape[:2]) < 24:
            return []
        with _lock:  # OpenCV's nets aren't made for two threads at once
            faces, things = _faces(bgr), _objects(bgr)
    except Exception:  # noqa: BLE001 - the photo is shown whole then
        return []
    area = lambda b: (b[2] - b[0]) * (b[3] - b[1])  # noqa: E731
    out = []
    for f in faces:  # the whole head and the shoulders, not only the face
        fw, fh = f[2] - f[0], f[3] - f[1]
        out.append([max(0.0, f[0] - 0.32 * fw), max(0.0, f[1] - 0.55 * fh), min(1.0, f[2] + 0.32 * fw),
                    min(1.0, f[3] + 0.8 * fh), "face"])
    living = [b for b in things if b[5] == PERSON or b[5] in ANIMALS]
    big = max((area(b) for b in living), default=0.0)
    for b in living:
        if area(b) < max(0.01, 0.12 * big):
            continue
        x0, y0, x1, y1 = b[:4]
        if any(x0 <= (f[0] + f[2]) / 2 <= x1 and y0 <= (f[1] + f[3]) / 2 <= y1 for f in faces):
            trim = 0.14 * (x1 - x0)  # with its face safe, a sleeve or some hair may touch the edge
            x0, x1 = x0 + trim, x1 - trim
        out.append([x0, y0, x1, y1, "body"])
    if not out:
        rest = [b for b in things if b[5] in THINGS and area(b) >= 0.02]
        big = max((area(b) for b in rest), default=0.0)
        out = [[*b[:4], "thing"] for b in rest if area(b) >= 0.3 * big]
    return [[round(v, 4) for v in b[:4]] + [b[4]] for b in out[:40]]


def detail(rgb: np.ndarray) -> list[float]:
    """Where the detail of a photo is, left to right, as 32 shares that add up to 1 (used when no face or thing was
    found: the crop then keeps the part with most in it)."""
    import cv2

    small = cv2.cvtColor(cv2.resize(np.ascontiguousarray(rgb), (96, 128), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
    small = cv2.GaussianBlur(small.astype(np.float32), (0, 0), 1.2)
    g = np.abs(cv2.Sobel(small, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(small, cv2.CV_32F, 0, 1))
    col = g.sum(axis=0).reshape(32, 3).sum(axis=1) + 1e-3
    return [round(float(v), 4) for v in col / col.sum()]


def _union(boxes: list[list]) -> list[float] | None:
    if not boxes:
        return None
    return [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]


def layout(iw: int, ih: int, boxes: list[list], cols: list[float] | None, ratio: float = 9 / 16) -> dict:
    """{"mode", "crop": [x0, y0, x1, y1] of the photo, "place": [x, y, w, h] of the frame}, all in 0..1."""
    r = iw / max(1, ih)
    crop = [0.0, 0.0, 1.0, 1.0]
    if MIN_RATIO <= r <= UPRIGHT and r > ratio:
        want = ratio / r  # the share of the width a full 9:16 crop keeps
        keep = _union(boxes)
        if keep is not None:
            lo, hi = max(0.0, keep[0] - 0.015), min(1.0, keep[2] + 0.015)
            faces = _union([b for b in boxes if b[4] == "face"])
            tight = faces[2] - faces[0] if faces else 0.0
            # an arm at the edge may go rather than leave a thin stripe above and below, a face never
            size = want if hi - lo <= want * 1.1 and tight <= want else hi - lo
            faces = faces or keep
            at = (faces[0] + faces[2]) / 2 - size / 2
            at = min(lo, max(hi - size, at)) if hi - lo <= size else (lo + hi - size) / 2
            if tight:
                at = min(faces[0], max(faces[2] - size, at))
        else:
            c = np.concatenate([[0.0], np.cumsum(cols or [1 / 32] * 32)])
            xs = np.linspace(0.0, 1.0, len(c))
            best, size = (0.0, 0.5), want
            for x in np.linspace(0.0, 1.0 - want, 33):
                inside = float(np.interp(x + want, xs, c) - np.interp(x, xs, c)) - 0.06 * abs(x + want / 2 - 0.5)
                best = max(best, (inside, float(x)))
            at = best[1]
        at = min(1.0 - size, max(0.0, at))
        if size < 0.97:
            crop = [at, 0.0, at + size, 1.0]
            r *= size
    elif MIN_RATIO <= r < ratio:  # a bit taller than 9:16: a little off the top and bottom
        want = r / ratio
        keep = _union(boxes)
        lo, hi = (keep[1], keep[3]) if keep else (0.5, 0.5)
        if hi - lo <= want:
            at = min(lo, max(hi - want, (1 - want) / 2))
            at = min(1.0 - want, max(0.0, at))
            crop, r = [0.0, at, 1.0, at + want], ratio
    if abs(r - ratio) < 0.004:
        return {"mode": "fill", "crop": [round(v, 5) for v in crop], "place": [0.0, 0.0, 1.0, 1.0]}
    w, h = (1.0, ratio / r) if r > ratio else (r / ratio, 1.0)
    return {"mode": "fit", "crop": [round(v, 5) for v in crop], "place": [round((1 - w) / 2, 5), round((1 - h) / 2, 5),
                                                                           round(w, 5), round(h, 5)]}


def in_frame(boxes: list[list], lay: dict) -> list[list]:
    """The boxes of the photo in the finished 9:16 frame."""
    c, p = lay["crop"], lay["place"]
    sx, sy = p[2] / max(1e-6, c[2] - c[0]), p[3] / max(1e-6, c[3] - c[1])
    out = []
    for b in boxes:
        x0, y0, x1, y1 = p[0] + (b[0] - c[0]) * sx, p[1] + (b[1] - c[1]) * sy, p[0] + (b[2] - c[0]) * sx, p[1] + (b[3] - c[1]) * sy
        out.append([max(0.0, x0), max(0.0, y0), min(1.0, x1), min(1.0, y1), b[4]])
    return out


def motion(boxes: list[list]) -> dict:
    """{"z", "fx", "fy"}: the zoom's end size and the point of the frame it goes to. Scaling by z around (fx, fy) keeps
    every box inside the frame: the point moves away from a side a box is close to, and z shrinks when it must."""
    keep = _union(boxes)
    if keep is None:
        return {"z": ZOOM, "fx": 0.5, "fy": 0.5}
    faces = _union([b for b in boxes if b[4] == "face"]) or keep
    z, out = ZOOM, {}
    for lo, hi in ((keep[0], keep[2]), (keep[1], keep[3])):
        room = lo + (1 - hi)  # what is free on both sides together
        z = min(z, 1 / max(1e-6, 1 - room) if room < 1 - 1 / ZOOM else ZOOM)
    z = round(max(1.0, z - 0.0005), 4) if z < ZOOM else ZOOM
    k = 1 - 1 / z
    for name, lo, hi, mid in (("fx", keep[0], keep[2], (faces[0] + faces[2]) / 2),
                              ("fy", keep[1], keep[3], (faces[1] + faces[3]) / 2)):
        if k > 1e-6:  # what leaves at the low side is f * k, at the high side (1 - f) * k
            mid = min(lo / k, max(1 - (1 - hi) / k, mid))
        out[name] = round(min(1.0, max(0.0, mid)), 4)
    return {"z": z, **out}


def look(img, width: int, height: int) -> dict:
    """Everything the slideshow keeps about one photo (a PIL image of any size, `width` x `height` = the stored file):
    the layout, what to keep (in the frame), the zoom, and "low" when the photo is small for a 1080 x 1920 video."""
    from . import slideshow as S

    rgb = np.asarray(img)
    boxes = find(rgb)
    lay = layout(width, height, boxes, None if boxes else detail(rgb))
    scale = S.W * lay["place"][2] / max(1.0, width * (lay["crop"][2] - lay["crop"][0]))
    if scale > S.BLOW_UP_MAX:  # a tiny photo: whole, smaller, over its blurred copy
        s = min(S.BLOW_UP_MAX, S.W / width, S.H / height)
        w, h = width * s / S.W, height * s / S.H
        lay = {"mode": "fit", "crop": [0.0, 0.0, 1.0, 1.0],
               "place": [round((1 - w) / 2, 5), round((1 - h) / 2, 5), round(w, 5), round(h, 5)]}
    framed = in_frame(boxes, lay)
    return {**lay, "boxes": [[round(v, 4) for v in b[:4]] + [b[4]] for b in framed], "zoom": motion(framed),
            "low": bool(scale > S.LOW_SCALE)}

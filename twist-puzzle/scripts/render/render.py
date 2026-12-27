"""Mitsuba (Metal) path-traced pictures of the assembled puzzle from beads.npz."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from workdir import WORK

import json, sys, time, os, numpy as np, mitsuba as mi

mi.set_variant("metal_ad_rgb")
from PIL import Image
from mesh import sweep, place

HERE = WORK + "/render"
os.makedirs(HERE, exist_ok=True)
CODES = ("#5a3e33", "#8c8f91", "#e3dccb")
lin = lambda c: (lambda s: np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4))(
    np.array([int(c[i : i + 2], 16) for i in (1, 3, 5)]) / 255
)


def srgb(x):
    x = np.clip(x, 0, None)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)


def film(x):  # near-linear, only the brightest part rolls off
    k = 0.8
    return np.where(x < k, x, k + (1 - k) * (1 - np.exp(-(x - k) / (1 - k))))


class Puzzle:
    def __init__(s, npz=None, skip=()):
        d = dict(np.load(npz or HERE + "/beads.npz"))
        s.F = list(d["FEAT"])
        s.parts = {}
        rng = np.random.default_rng(7)
        keep = ~np.isin(d["feat"], [s.F.index(k) for k in skip])
        tone = 1 + rng.normal(0, 0.018, len(d["z"]))
        lay = 1 + rng.normal(0, 0.012, 999)
        tone *= lay[np.round((d["z"] + 9) / 0.28).astype(int)]  # assumed: tiny shade differences
        for t in range(16):
            for k in range(3):
                sel = (d["tile"] == t) & (d["tool"] == k) & keep
                if sel.any():
                    V, F, p = sweep(d, sel, t * 3 + k)
                    s.parts[t, k] = (V, F, tone[p])
        s.hinges = json.load(open(HERE + "/hinges.json"))

    def pins(s, deg):
        out = []
        n = 40
        a = np.arange(n) * 2 * np.pi / n
        ring = np.stack([np.cos(a), np.sin(a)], 1)
        prof = [
            (0, 0),
            (2.12, 0),
            (2.19, 0.07),
            (2.19, 0.5),
            (2.12, 0.56),
            (1.59, 0.56),
            (1.59, 3.7),
            (1.5, 3.8),
            (0, 3.8),
        ]
        V = np.concatenate([np.column_stack([ring * r, np.full(n, z)]) for r, z in prof]).astype(np.float32)
        i = np.arange(n)
        j = (i + 1) % n
        F = np.concatenate(
            [
                np.concatenate(
                    [
                        np.stack([b * n + i, b * n + j, b * n + n + j], 1),
                        np.stack([b * n + i, b * n + n + j, b * n + n + i], 1),
                    ]
                )
                for b in range(len(prof) - 1)
            ]
        )
        for r, c, sx, sy, layer in s.hinges:
            out.append(place(V + np.float32([sx * 15.425, sy * 15.425, -(layer + 1) * 2.24]), r, c, deg))
        return np.concatenate(out), np.concatenate([F + len(V) * q for q in range(len(out))]).astype(np.uint32)

    def shapes(s, deg, flat=False):
        o = {}
        for k in range(3):
            Vs, Fs, C, b = [], [], [], 0
            for t in range(16):
                if (t, k) in s.parts:
                    V, F, c = s.parts[t, k]
                    Vs.append(place(V, t // 4, t % 4, deg))
                    Fs.append(F + b)
                    C.append(c)
                    b += len(V)
            if k == 0:
                V, F = s.pins(deg)
                Vs.append(V)
                Fs.append(F + b)
                C.append(np.ones(len(V)))
            if not Vs:
                continue
            V, F, c = np.concatenate(Vs), np.concatenate(Fs), np.concatenate(C)
            col = (lin(CODES[k])[None] * c[:, None]).clip(0, 0.95)
            a = (0.42, 0.17, 0.19)[k]  # assumed: matte chocolate, satin PLA
            b = mi.load_dict(
                {
                    "type": "twosided",
                    "b": {
                        "type": "principled",
                        "base_color": {"type": "mesh_attribute", "name": "vertex_color"},
                        "roughness": a**0.5,
                        "specular": 0.22 if k == 0 else 0.5,
                    },
                }
            )
            if flat:
                b = mi.load_dict(
                    {
                        "type": "twosided",
                        "b": {
                            "type": "diffuse",
                            "reflectance": {"type": "rgb", "value": [float(k == i) for i in range(3)]},
                        },
                    }
                )
            m = mi.Mesh(
                f"f{k}",
                faces=mi.TensorXu(F),
                positions=mi.TensorXf(V),
                normals=mi.TensorXf(np.zeros((0, 3), np.float32)),
                texcoords=mi.TensorXf(np.zeros((0, 2), np.float32)),
            )
            m.recompute_normals()
            m.add_attribute("vertex_color", mi.TensorXf(col.astype(np.float32)))
            m.set_bsdf(b)
            o[f"f{k}"] = m
        return o


def table():
    rng = np.random.default_rng(3)
    from scipy.ndimage import gaussian_filter as g

    n = 1024
    x = (
        0.55 * g(rng.normal(size=(n, n)), (3, 60), mode="wrap") * 14
        + 0.45 * g(rng.normal(size=(n, n)), (0.7, 14), mode="wrap") * 3
    )
    x = 1 + 0.045 * np.clip(x, -2, 2)
    im = (np.array([0.60, 0.535, 0.46])[None, None] * x[..., None]).clip(0, 1).astype(np.float32)
    return {
        "type": "rectangle",
        "to_world": mi.ScalarTransform4f().translate([0, 0, -8.97]).scale(900),
        "bsdf": {
            "type": "principled",
            "base_color": {
                "type": "bitmap",
                "bitmap": mi.Bitmap(im),
                "raw": True,
                "to_uv": mi.ScalarTransform4f().scale(9),
            },
            "roughness": 0.5,
            "specular": 0.35,
        },
    }


def lights():
    T = mi.ScalarTransform4f()
    area = lambda at, w, h, rad: {
        "type": "rectangle",
        "to_world": T.look_at(origin=at, target=[0, 0, 0], up=[0, 0, 1]).scale([w, h, 1]),
        "emitter": {"type": "area", "radiance": {"type": "rgb", "value": rad}},
    }
    return {
        "window": area([-620, -520, 760], 260, 260, [9.4, 9.0, 8.4]),
        "fill": area([700, 100, 650], 300, 300, [1.5, 1.6, 1.8]),
        "sky": {"type": "constant", "radiance": {"type": "rgb", "value": [0.46, 0.47, 0.49]}},
    }


def camera(eye, look, fov, w, h, up=(0, 0, 1), lens=0):
    T = mi.ScalarTransform4f()
    c = {
        "type": "perspective",
        "fov": fov,
        "fov_axis": "x",
        "to_world": T.look_at(origin=eye, target=look, up=up),
        "film": {"type": "hdrfilm", "width": w, "height": h, "rfilter": {"type": "gaussian"}},
        "sampler": {"type": "independent", "sample_count": 16},
    }
    if lens:
        c.update(type="thinlens", aperture_radius=lens, focus_distance=float(np.linalg.norm(np.subtract(eye, look))))
    return c


def bare(shapes):
    return mi.load_dict({"type": "scene", "light": {"type": "constant"}, **shapes})


def scene(shapes):
    return mi.load_dict({"type": "scene", "table": table(), **lights(), **shapes})


def shoot(sc, cam, spp=256, name=None, exposure=1.0, depth=6, chunk=64):
    s = mi.load_dict(cam)
    it = mi.load_dict({"type": "path", "max_depth": depth})
    t = time.time()
    acc = 0
    chunk = min(chunk, int(spp))
    n = max(1, round(spp / chunk))
    for i in range(n):
        acc = acc + np.minimum(np.array(mi.render(sc, sensor=s, integrator=it, spp=chunk, seed=i)), 12)
    x = acc / n
    im = Image.fromarray((srgb(film(x * exposure)) * 255 + 0.5).clip(0, 255).astype(np.uint8))
    if name:
        im.save(name)
        print(name, im.size, round(time.time() - t, 1), "s", flush=True)
    return im


def albedo(sc, cam, spp=64):
    a = np.array(
        mi.render(sc, sensor=mi.load_dict(cam), integrator=mi.load_dict({"type": "aov", "aovs": "a:albedo"}), spp=spp)
    )
    return a[..., -3:]


SEAT = (0, -550 * np.cos(np.pi / 4), 1.96 + 550 * np.sin(np.pi / 4))

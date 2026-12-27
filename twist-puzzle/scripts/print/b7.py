"""Bambu P1S projects from the v6 picture: solid ridge colors or a thin skin over a chocolate core."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys

sys.dont_write_bytecode = True
from make6 import *  # Q has whole 0.28 mm layers; make() gives the strips
import json, zipfile, subprocess, re, os
from manifold3d import CrossSection, Manifold, OpType
from export.filament import _ridged, _strips_in, mesh_of, ridge_top
from core.tiles import build_pin, hinges
from core.twist import sign
from export.print3d import to_mesh
from bprof import flat

APP = str(Path.home() / "Applications/BambuStudio.app/Contents/MacOS/BambuStudio")
W = Path(S) / "b7"
W.mkdir(parents=True, exist_ok=True)


def skin_strips(strips, laid, layer, k, skin):
    """Boxes of color k in one layer, only `skin` mm deep where a chocolate core still fits behind them."""
    nud = laid.dot / 8
    tip = 2 * nud * (layer % 2)
    half = laid.reach[layer]
    m = strips[:, :, layer] == k
    out = []
    for t, s in zip(*np.nonzero(m.any(-1))):
        mid = (t - laid.count) * laid.width
        ends = np.arange(m.shape[-1] + 1) * laid.dot - laid.length + nud * (s + 2 * (layer % 2))
        ends[0], ends[-1] = -laid.length - 1, laid.length + 1
        ch = np.flatnonzero(np.diff(np.concatenate([[0], m[t, s], [0]]).astype(np.int8)))
        ins = half - skin if half - skin >= 0.45 else 0
        for a, b in zip(ch[::2], ch[1::2]):
            x0, x1 = (
                (mid - laid.width / 2, mid - ins + (tip if not ins else 0))
                if s == 0
                else (mid + ins + (tip if not ins else 0), mid + laid.width / 2)
            )
            out.append(np.array([[x0, ends[a]], [x1, ends[a]], [x1, ends[b]], [x0, ends[b]]]))
    return CrossSection(out) if out else None


def tile(r, c, strips, laid, skin, p):
    base, rid = _ridged(r % 2, c % 2, replace(p, rows=2, cols=2), laid.layer_height + laid.offset)
    parts = []
    T = -45 * sign(r, c)
    for k in (1, 2):
        sl = []
        for L in range(laid.layers):
            sh = skin_strips(strips, laid, L, k, skin)
            if sh is None:
                continue
            lo = p.plate + (L - 1 if L == 0 else L) * laid.layer_height - laid.offset
            hi = (
                p.plate + (L + 1) * laid.layer_height - laid.offset
                if L < laid.layers - 1
                else p.plate + ridge_top(p) + 1
            )
            sl.append(Manifold.extrude(sh.rotate(T), hi - lo).translate([0, 0, lo]))
        parts.append(Manifold.batch_boolean(sl, OpType.Add) ^ rid if sl else None)
    rest = Manifold.batch_boolean([rid, *[q for q in parts if q]], OpType.Subtract)
    return [base + rest, *parts]


def plate_solids(strips, laid, skin, gap=5.0):
    st = 2 * (Q.tile / 2 + Q.lug_radius) + gap
    G = [[], [], []]
    for r, c in np.ndindex(4, 4):
        for g, m in zip(G, tile(r, c, strips[r, c], laid, skin, Q)):
            if m is not None and not m.is_empty():
                g.append(m.translate([(c - 1.5) * st, (1.5 - r) * st, 4 * Q.layer]))
    return [mesh_of(g) for g in G]


def blockers(gap=5.0):
    """Cylinders that keep the slicer's supports out of the pin holes and out of the column above them."""
    from core.twist import lugs
    from core.tiles import cyl

    st = 2 * (Q.tile / 2 + Q.lug_radius) + gap
    out = []
    for r, c in np.ndindex(4, 4):
        for sx, sy, layer in lugs(r, c):
            if layer == 0:
                out.append(
                    cyl(sx * Q.tile / 2, sy * Q.tile / 2, 3.6, 7.0, 8.9).translate([(c - 1.5) * st, (1.5 - r) * st, 0])
                )
                continue
            z = (3 - layer) * Q.layer
            x, y = sx * Q.tile / 2, sy * Q.tile / 2
            m = cyl(x, y, 4.4, 8.3, 9.6) + cyl(x, y, 4.76 if layer % 2 else 3.6, z + 0.3, z + 1.9)
            out.append(m.translate([(c - 1.5) * st, (1.5 - r) * st, 0]))
    return mesh_of(out)


def hexrgb(c):
    return [int(c[i : i + 2], 16) / 255 for i in (1, 3, 5)]


def flushvol(a, b):
    import colorsys, math

    A, B = hexrgb(a), hexrgb(b)
    (h1, s1, v1), (h2, s2, v2) = colorsys.rgb_to_hsv(*A), colorsys.rgb_to_hsv(*B)
    lum = lambda c: 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]
    d = min(
        1.2,
        math.hypot(
            math.cos(2 * math.pi * h1) * s1 * v1 - math.cos(2 * math.pi * h2) * s2 * v2,
            math.sin(2 * math.pi * h1) * s1 * v1 - math.sin(2 * math.pi * h2) * s2 * v2,
        ),
    )
    l1, l2 = lum(A), lum(B)
    if l2 >= l1:
        lf = (l2 - l1) ** 0.7 * 560
    else:
        lf = (l1 - l2) * 80
        d = min(d, 0.67 * v2 + 0.33 * v1)
    hf = 230 * d
    return round(107 + max(60, math.sqrt(hf * hf + lf * lf - 2 * hf * lf * math.cos(math.radians(120)))))


FIL = ("Overture Matte PLA @BBL X1C", "Generic PLA", "Generic PLA")


def config(tower, proc, mult=1.0, machine={}):
    m = flat("machine", "Bambu Lab P1S 0.4 nozzle")
    p = flat("process", "0.28mm Extra Draft @BBL X1C")
    fs = [flat("filament", n) for n in FIL]
    cfg = {**p, **m}
    n = 3
    for key in set().union(*fs):
        if key in (
            "type",
            "name",
            "from",
            "instantiation",
            "setting_id",
            "description",
            "compatible_printers",
            "compatible_prints",
            "filament_id",
            "renamed_from",
        ):
            continue
        v = [f.get(key) for f in fs]
        ref = next(x for x in v if x is not None)
        cfg[key] = sum([(x if x is not None else ref) if isinstance(ref, list) else [x or ref] for x in v], [])
    pn = "0.28mm Extra Draft @BBL X1C"
    for k in ("type", "instantiation", "setting_id", "description", "compatible_printers"):
        cfg.pop(k, None)
    cfg.update(
        {
            "name": "project_settings",
            "from": "project",
            "version": "02.09.02.65",
            "printer_settings_id": "Bambu Lab P1S 0.4 nozzle",
            "print_settings_id": pn,
            "default_print_profile": pn,
            "filament_settings_id": list(FIL),
            "filament_ids": [f.get("filament_id", "GFL99") for f in fs],
            "filament_colour": [c.upper() for c in CODES],
            "filament_multi_colour": [c.upper() for c in CODES],
            "filament_colour_type": ["1"] * n,
            "filament_map": ["1"] * n,
            "filament_self_index": [str(i + 1) for i, f in enumerate(fs) for _ in f["filament_extruder_variant"]],
            "curr_bed_type": "Textured PEI Plate",
            "print_compatible_printers": p["compatible_printers"],
            "flush_volumes_matrix": [
                str(0 if a == b else max(flushvol(a, b), 430 if b == CODES[2] else 0)) for a in CODES for b in CODES
            ],
            "flush_volumes_vector": ["140"] * (2 * n),
            "flush_multiplier": [str(mult)],
            "wipe_tower_x": [str(tower[0])],
            "wipe_tower_y": [str(tower[1])],
            "initial_layer_print_height": "0.28",
            "wall_generator": "arachne",
            "enable_support": "1",
            **machine,
            **proc,
        }
    )
    for k in ("nozzle_temperature", "nozzle_temperature_initial_layer"):  # MatterHackers PLA is rated 205 +- 15
        nv = len(cfg[k]) // n
        cfg[k] = cfg[k][:nv] + ["215"] * (len(cfg[k]) - nv)
    # what differs from Bambu's own presets, in the order the app wants it: process, each filament, machine
    sysp = lambda k: p.get(k)
    fk = set().union(*fs)
    own = {"initial_layer_print_height", "wall_generator", "enable_support", *proc}
    d = [k for k in sorted(own) if k not in fk and sysp(k) != cfg[k]]
    fd = [k for k in sorted(own) if k in fk]
    hot = "nozzle_temperature;nozzle_temperature_initial_layer"
    cfg["different_settings_to_system"] = [";".join(d)] + [";".join(fd + ([hot] if i else [])) for i in range(n)] + [""]
    cfg["inherits_group"] = [""] * (n + 2)
    return cfg


def project(path, bodies, cfg, ranges=None, extra=(), block=None):
    """bodies: the three filament parts of the tiles; extra: (name, mesh, slot) one-part objects."""
    ns = 'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021"'

    def mesh(i, m):
        v = "".join(f'<vertex x="{a:.5f}" y="{b:.5f}" z="{c:.5f}"/>' for a, b, c in m.vertices.tolist())
        t = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in m.faces.tolist())
        return f'<object id="{i}" type="model"><mesh><vertices>{v}</vertices><triangles>{t}</triangles></mesh></object>'

    objs = [
        (
            "Twisting Squares tiles",
            [(n, m, k + 1) for k, (n, m) in enumerate(zip(("chocolate", "grey", "bone white"), bodies))]
            + ([("no supports in the pin holes", block, 0)] if block is not None else []),
        )
    ] + [(n, [(n, m, s)]) for n, m, s in extra]
    i = 1
    res = []
    ms = []
    items = []
    insts = []
    xmlr = []
    for num, (name, parts) in enumerate(objs, 1):
        ids = []
        P = ""
        for n, m, s in parts:
            res.append(mesh(i, m))
            ids.append(i)
            P += f'<part id="{i}" subtype="{"normal_part" if s else "support_blocker"}"><metadata key="name" value="{n}"/><metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/><metadata key="extruder" value="{s or 1}"/><mesh_stat edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/></part>'
            i += 1
        res.append(
            f'<object id="{i}" type="model"><components>'
            + "".join(f'<component objectid="{j}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>' for j in ids)
            + "</components></object>"
        )
        ms.append(
            f'<object id="{i}"><metadata key="name" value="{name}"/><metadata key="extruder" value="{parts[0][2]}"/>{P}</object>'
        )
        items.append(f'<item objectid="{i}" transform="1 0 0 0 1 0 0 0 1 128 128 0" printable="1"/>')
        insts.append(
            f'<model_instance><metadata key="object_id" value="{i}"/><metadata key="instance_id" value="0"/><metadata key="identify_id" value="{100 + num}"/></model_instance>'
        )
        if num == 1 and ranges:
            xmlr.append(
                f'<object id="{num}">'
                + "".join(
                    f'<range min_z="{a}" max_z="{b}"><option opt_key="extruder">0</option><option opt_key="layer_height">0.28</option>'
                    + "".join(f'<option opt_key="{k}">{v}</option>' for k, v in o.items())
                    + "</range>"
                    for a, b, o in ranges
                )
                + "</object>"
            )
        i += 1
    H = '<?xml version="1.0" encoding="UTF-8"?>\n'
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        z.writestr(
            "[Content_Types].xml",
            H
            + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/><Default Extension="png" ContentType="image/png"/></Types>',
        )
        z.writestr(
            "_rels/.rels",
            H
            + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>',
        )
        z.writestr(
            "3D/3dmodel.model",
            H
            + f'<model unit="millimeter" xml:lang="en-US" {ns}><metadata name="Application">BambuStudio-02.09.02.65</metadata><metadata name="BambuStudio:3mfVersion">1</metadata><metadata name="Title">Twisting Squares</metadata><resources>{"".join(res)}</resources><build>{"".join(items)}</build></model>',
        )
        z.writestr("Metadata/project_settings.config", json.dumps(cfg, indent=1))
        z.writestr(
            "Metadata/model_settings.config",
            H
            + f'<config>{"".join(ms)}<plate><metadata key="plater_id" value="1"/><metadata key="plater_name" value=""/><metadata key="locked" value="false"/>{"".join(insts)}</plate></config>',
        )
        if xmlr:
            z.writestr("Metadata/layer_config_ranges.xml", H + f"<objects>{''.join(xmlr)}</objects>")


def slice_(path, name):
    d = W / name
    subprocess.run(["rm", "-rf", str(d)])
    d.mkdir()
    r = subprocess.run(
        [
            APP,
            "--datadir",
            str(W / "data"),
            "--debug",
            "2",
            "--slice",
            "0",
            "--outputdir",
            str(d),
            "--export-3mf",
            "out.3mf",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    (d / "log").write_text(r.stdout + r.stderr)
    return r.returncode, d


AREA = np.pi * (1.75 / 2) ** 2


def usage(d, dens=(1.22, 1.24, 1.24)):
    """Grams by feature and by filament, read from the sliced G-code (relative extrusion)."""
    g = (d / "plate_1.gcode").read_text(errors="ignore").split("\n")
    t = 0
    feat = "start"
    fl = False
    U = {}
    flush = 0
    ch = 0
    if True:
        started = False
        for l in g:
            if l.startswith("; FEATURE:"):
                feat = l[11:]
            elif l.startswith("; FLUSH_START"):
                fl = True
            elif l.startswith("; FLUSH_END"):
                fl = False
            elif re.match(r"T\d+$", l.split(";")[0].strip()):
                k = int(l.split(";")[0].strip()[1:])
                if k < 3:
                    ch += k != t
                    t = k
            elif l[:2] in ("G1", "G2", "G3"):
                e = re.search(r" E(-?[\d.]+)", l)
                if e:
                    key = (("flush" if fl else feat), t)
                    U[key] = U.get(key, 0) + float(e[1])
    out = {}
    for (f, k), e in U.items():
        out.setdefault(f, [0, 0, 0])[k] += e * AREA * dens[k] / 1000
    return {f: [round(x, 2) for x in v] for f, v in sorted(out.items(), key=lambda q: -sum(q[1]))}, ch


def run(a):
    name, skin, tower, proc, ranges, mult, machine = a[:7]
    import pickle

    b = pickle.load(open(W / f"body{skin}.pkl", "rb"))
    project(W / f"{name}.3mf", b, config(tower, proc, mult, machine), ranges, **(a[7] if len(a) > 7 else {}))
    rc, d = slice_(W / f"{name}.3mf", name)
    if rc:
        return name, rc, (d / "log").read_text()[-600:]
    U, ch = usage(d)
    h = (d / "plate_1.gcode").read_text(errors="ignore")[:2500]
    T = re.search(r"total estimated time: (.*)", h)[1]
    G = [float(x) for x in re.search(r"weight \[g\] : (.*)", h)[1].split(",")]
    w = {
        k: round(sum(U.get(k, [0])), 1)
        for k in ("flush", "Prime tower", "Support", "Support interface", "Support transition")
    }
    return (
        name,
        T,
        "total",
        round(sum(G), 1),
        G,
        "sum check",
        round(sum(sum(v) for v in U.values()), 1),
        "changes",
        ch,
        w,
        {k: v for k, v in U.items() if k not in w},
    )


def runs(cases, n=3):
    from multiprocessing.pool import ThreadPool

    for r in ThreadPool(n).imap(run, cases):
        print(*r, flush=True)

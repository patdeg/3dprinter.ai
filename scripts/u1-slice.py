#!/usr/bin/env python3
"""Slice STL parts for the U1 with OrcaSlicer (run on the slicer host).
  u1-slice.py out.gcode part.stl[:TOOLHEAD] ... [--support] [--scale F] [--copies N] [--preset TOOLHEAD=preset.json] [--set key=value] [--3mf project.3mf]
--set overrides any Orca setting; for per-toolhead lists give comma values (e.g. textured_plate_temp=65,65,65,65).
Parts keep their relative positions (one multi-colour object) and are centred on the bed.
--copies N places N instances of that object in a centred grid, GAP mm apart (3MF instancing: the mesh is stored once).
Base printer/filament settings: the 3MF named by $U1_BASE_3MF."""
from xml.sax.saxutils import quoteattr
import json, math, os, pathlib, re, shutil, struct, subprocess, sys, tempfile, zipfile
ROOT = pathlib.Path(__file__).resolve().parent.parent
ORCA = os.path.expanduser("~/.local/opt/3d/orcaslicer/orcaslicer.AppImage")
GAP = 10   # mm between copies

def triangles(path):
    d = open(path, "rb").read()
    n = struct.unpack_from("<I", d, 80)[0] if len(d) > 84 else 0
    if n and len(d) == 84 + 50 * n:
        v = [struct.unpack_from("<3f", d, 84 + 50 * i + 12 + 12 * j) for i in range(n) for j in range(3)]
    else:
        v = [tuple(map(float, m)) for m in re.findall(rb"vertex\s+(\S+)\s+(\S+)\s+(\S+)", d)]
    assert v and len(v) % 3 == 0, "%s: empty or broken STL" % path
    return v

def main(argv):
    support = "--support" in argv
    scale = 1.0
    copies = 1
    sets = []
    keep3mf = None
    presets, parts, rest, it = {}, [], [], iter(a for a in argv if a != "--support")
    for a in it:
        if a == "--preset":
            t, f = next(it).split("=", 1); presets[int(t)] = json.loads(pathlib.Path(f).read_text())
        elif a == "--scale": scale = float(next(it))
        elif a == "--copies": copies = int(next(it))
        elif a == "--set": sets.append(next(it).split("=", 1))
        elif a == "--3mf": keep3mf = pathlib.Path(next(it)).resolve()
        else: rest.append(a)
    if len(rest) < 2: sys.exit(__doc__)
    out = pathlib.Path(rest[0]).resolve()
    for a in rest[1:]:
        f, _, t = a.partition(":"); t = int(t or 1)
        assert 1 <= t <= 4, "toolhead must be 1-4"
        parts.append((pathlib.Path(f).stem, t, [tuple(scale * c for c in v) for v in triangles(f)]))
    every = [v for _, _, vs in parts for v in vs]
    lo = [min(v[i] for v in every) for i in range(3)]; hi = [max(v[i] for v in every) for i in range(3)]
    cols = math.ceil(math.sqrt(copies)); rows = math.ceil(copies / cols)
    w, d = hi[0] - lo[0], hi[1] - lo[1]
    grid = (cols * w + (cols - 1) * GAP, rows * d + (rows - 1) * GAP)
    assert max(grid + (hi[2] - lo[2],)) <= 265, "too big for the U1 (270 mm)"
    moves = [(135 - grid[0] / 2 + c * (w + GAP) - lo[0], 135 + grid[1] / 2 - (r + 1) * d - r * GAP - lo[1], -lo[2])
             for r, c in (divmod(k, cols) for k in range(copies))]

    objects = ""
    for i, (_, _, vs) in enumerate(parts, 1):
        index, tri = {}, []
        for j in range(0, len(vs), 3): tri.append([index.setdefault(v, len(index)) for v in vs[j:j + 3]])
        objects += ('<object id="%d" type="model"><mesh><vertices>' % i + "".join('<vertex x="%.5f" y="%.5f" z="%.5f"/>' % v for v in index)
                    + "</vertices><triangles>" + "".join('<triangle v1="%d" v2="%d" v3="%d"/>' % tuple(t) for t in tri) + "</triangles></mesh></object>")
    model = ('<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
             '<metadata name="Application">BambuStudio-02.08.01.55</metadata><metadata name="OrcaSlicer">2.5.2</metadata>'
             '<metadata name="BambuStudio:3mfVersion">1</metadata><resources>' + objects + '<object id="99" type="model"><components>'
             + "".join('<component objectid="%d"/>' % i for i in range(1, len(parts) + 1))
             + '</components></object></resources><build>'
             + "".join('<item objectid="99" transform="1 0 0 0 1 0 0 0 1 %f %f %f" printable="1"/>' % m for m in moves) + '</build></model>')
    cfg = '<?xml version="1.0" encoding="UTF-8"?><config><object id="99"><metadata key="name" value=%s/><metadata key="extruder" value="%d"/>' % (quoteattr(out.stem), parts[0][1])
    if support: cfg += '<metadata key="enable_support" value="1"/><metadata key="support_type" value="tree(auto)"/>'
    cfg += "".join('<part id="%d" subtype="normal_part"><metadata key="name" value=%s/><metadata key="extruder" value="%d"/></part>' % (i, quoteattr(n), t)
                   for i, (n, t, _) in enumerate(parts, 1)) + "</object></config>"

    ref = zipfile.ZipFile(os.environ.get("U1_BASE_3MF") or sys.exit("set U1_BASE_3MF (see .env.example)"))  # a 3MF exported from Snapmaker Orca for your U1: supplies machine/filament settings
    project = json.loads(ref.read("Metadata/project_settings.config"))
    changed = project.setdefault("different_settings_to_system", [""] * 6)
    for tool, preset in presets.items():
        keys = []
        for k, v in preset.items():
            if k not in ("filament_settings_id", "compatible_printers") and isinstance(project.get(k), list) and isinstance(v, list):
                n = len(project[k]) // 4
                if n: project[k][(tool - 1) * n:tool * n] = (v * n)[:n]; keys.append(k)
        changed[tool] = ";".join(sorted(keys))
    for k, v in sets:
        assert k in project, "unknown setting: " + k
        if isinstance(project[k], list):
            new = v.split(",")
            assert len(new) == len(project[k]), "%s needs %d comma values" % (k, len(project[k]))
            project[k] = new
        else:
            project[k] = v
        changed[0] = ";".join(sorted(set(filter(None, changed[0].split(";"))) | {k}))   # else Orca reloads the preset value
    with tempfile.TemporaryDirectory() as t:
        with zipfile.ZipFile(t + "/in.3mf", "w") as z:
            z.writestr("[Content_Types].xml", ref.read("[Content_Types].xml"))
            z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
            z.writestr("3D/3dmodel.model", model)
            z.writestr("Metadata/model_settings.config", cfg)
            z.writestr("Metadata/project_settings.config", json.dumps(project))
        if keep3mf: shutil.copy(t + "/in.3mf", keep3mf)
        subprocess.run([ORCA, "--slice", "0", "--outputdir", t, t + "/in.3mf"], capture_output=True, timeout=3600)  # big CMYW lithophanes take 15+ min
        if not pathlib.Path(t, "result.json").exists(): sys.exit("slicing failed: Orca wrote no result.json (crashed?)")
        result = json.loads(pathlib.Path(t, "result.json").read_text())
        if result.get("return_code") != 0: sys.exit("slicing failed: " + result.get("error_string", "?"))
        warn = [p.get("warning_message") for p in result.get("sliced_plates", []) if p.get("warning_message")]
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(t + "/plate_1.gcode", out)
    g = out.read_text(errors="replace")
    print("wrote", out)
    for pattern in (r"estimated printing time \(normal mode\) = (.*)", r"total filament used \[g\] = (.*)", r"; nozzle_temperature = (.*)", r"; textured_plate_temp = (.*)"):
        m = re.search(pattern, g); print(" ", pattern.split(" = ")[0].replace("\\", "").strip("; "), "=", m.group(1) if m else "?")
    print("  toolheads used:", sorted({int(x) + 1 for x in re.findall(r"(?m)^T([0-3])\b", g)}), " warnings:", warn or "none")

if __name__ == "__main__":
    main(sys.argv[1:])

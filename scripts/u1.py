#!/usr/bin/env python3
"""Snapmaker U1 over its local API.
  u1.py status
  u1.py upload file.gcode          (never starts the print)
  u1.py start NAME.gcode --yes     (only after the user said to print it)
  u1.py pause|resume|cancel --yes"""
import json, os, sys, urllib.error, urllib.parse, urllib.request, uuid
HOST = os.environ.get("U1_HOST") or sys.exit("set U1_HOST (see .env.example; load it with: set -a; . ./.env; set +a)")
BASE = "http://%s:7125" % HOST

def api_key():
    """SNAPMAKER_U1_API_KEY from the environment, else from .env in the repo root. Never print it."""
    key, env = os.environ.get("SNAPMAKER_U1_API_KEY", ""), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".env")
    if not key and os.path.exists(env):
        for line in open(env):
            name, _, value = line.strip().partition("=")
            if name.replace("export ", "").strip() == "SNAPMAKER_U1_API_KEY":
                key = value.split("#")[0].strip().strip("\"'")
    return key

AUTH = {"X-Api-Key": api_key()} if api_key() else {}

def get(path, method="GET", data=None, headers={}, timeout=15):
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={**AUTH, **headers})
    return urllib.request.urlopen(req, timeout=timeout).read()

def query(q):
    return json.loads(get("/printer/objects/query?" + q))["result"]["status"]

def state():
    return query("print_stats")["print_stats"]["state"]

def status():
    s = query("print_stats&virtual_sdcard&print_task_config&heater_bed&extruder&extruder1&extruder2&extruder3&toolhead")
    p, f = s["print_stats"], s["print_task_config"]
    print("state: %s  file: %s  progress: %d%%" % (p["state"], p["filename"] or "-", 100 * s["virtual_sdcard"]["progress"]))
    for i in range(4):
        e = s["extruder%s" % (i or "")]
        print("toolhead %d: %s %s %s  #%s  %.0f C" % (i + 1, f["filament_vendor"][i], f["filament_type"][i], f["filament_sub_type"][i],
              f["filament_color_rgba"][i][:6], e["temperature"]))
    t = s["toolhead"]
    z = "Z %.0f mm (275 = lowest)" % t["position"][2] if "z" in t["homed_axes"] else "Z unknown (not homed)"
    print("bed %.0f C   %s" % (s["heater_bed"]["temperature"], z))

def upload(path):
    name = os.path.basename(path)
    assert name.endswith(".gcode"), "upload a .gcode file"
    if state() in ("printing", "paused"):
        listed = json.loads(get("/server/files/list?root=gcodes"))["result"]
        assert name not in [f["path"] for f in listed], "that name is already on the printer and a print is running"
    b = uuid.uuid4().hex
    body = (b'--' + b.encode() + b'\r\nContent-Disposition: form-data; name="root"\r\n\r\ngcodes\r\n--' + b.encode()
            + b'\r\nContent-Disposition: form-data; name="file"; filename="' + name.replace('"', "_").replace("\r", "_").replace("\n", "_").encode() + b'"\r\n\r\n'
            + open(path, "rb").read() + b'\r\n--' + b.encode() + b'--\r\n')
    r = json.loads(get("/server/files/upload", "POST", body, {"Content-Type": "multipart/form-data; boundary=" + b}, 600))
    assert not r.get("print_started"), "printer says it STARTED: check it now"
    m = json.loads(get("/server/files/metadata?filename=" + urllib.parse.quote(name)))["result"]
    print("uploaded %s (not started). %d min, %.0f g, bed %s C, nozzle %s C" % (name, m.get("estimated_time", 0) / 60,
          m.get("filament_weight_total", 0), m.get("first_layer_bed_temp"), m.get("first_layer_extr_temp")))

def main(argv):
    cmd = argv[0] if argv else ""
    yes = "--yes" in argv
    args = [a for a in argv[1:] if a != "--yes"]
    if cmd == "status": status()
    elif cmd == "upload" and len(args) == 1: upload(args[0])
    elif cmd in ("start", "pause", "resume", "cancel"):
        if not yes: sys.exit("refused: %s needs --yes, and only after the user asked for it just now" % cmd)
        path = "/printer/print/" + cmd
        if cmd == "start":
            if len(args) != 1: sys.exit("start needs the file name on the printer")
            if state() not in ("standby", "complete", "cancelled"): sys.exit("refused: printer is " + state())
            path += "?filename=" + urllib.parse.quote(args[0])
        get(path, "POST", timeout=60)
        print(cmd, "sent; state is now", state())
    else: sys.exit(__doc__)

if __name__ == "__main__":
    try: main(sys.argv[1:])
    except urllib.error.HTTPError as e: sys.exit("printer refused: HTTP %s (401 = API key missing or wrong)" % e.code)
    except OSError as e: sys.exit("printer unreachable: %s" % e)

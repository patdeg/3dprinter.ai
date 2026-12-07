#!/usr/bin/env python3
"""Kobra S1 (LAN mode, <S1-IP>) via anycubic-lan. needs: pip install anycubic-lan (Python 3.13+).
  kobra.py status | files [N] | start NAME --yes | pause | resume | stop --yes | upload FILE.gcode.3mf | cam [out.jpg]
Protocol: anycubic-lan docs/PROTOCOL.md section 7.3. One MQTT client at a time: close Slicer Next first."""
import asyncio, json, os, subprocess, sys, time, uuid
import aiohttp
from anycubic_lan import AnycubicLanClient, handshake
from anycubic_lan.models import ReportKind

HOST = os.environ.get("KOBRA_HOST") or sys.exit("set KOBRA_HOST (see .env.example; load it with: set -a; . ./.env; set +a)")
class K:                       # ReportKind has no 'file'/'video'; the client only reads .value
    def __init__(s, v): s.value = v

def env(kind, action, data):
    return {"type": kind, "action": action, "timestamp": int(time.time()*1000), "msgid": str(uuid.uuid4()), "data": data}

async def main(a):
    cmd = a[0] if a else "status"
    if cmd in ("start", "stop") and "--yes" not in a: sys.exit(f"{cmd} needs --yes")
    files = [x for x in a[1:] if not x.startswith("--")]
    if cmd in ("start", "upload") and not files: sys.exit(f"usage: kobra.py {cmd} FILE" + (" --yes" if cmd == "start" else ""))
    async with aiohttp.ClientSession() as s:
        info = await handshake(s, HOST)
    c = AnycubicLanClient(info)
    raw = []
    orig = c._handle_message
    def tap(topic, payload):
        try: raw.append((topic, json.loads(payload)))
        except Exception: pass
        orig(topic, payload)
    c._handle_message = tap
    await c.connect()
    send = lambda kind, action, data: c._publish(K(kind), env(kind, action, data))
    async def replies(kind, secs):
        await asyncio.sleep(secs)
        return [m for t, m in raw if m.get("type") == kind]
    try:
        await asyncio.sleep(3)                       # let the initial queries answer
        st = c.state
        if cmd == "status":
            print(st.status, "nozzle", st.temperatures.nozzle, "bed", st.temperatures.bed, "job", st.job)
        elif cmd == "files":
            send("file", "listLocal", {"path": "/"})
            for m in await replies("file", 5):
                for r in (m.get("data") or {}).get("records", [])[: int(a[1]) if len(a) > 1 else 10]:
                    print(r["filename"], r["size"])
                print(m.get("state"), m.get("code"))
        elif cmd == "start":
            name = files[0]
            if "idle" not in str(st.status).lower() or (st.temperatures.nozzle or 0) <= 0:
                sys.exit(f"refusing to start: status {st.status}, nozzle {st.temperatures.nozzle} (must be idle with a sane nozzle reading)")
            data = {"taskid": "-1", "filename": name, "filepath": "/", "filetype": 1, "file_key": "", "file_name": "",
                    "project_type": 1, "task_settings": {"ai_detect": 0, "camera_timelapse": 0},
                    "ams_settings": {"use_ams": False, "ams_box_mapping": []}}
            send("print", "start", data)
            for m in await replies("print", 15):
                print(m.get("action"), m.get("state"), m.get("code"), m.get("msg") or "")
        elif cmd in ("pause", "resume", "stop"):
            send("print", cmd, {"taskid": "-1"})
            for m in await replies("print", 5):
                print(m.get("action"), m.get("state"), m.get("code"))
        elif cmd == "upload":      # same request that was verified by hand: curl -F gcode=@file <signed URL>
            url = c.state.file_upload_url
            assert url and url.startswith(f"http://{HOST}:") and not set(url) & set('"\\\n\r '), "unexpected upload URL from the printer"
            r = subprocess.run(["curl", "-s", "-m", "300", "-F", f"gcode=@{files[0]}", "--config", "-"],
                               input=f'url = "{url}"\n', capture_output=True, text=True)   # URL via stdin: the token stays out of ps
            print(r.stdout)
            if r.returncode: sys.exit(f"upload failed (curl exit {r.returncode})")
        elif cmd == "cam":
            send("video", "startCapture", {})
            await asyncio.sleep(4)
            url = c.state.camera_url
            assert url and url.startswith(f"http://{HOST}"), "unexpected camera URL from the printer"
            out = a[1] if len(a) > 1 else "cam.jpg"
            r = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", url, "-frames:v", "1", out], timeout=30)
            print("frame ->", out if r.returncode == 0 else f"failed ({r.returncode})")
    finally:
        await c.disconnect()

asyncio.run(main(sys.argv[1:]))

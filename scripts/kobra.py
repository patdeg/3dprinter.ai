#!/usr/bin/env python3
"""Kobra S1 (LAN mode, <S1-IP>) via anycubic-lan. needs: pip install anycubic-lan (Python 3.13+).
  kobra.py status | files [N] | start NAME --yes | pause | resume | stop --yes | upload FILE.gcode.3mf | cam [out.jpg]
Protocol: anycubic-lan docs/PROTOCOL.md section 7.3. One MQTT client at a time: close Slicer Next first."""
import asyncio, json, os, subprocess, sys, time, uuid
import aiohttp
from anycubic_lan import AnycubicLanClient, handshake
from anycubic_lan.models import ReportKind

HOST = os.environ["KOBRA_HOST"]
class K:                       # ReportKind has no 'file'/'video'; the client only reads .value
    def __init__(s, v): s.value = v

def env(kind, action, data):
    return {"type": kind, "action": action, "timestamp": int(time.time()*1000), "msgid": str(uuid.uuid4()), "data": data}

async def main(a):
    cmd = a[0] if a else "status"
    if cmd in ("start", "stop") and "--yes" not in a: sys.exit(f"{cmd} needs --yes")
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
            name = a[1]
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
            assert url, "printer reported no upload URL"
            r = subprocess.run(["curl", "-s", "-m", "300", "-F", f"gcode=@{a[1]}", "--config", "-"],
                               input=f'url = "{url}"\n', capture_output=True, text=True)   # URL via stdin: the token stays out of ps
            print(r.stdout)
        elif cmd == "cam":
            send("video", "startCapture", {})
            await asyncio.sleep(4)
            url = c.state.camera_url
            out = a[1] if len(a) > 1 else "cam.jpg"
            r = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", url, "-frames:v", "1", out], timeout=30)
            print("frame ->", out if r.returncode == 0 else f"failed ({r.returncode})")
    finally:
        await c.disconnect()

asyncio.run(main(sys.argv[1:]))

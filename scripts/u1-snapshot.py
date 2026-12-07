#!/usr/bin/env python3
"""One picture from the Snapmaker U1's built-in camera (stock firmware). usage: u1-snapshot.py out.jpg
Turns the chamber light on for the picture, then puts it back.
The picture can show the inside of your home: keep it out of git (the repo ignores *.jpg)."""
import base64, http.client, json, os, socket, struct, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from u1 import AUTH, BASE, HOST, get
PORT = 7125

def wake():
    """camera.start_monitor only exists on the websocket, so do a minimal one by hand."""
    s = socket.create_connection((HOST, PORT), timeout=10)
    key = base64.b64encode(os.urandom(16)).decode()
    s.sendall(("GET /websocket HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
               "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n%s\r\n" % (HOST, PORT, key, "".join("%s: %s\r\n" % kv for kv in AUTH.items()))).encode())
    reply = s.recv(4096)
    assert b" 101 " in reply.split(b"\r\n")[0], "websocket refused: %r" % reply[:100]
    msg = json.dumps({"jsonrpc": "2.0", "id": 4711, "method": "camera.start_monitor", "params": {"domain": "lan", "interval": 0}}).encode()
    assert 125 < len(msg) < 65536 or len(msg) <= 125
    head = bytes([0x81, 0x80 | len(msg)]) if len(msg) <= 125 else bytes([0x81, 0xFE]) + struct.pack(">H", len(msg))
    mask = os.urandom(4)
    s.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(msg)))
    got, end = b"", time.time() + 8
    while b'"id": 4711' not in got and b'"id":4711' not in got and time.time() < end:
        got += s.recv(65536)
    s.close()
    i = got.find(b"4711")
    print("camera reply:", got[max(0, i - 80):i + 80].decode("utf-8", "replace") if i >= 0 else "none")

def light(r, g, b, w):
    cmd = "SET_LED LED=cavity_led RED=%g GREEN=%g BLUE=%g WHITE=%g" % (r, g, b, w)
    get("/printer/gcode/script?script=" + urllib.parse.quote(cmd), "POST")

before = json.loads(get("/printer/objects/query?led%20cavity_led"))["result"]["status"]["led cavity_led"]["color_data"][0]
last = "none"
try:
    light(1, 1, 1, 1)
    time.sleep(2)            # let the camera adjust its exposure
    wake()
    for attempt in range(5):
        time.sleep(2)
        try:
            data = get("/server/files/camera/monitor.jpg")
        except (OSError, http.client.HTTPException) as e:   # caught the camera mid-write: retry
            last = str(e); continue
        if data[:2] != b"\xff\xd8" or data[-2:] != b"\xff\xd9":
            last = "partial JPEG"; continue
        open(sys.argv[1], "wb").write(data)
        print("saved", sys.argv[1], len(data), "bytes")
        break
    else:
        sys.exit("no picture: " + last)
finally:
    light(*before)

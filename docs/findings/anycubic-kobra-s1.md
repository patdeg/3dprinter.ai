# Anycubic Kobra S1 over LAN mode (firmware 2.7.2.7)

Hardware-confirmed 2026-12-06 unless marked. Protocol credit: the `anycubic-lan` library and its `docs/PROTOCOL.md`.

- Port 18910 HTTP: `/info` (discovery), signed handshake, `gcode_upload`. MQTT over TLS on 9883 (self-signed). Camera: HTTP-FLV on 18088. **One client at a time.**
- **Upload:** `POST` multipart to the signed `fileUploadurl` from the info report, **field name `gcode`**. The field `file` returns `{"code":19007,"message":"Invalid gcode file"}` (misleading: the file is fine). Treat the URL as a password.
- **Plain `.gcode` was refused at start** with code 10537 "nozzle size of the gcode file is inconsistent with the device", but the printer then had a 0.6 mm nozzle configured and a 0.4 mm fitted. After the nozzle was fixed only the `.gcode.3mf` was tried, so whether plain gcode works with a matching nozzle is untested.
- **Start:** `print/start` with `filetype 1`, `filepath "/"`, `project_type 1`, and **`ams_settings` always present**. Without an ACE box, `{"use_ams": false, "ams_box_mapping": []}` worked. Missing it gives 10115. Extra unknown fields give 10110.
- **Listing storage:** `file/listLocal` with `{"path": "/"}`; an empty path gets no answer.
- **Camera:** send `video/startCapture` first; without it the FLV port gives no data. Then `ffmpeg -i <camera url> -frames:v 1 out.jpg`.
- **Status `busy`** means calibrating, heating or faulted. Do not start until `idle`.
- **Error 10124 "extruder Ntc error"** with the nozzle reading -65 C: the screen showed a wrong-nozzle mismatch (0.6 mm configured, 0.4 fitted). Fixing the nozzle setting and a restart cleared it; the printer then ran a 10 minute self-calibration. Do not retry start blindly on a thermistor error.
- Jobs started from storage keep `taskid "-1"`; pause/resume/stop with `{"taskid": "-1"}` work.
- Libraries tried: `kobra-connect` (status, no upload or list that worked) and `anycubic-lan` (typed state, pause/resume/stop, light). The rest is in `scripts/kobra.py`.

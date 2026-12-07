#!/usr/bin/env python3
"""Clean a photo for a lithophane with Gemini's image model, through Demeterics (one paid call per run).
  photo-clean.py photo.jpg [--portrait|--landscape] [--extra "remove the man on the left"] [--go]
Without --go it only prints the prompt, the request size and the cost estimate (no call).
Key: DEMETERICS_API_KEY (environment). Output: <photo>-clean-<n>.png next to the input.
Cost: about $0.07 per image (gemini-3.1-flash-image via Demeterics, 2026-12). One image per call, no retries."""
import base64, json, os, sys, urllib.error, urllib.request

URL = "https://api.demeterics.com/imagen/v1/generate"
MODEL = "gemini-3.1-flash-image"
COST = 0.07  # USD per image, from Demeterics' own price table

PROMPT = """Edit this photo for a backlit colour lithophane (a translucent 3D print about 10 x 14 cm).
Keep every person's face, hair, expression and body exactly as in the original photo; do not invent or change faces.
- Remove background people and clutter; keep the main subjects and the landmark.
- Frame the subjects so they fill most of the image ({framing}); crop, do not distort.
- Even, soft, front lighting: no blown highlights or deep shadows on faces or skin; lift dark clothing slightly.
- Plain clothing areas: remove small text, logos and fine fabric texture that would print as noise.
- Smooth, clean sky and background gradients; moderate, natural saturation.
- Sharp edges between large shapes, photographic look, no added text, borders or watermarks.
{extra}"""


def main(a):
    if not a or a[0].startswith("-"):
        sys.exit(__doc__)
    src = a[0]
    portrait = "--landscape" not in a
    extra = a[a.index("--extra") + 1] if "--extra" in a else ""
    prompt = PROMPT.format(framing="portrait 3:4" if portrait else "landscape 4:3", extra=extra).strip()
    data = open(src, "rb").read()
    assert len(data) < 4_000_000, "reference image must be under 4 MB: resize it first"
    body = {"provider": "google", "model": MODEL, "prompt": prompt, "n": 1,
            "aspect_ratio": "3:4" if portrait else "4:3",
            "reference_images": [{"base64": base64.b64encode(data).decode(), "label": "original_photo"}]}
    print(prompt, f"\n\nrequest: 1 image, {len(data)//1024} KB reference, about ${COST:.2f}")
    if "--go" not in a:
        print("dry run: add --go to spend it"); return
    key = os.environ.get("DEMETERICS_API_KEY") or sys.exit("DEMETERICS_API_KEY not set")
    req = urllib.request.Request(URL, json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "Authorization": "Bearer " + key})
    try:
        r = json.load(urllib.request.urlopen(req, timeout=180))
    except urllib.error.HTTPError as e:  # no retry: a 429 or quota error must stop the run
        sys.exit(f"HTTP {e.code}: {e.read()[:300].decode(errors='replace')}")
    if r.get("error"):
        sys.exit(f"error: {r['error']}")
    stem = os.path.splitext(src)[0]
    for i, img in enumerate(r.get("images", []), 1):
        assert img.get("base64") or str(img.get("url", "")).startswith("https://"), "unexpected image URL"
        raw = base64.b64decode(img["base64"]) if img.get("base64") else urllib.request.urlopen(img["url"], timeout=60).read()
        out = f"{stem}-clean-{i}.png"
        open(out, "wb").write(raw)
        print(f"-> {out} ({img.get('width')}x{img.get('height')})")
    print(f"cost reported: ${r.get('cost_usd', 0):.3f}. Compare the faces with the original before using it.")


if __name__ == "__main__":
    main(sys.argv[1:])

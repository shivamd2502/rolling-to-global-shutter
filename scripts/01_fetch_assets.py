"""Download the openly licensed images used in the blog from Wikimedia Commons and write ATTRIBUTION.md.

Only files with a free licence (CC0, public domain, CC BY, CC BY-SA) are listed. Large photos are saved as
resized copies (max 1600 px wide); CC BY-SA requires saying so, which ATTRIBUTION.md does.
"""
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import cv2
import numpy as np

UA = "rolling-shutter-blog-research/1.0 (educational project)"
OUT = Path(__file__).resolve().parents[1] / "data" / "external"
FILES = {  # Commons title -> local name
    "File:Close-up of a VHS Player Circuit Board.jpg": "pcb_scene.jpg",
    "File:Propellor with rolling-shutter artifact.jpg": "real_propeller.jpg",
    "File:Rolling-shutter effect on road sign.jpg": "real_road_sign.jpg",
    "File:Rolling Shutter Globe still.png": "real_globe_still.jpg",
    "File:Rolling Shutter Globe moved.png": "real_globe_moved.jpg",
    "File:Slow Global Shutter vs Slow Rolling Shutter.gif": "global_vs_rolling.gif",
    "File:Rolling shutter effect animation.gif": "rolling_animation.gif",
    "File:Rolling shutter effect.svg": "rolling_diagram.svg",
}


def api(**p):
    p["format"] = "json"
    req = urllib.request.Request("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(p), headers={"User-Agent": UA})
    return json.load(urllib.request.urlopen(req, timeout=60))


def get(url: str) -> bytes:
    """Polite download: identify ourselves, wait between requests, back off when the server says 429."""
    for attempt in range(6):
        try:
            time.sleep(3)
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=120).read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 5:
                raise
            wait = int(e.headers.get("Retry-After", 0) or 0) or 30 * (attempt + 1)
            print(f"  server asked us to slow down (429); waiting {wait}s")
            time.sleep(wait)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    d = api(action="query", titles="|".join(FILES), prop="imageinfo", iiprop="url|size|extmetadata",
            iiextmetadatafilter="LicenseShortName|LicenseUrl|Artist|Credit")
    rows = []
    seen = set()
    for page in d["query"]["pages"].values():
        if page["title"] in seen:
            continue
        seen.add(page["title"])
        ii = page["imageinfo"][0]
        local = FILES[page["title"]] if page["title"] in FILES else FILES[page["title"].replace("_", " ")]
        m = ii["extmetadata"]
        lic = m["LicenseShortName"]["value"]
        assert lic.startswith(("CC0", "Public domain", "CC BY")), f"unexpected licence {lic} for {page['title']}"
        author = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", m.get("Artist", {}).get("value", "unknown")))).strip()
        dst = OUT / local
        data = None if dst.exists() else get(ii["url"])
        resized = data is None and local.endswith(".jpg") and (ii["width"] > 1600 or not ii["url"].lower().split("?")[0].endswith((".jpg", ".jpeg")))
        if data is None:
            pass
        elif local.endswith(".jpg") and ii["width"] > 1600:
            img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
            img = cv2.resize(img, (1600, round(img.shape[0] * 1600 / img.shape[1])), interpolation=cv2.INTER_AREA)
            cv2.imwrite(str(dst), img, [cv2.IMWRITE_JPEG_QUALITY, 90]); resized = True
        elif local.endswith(".jpg") and not ii["url"].lower().endswith((".jpg", ".jpeg")):   # png -> jpg copy
            img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
            cv2.imwrite(str(dst), img, [cv2.IMWRITE_JPEG_QUALITY, 92]); resized = True
        else:
            dst.write_bytes(data)
        rows.append((local, page["title"].replace("File:", ""), author, lic, "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(page["title"].replace(" ", "_")), resized))
        print("saved", local, lic)
    lines = ["# Attribution for third-party images", "",
             "All files below come from Wikimedia Commons under free licences. Resized or re-encoded copies are marked "
             "*(modified: resized / re-encoded)*. The code in this repository is MIT-licensed; these images keep their own licences.", "",
             "| Local file | Title on Commons | Author | Licence | Source |", "|---|---|---|---|---|"]
    for local, title, author, lic, url, resized in sorted(rows):
        lines.append(f"| `{local}`{' *(modified: resized / re-encoded)*' if resized else ''} | {title} | {author} | {lic} | [page]({url}) |")
    (OUT / "ATTRIBUTION.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

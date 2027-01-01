"""Export blog/post.md into a Markdown-based blog project (content/posts/<slug>.md + public/posts/<slug>/...).

    python scripts/06_export_post.py --blog D:/shivam_blog [--slug rolling-shutter-to-global-shutter]

Rewrites the relative asset paths to site paths, copies the figures, external images and comparison videos,
and turns $...$ inside raw-HTML lines (figure captions) into math placeholders the blog understands.
"""
import argparse
import html
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser()
ap.add_argument("--blog", required=True)
ap.add_argument("--slug", default="rolling-shutter-to-global-shutter")
ap.add_argument("--cover", default="fig_frames_board.png")
a = ap.parse_args()
blog, slug = Path(a.blog), a.slug
out_assets = blog / "public" / "posts" / slug
out_assets.mkdir(parents=True, exist_ok=True)

text = (ROOT / "blog" / "post.md").read_text(encoding="utf-8")
front, body = re.match(r"^---\n([\s\S]*?)\n---\n([\s\S]*)$", text).groups()

copied = []
def copy(src: Path, name: str):
    dst = out_assets / name
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(src, dst)
    copied.append(name)
    return f"/posts/{slug}/{name}"

body = re.sub(r"\.\./data/external/([\w.\-]+)", lambda m: copy(ROOT / "data" / "external" / m.group(1), m.group(1)), body)
body = re.sub(r"\.\./results/figures/([\w.\-]+)", lambda m: copy(ROOT / "results" / "figures" / m.group(1), m.group(1)), body)
body = re.sub(r"\.\./data/videos/(\w+)/comparison\.mp4", lambda m: copy(ROOT / "data" / "videos" / m.group(1) / "comparison.mp4", f"videos/{m.group(1)}.mp4"), body)

def html_line_math(line: str) -> str:
    if not line.lstrip().startswith("<"):
        return line
    return re.sub(r"(?<![\\$])\$(?!\s)([^$\n]+?)(?<!\s)\$(?!\d)",
                  lambda m: f'<span class="math" data-display="0" data-tex="{html.escape(m.group(1).strip(), quote=True)}"></span>', line)
body = "\n".join(html_line_math(l) for l in body.split("\n"))

cover = copy(ROOT / "results" / "figures" / a.cover, a.cover) if a.cover not in copied else f"/posts/{slug}/{a.cover}"
front = front.rstrip() + f"\ncover: {cover}"
(blog / "content" / "posts" / f"{slug}.md").write_text(f"---\n{front}\n---\n{body}", encoding="utf-8")
print("post written; copied:", len(set(copied)), "files")
for f in sorted(set(copied)):
    print("  ", f, f"{(out_assets / f).stat().st_size // 1024} KB")

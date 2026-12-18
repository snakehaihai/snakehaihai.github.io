"""Keep short videos on Pages, stream large originals from the matching Git tree."""
from html import escape
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import quote


def git_rev(ref):
    return subprocess.check_output(["git", "rev-parse", "--verify", ref], text=True).strip()


def prepare(site, revision):
    # The branch root is exactly the source assets/video directory, including nested previews.
    if git_rev(revision + "^{tree}") != git_rev("HEAD:assets/video"):
        raise ValueError("Media revision does not match the videos in this build")
    base = f"https://raw.githubusercontent.com/snakehaihai/snakehaihai.github.io/{revision}/"
    folder = site / "assets/video"
    remote = {}
    for video in folder.rglob("*.mp4"):
        if not video.is_file() or video.stat().st_size <= 12_000_000:
            continue
        path = video.relative_to(folder).as_posix()
        remote["/assets/video/" + path] = base + quote(path)

    # Keep query strings, poster URLs, controls, and all existing player behavior.
    media_attr = re.compile(r"""(\b(?:src|data-video-src|data-view)=["'])(/assets/video/[^"'?#]+?\.mp4)""")
    for page in site.rglob("*.html"):
        source = page.read_text(encoding="utf-8")
        updated = media_attr.sub(lambda m: m[1] + remote.get(m[2], m[2]), source)
        if updated != source:
            page.write_text(updated, encoding="utf-8")

    # Only replace copies in the generated site. Old shared links open a full-window player.
    for old, url in remote.items():
        copy = site / old.lstrip("/")
        if copy.is_symlink() or not copy.resolve().is_relative_to(site.resolve()):
            raise ValueError(f"Unexpected video path: {copy}")
        copy.unlink()
        copy.mkdir()
        (copy / "index.html").write_text(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(copy.stem)} | Shenghai Yuan</title>
<style>html,body,video{{margin:0;width:100%;height:100%;display:block;background:#000}}</style></head>
<body><video autoplay playsinline controls preload="metadata" src="{escape(url)}"></video></body></html>
""", encoding="utf-8")

    size = sum(p.stat().st_size for p in site.rglob("*") if p.is_file())
    print(f"Streaming {len(remote)} original videos. Pages size: {size:,} bytes.")
    if size >= 1_000_000_000:
        raise ValueError("Generated site exceeds the GitHub Pages size limit")


if __name__ == "__main__":
    prepare(Path("_site"), sys.argv[1])

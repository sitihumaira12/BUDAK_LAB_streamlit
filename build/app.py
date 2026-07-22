"""
app.py — Streamlit wrapper for the BUDAK LAB static site.

This site is hand-built HTML/CSS/JS (not Python), so this file doesn't
rewrite it as native Streamlit widgets. Instead it loads each page,
inlines the local CSS/JS, points images/videos at the right place, and
renders it with streamlit.components.v1.html so the whole thing (loader,
animations, hover effects, etc.) keeps working exactly as designed.

How navigation works:
- Internal links (Home / Team / a member's profile / "back to team") are
  rewritten from "page3.html" style links to "?page=page3" style links,
  with target="_top" so clicking them reloads the *real* Streamlit page
  (not just the embedded iframe). app.py reads st.query_params to decide
  which page/member to render.
- Images are served through Streamlit's static file server (the ./static
  folder, enabled via .streamlit/config.toml -> enableStaticServing).
- Videos are NOT bundled into the app (they're too large to inline and
  Streamlit's static server won't serve .mp4 with the right content
  type). Instead they're streamed straight from this GitHub repo via the
  jsDelivr CDN, so make sure assets/videos/*.mp4 stay committed to
  GITHUB_USER/GITHUB_REPO on GITHUB_BRANCH below.
"""

import re
import json
import urllib.parse
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

# ---- point this at your repo (used only to build video CDN links) ----
GITHUB_USER = "sitihumaira12"
GITHUB_REPO = "BUDAK-LAB"
GITHUB_BRANCH = "main"
CDN_BASE = f"https://cdn.jsdelivr.net/gh/{GITHUB_USER}/{GITHUB_REPO}@{GITHUB_BRANCH}"

ROOT = Path(__file__).parent

PAGES = {
    "index": "index.html",
    "page2": "page2.html",
    "page3": "page3.html",
    "profile": "profile.html",
}

# rough content height per page so the embedded page doesn't get clipped
# or leave a big empty gap. Tweak these if you add/remove sections.
PAGE_HEIGHTS = {
    "index": 2600,
    "page2": 1500,
    "page3": 2000,
    "profile": 1900,
}

st.set_page_config(page_title="BUDAK LAB", layout="wide")

# hide Streamlit's own chrome so it feels like a real site, not an app
st.markdown(
    """
    <style>
    #MainMenu, header, footer {visibility: hidden;}
    div.block-container {padding: 0; max-width: 100%;}
    iframe {border: none;}
    </style>
    """,
    unsafe_allow_html=True,
)


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def inline_local_scripts(html: str) -> str:
    """Replace <script src="local.js"></script> with the file's content
    inline, applying the small navigation patches each file needs so
    clicks/redirects go to the top-level Streamlit page instead of
    getting lost inside the embedded iframe. External <script src="http...">
    tags (e.g. the GSAP CDN) are left alone."""

    def _sub(match):
        src = match.group(1)
        if src.startswith("http"):
            return match.group(0)
        js_path = ROOT / src
        if not js_path.exists():
            return ""  # skip missing/optional files instead of breaking the page
        code = js_path.read_text(encoding="utf-8")

        if src == "page1.js":
            code = code.replace(
                "window.location.href = dest;",
                "window.top.location.href = dest;",
            )
        if src == "page3.js":
            code = code.replace(
                'window.location.href = "profile.html?id=" + encodeURIComponent(member.id);',
                'window.top.location.href = "?page=profile&id=" + encodeURIComponent(member.id);',
            )
        if src == "profile.js":
            code = code.replace(
                'const params = new URLSearchParams(window.location.search);\r\n  const id = params.get("id");',
                'const id = (window.BL_PARAMS && window.BL_PARAMS.id) || null;',
            )
            code = code.replace(
                'const params = new URLSearchParams(window.location.search);\n  const id = params.get("id");',
                'const id = (window.BL_PARAMS && window.BL_PARAMS.id) || null;',
            )

        return f"<script>\n{code}\n</script>"

    return re.sub(r'<script src="([^"]+)"></script>', _sub, html)


def inline_stylesheet(html: str) -> str:
    css = read("style.css")
    return re.sub(
        r'<link\s+rel="stylesheet"\s+href="style\.css"\s*/?>',
        f"<style>\n{css}\n</style>",
        html,
    )


def rewrite_images(html: str) -> str:
    return re.sub(
        r'assets/images/([^"\')]+)',
        r"/app/static/images/\1",
        html,
    )


def rewrite_videos(html: str) -> str:
    def _sub(match):
        filename = match.group(1)
        return CDN_BASE + "/assets/videos/" + urllib.parse.quote(filename)

    return re.sub(r'assets/videos/([^"\')]+)', _sub, html)


def rewrite_nav_links(html: str) -> str:
    def _href(match):
        page, frag = match.group(1), match.group(2) or ""
        return f'href="?page={page}{frag}"'

    html = re.sub(r'href="(index|page2|page3|profile)\.html(#[^"]*)?"', _href, html)

    # make sure every rewritten link forces a top-level (real) navigation
    def _add_target(match):
        tag = match.group(0)
        if "target=" in tag:
            return tag
        return tag[:-1] + ' target="_top">'

    html = re.sub(r'<a href="\?page=[^"]*"[^>]*>', _add_target, html)
    return html


def build_page(page_key: str, member_id: str) -> str:
    html = read(PAGES[page_key])
    html = inline_stylesheet(html)
    html = inline_local_scripts(html)
    html = rewrite_images(html)
    html = rewrite_videos(html)
    html = rewrite_nav_links(html)

    params_json = json.dumps({"page": page_key, "id": member_id})
    inject = f"<script>window.BL_PARAMS = {params_json};</script>"
    html = html.replace("<head>", "<head>\n" + inject, 1)

    return html


# ---- render ----
query_page = st.query_params.get("page", "index")
if query_page not in PAGES:
    query_page = "index"
member_id = st.query_params.get("id", "")

page_html = build_page(query_page, member_id)
components.html(
    page_html,
    height=PAGE_HEIGHTS.get(query_page, 1800),
    scrolling=True,
)

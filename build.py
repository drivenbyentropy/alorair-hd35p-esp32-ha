#!/usr/bin/env python3
"""Build the GitHub Pages site for the HD35P CAN integration notes.

Source of truth: ../documents/forum-post-hd35p.md
Outputs into this directory:
  index.html   self-contained page (GitHub Pages serves it at /)
  README.md    the same content as the repo landing page
  .nojekyll    stop Pages running Jekyll over the output

Run:  /opt/hermes/.venv/bin/python3 build.py
"""

from pathlib import Path
import datetime
import hashlib
import re

import markdown

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "documents" / "forum-post-hd35p.md"
TPL = Path(
    "/opt/data/profiles/projects/skills/productivity/project-report-publishing/templates/report-page.html"
)

PAGE_URL = "https://drivenbyentropy.github.io/alorair-hd35p-esp32-ha/"
SUBTITLE = (
    "Two-way local control of a non-Wi-Fi Sentinel HD35P crawlspace dehumidifier: "
    "RJ45 CAN tap, ESPHome bridge, decoded protocol, 23 entities."
)
FOOTER = (
    "Compiled {date} from the project records in "
    "<code>crawlspace-moisture-remediation</code>. "
    "Protocol findings apply to the controller revision noted above — "
    "verify the byte map on your own unit before trusting it."
)


def split_source() -> tuple[str, str]:
    """Return (h1_text, body_markdown) with the leading H1 removed.

    The H1 titles the README; the page header supplies its own title, so the
    body is what both outputs share.
    """
    text = SRC.read_text(encoding="utf-8")
    lines = text.splitlines()
    h1 = ""
    while lines and not lines[0].strip():
        lines.pop(0)
    if lines and lines[0].startswith("# "):
        h1 = lines.pop(0)[2:].strip()
    while lines and not lines[0].strip():
        lines.pop(0)
    return h1, "\n".join(lines)


def render_html(body_md: str) -> str:
    html = markdown.markdown(
        body_md, extensions=["tables", "fenced_code", "sane_lists", "attr_list"]
    )
    # Inline the wiring diagram: the README references wiring.svg, but the page
    # must stay a single self-contained file.
    svg = (HERE / "wiring.svg").read_text(encoding="utf-8")
    svg = svg.split("?>", 1)[-1].strip()
    html = re.sub(
        r"<p><img[^>]*wiring\.svg[^>]*/?></p>",
        lambda m: f'<figure style="margin:22px 0">{svg}</figure>',
        html,
    )
    # Lift the closing "Status:" paragraph into a blockquote so the page ends on
    # the state of the work rather than mid-section.
    return re.sub(
        r"<p><strong>Status:</strong>(.*?)</p>",
        r'<blockquote><strong>Status:</strong>\1</blockquote>',
        html,
        flags=re.S,
    )


def main() -> None:
    h1, body_md = split_source()

    page = TPL.read_text(encoding="utf-8")
    # The markdown H1 is the single source of the page title, so the page, the
    # <title> tag and the README cannot drift apart.
    page = page.replace("{{TITLE}}", h1)
    page = page.replace("{{SUBTITLE}}", SUBTITLE)
    page = page.replace("{{BODY}}", render_html(body_md))
    page = page.replace("{{FOOTER}}", FOOTER.format(date=datetime.date.today().isoformat()))
    # Finished text, so no Draft badge on the published page.
    page = page.replace('<span class="badge">Draft</span>\n', "")
    (HERE / "index.html").write_text(page, encoding="utf-8")

    readme = f"# {h1}\n\n**Rendered page:** {PAGE_URL}\n\n{body_md}\n"
    # GitHub renders README images through its camo proxy, which keys on the URL:
    # same path, changed file => stale picture. Stamp the content hash into the
    # query so every diagram revision is a new URL.
    svg_hash = hashlib.sha1((HERE / "wiring.svg").read_bytes()).hexdigest()[:10]
    readme = readme.replace("(wiring.svg)", f"(wiring.svg?v={svg_hash})")
    (HERE / "README.md").write_text(readme, encoding="utf-8")
    (HERE / ".nojekyll").write_text("", encoding="utf-8")

    print(f"title:      {h1}")
    print(f"index.html  {len(page):>7} bytes")
    print(f"README.md   {len(readme):>7} bytes")
    print("tables in page:", page.count("<table>"))
    print("external refs:", len(re.findall(r'(?:src|href)="https?://', page)))


if __name__ == "__main__":
    main()

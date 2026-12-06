#!/usr/bin/env python3
"""Build the GitHub Pages site for the HD35P CAN write-up.

Source of truth: ../documents/forum-post-hd35p.md (the reviewed draft).
Outputs into this directory:
  index.html   self-contained page (GitHub Pages serves it at /)
  README.md    the same content as the repo landing page
  .nojekyll    stop Pages running Jekyll over the output

Run:  /opt/hermes/.venv/bin/python3 build.py
"""

from pathlib import Path
import datetime
import re

import markdown

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "documents" / "forum-post-hd35p.md"
TPL = Path(
    "/opt/data/profiles/projects/skills/productivity/project-report-publishing/templates/report-page.html"
)

TITLE = "AlorAir Sentinel HD35P over CAN — ESPHome + Home Assistant"
SUBTITLE = (
    "Two-way local control of a non-Wi-Fi Sentinel HD35P crawlspace dehumidifier: "
    "RJ45 CAN tap, ESPHome bridge, decoded protocol, 20 entities. "
    "Verified on the bench, December 2026."
)
FOOTER = (
    "Compiled {date} from the project records in "
    "<code>crawlspace-moisture-remediation</code>. "
    "Protocol findings apply to the controller revision noted above — "
    "verify the byte map on your own unit before trusting it."
)


def body_from_markdown() -> str:
    text = SRC.read_text(encoding="utf-8")
    lines = text.splitlines()
    # Drop the leading H1 and the "Draft post for ..." italic line: the page
    # header supplies both. Keep everything from the first real paragraph on.
    while lines and (lines[0].startswith("# ") or not lines[0].strip()):
        lines.pop(0)
    while lines and (lines[0].startswith("*") and lines[0].rstrip().endswith("*")):
        lines.pop(0)
    while lines and not lines[0].strip():
        lines.pop(0)
    md = "\n".join(lines)
    html = markdown.markdown(
        md, extensions=["tables", "fenced_code", "sane_lists", "attr_list"]
    )
    # Drop the terminal "Status:" paragraph into a footer-ish block instead of
    # leaving it buried at the end of the last section.
    html = re.sub(
        r"<p><strong>Status:</strong>(.*?)</p>",
        r'<blockquote><strong>Status:</strong>\1</blockquote>',
        html,
        flags=re.S,
    )
    return html


def main() -> None:
    body = body_from_markdown()
    page = TPL.read_text(encoding="utf-8")
    page = page.replace("{{TITLE}}", TITLE)
    page = page.replace("{{SUBTITLE}}", SUBTITLE)
    page = page.replace("{{BODY}}", body)
    page = page.replace(
        "{{FOOTER}}",
        FOOTER.format(date=datetime.date.today().isoformat()),
    )
    # Finished text, so no Draft badge on the published page.
    page = page.replace('<span class="badge">Draft</span>\n', "")

    (HERE / "index.html").write_text(page, encoding="utf-8")

    readme = SRC.read_text(encoding="utf-8")
    readme = readme.replace(
        "*Draft post for the Home Assistant community thread \"Automate Alorair Sentinel HD55 dehumidifier\" (#306084).*",
        "Write-up of a working local ESPHome/Home Assistant integration for the "
        "AlorAir Sentinel HD35P (non-Wi-Fi) crawlspace dehumidifier over its RJ45 "
        "CAN remote port. Rendered page: see the GitHub Pages link in the repo "
        "description.\n\n"
        "Originally prepared for the [Home Assistant community thread]"
        "(https://community.home-assistant.io/t/automate-alorair-sentinel-hd55-dehumidifier/306084).",
    )
    (HERE / "README.md").write_text(readme, encoding="utf-8")
    (HERE / ".nojekyll").write_text("", encoding="utf-8")

    print(f"index.html  {len(page):>7} bytes")
    print(f"README.md   {len(readme):>7} bytes")
    print("tables in page:", page.count("<table>"))
    print("external refs:", len(re.findall(r'(?:src|href)="https?://', page)))


if __name__ == "__main__":
    main()

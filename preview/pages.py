"""Generate deep links that also work under a GitHub Pages project prefix."""

from html import escape
import json
from string import Template
from pathlib import Path


def pages(site, apps):
    shell = (site / "index.html").read_text()
    header = shell[shell.index("<header>") : shell.index("</header>") + 9]
    footer = shell[shell.index("<footer") : shell.index("</footer>") + 9]
    content = json.loads((site / "listings.json").read_text())
    template = Template((Path(__file__).parent / "page.tmpl").read_text())
    for item in apps:
        data = content.get(item["id"], {})
        view = {k: escape(str(v)) for k, v in item.items()}
        for k in ("about", "headline", "tip", "access"):
            view[k] = escape(data.get(k, ""))
        view["about"] = view["about"] or view["description"]
        view["headline"] = view["headline"] or "About this app"
        view["controls"] = "".join(
            "<div><dt>" + escape(key) + "</dt><dd>" + escape(action) + "</dd></div>"
            for key, action in data.get("controls", [])
        )
        view["poster"] = (
            '<img src="screens/'
            + item["id"]
            + '.png" alt="'
            + view["name"]
            + ' in FlipCTL">'
            if (site / "screens" / (item["id"] + ".png")).exists()
            else ""
        )
        view["kb"] = str((item["size"] + 1023) // 1024)
        view["filename"] = view["file"].split("/")[-1]
        directory = site / "apps" / item["id"]
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "index.html").write_text(
            template.substitute(header=header, footer=footer, **view)
        )

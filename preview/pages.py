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
    templates = Path(__file__).parent
    player = Template((templates / "player.tmpl").read_text())
    console = Template((templates / "switch.tmpl").read_text())
    about = (templates / "about.tmpl").read_text()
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
        nx = item.get("platform") == "flopaNX"
        shelf = "./?platform=flopaNX#apps" if nx else "./#apps"
        view.update(
            platform="flopaNX" if nx else "all",
            shelf=shelf,
            groupurl=shelf if nx else "./?category=" + view["category"] + "#apps",
            groupname="Switch only" if nx else view["category"],
            badge="Switch only · " + view["category"] if nx else view["category"],
            system="flopaNX" if nx else "FlipCTL",
            download="Get for Switch" if nx else "Download",
            requirements=(
                "<h2>Switch only</h2><p>Requires flopaNX with FlipCTL 24 and the Python Runtime. "
                "Open FlopaStore → Browse → Switch only. This app uses Switch hardware "
                "that the browser preview cannot access.</p>"
                '<p><a href="https://github.com/aifadetri/flopaNX">Get flopaNX ↗</a></p>'
                if nx
                else about
            ),
        )
        if nx and not view["poster"]:
            view["poster"] = '<div class="nx-placeholder">' + view["name"] + "</div>"
        view["player"] = (console if nx else player).substitute(view)
        directory = site / "apps" / item["id"]
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "index.html").write_text(
            template.substitute(header=header, footer=footer, **view)
        )

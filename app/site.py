"""Content, page registry and template environment shared by FastAPI and build_static.py."""

import hashlib
import json
import math
import re
import statistics
from functools import lru_cache
from pathlib import Path

import markdown
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from . import routes as route_registry

BASE = Path(__file__).resolve().parent.parent
TEMPLATES = BASE / "templates"
PROJECT_FILTER_MIN = 5
HISTOGRAM_BIN = 20

def load(relative):
    return json.loads((BASE / relative).read_text(encoding="utf-8"))


def slugify(value):
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def asset_version():
    digest = hashlib.sha256()
    for folder in ("static/css", "static/js"):
        for path in sorted((BASE / folder).glob("*")):
            digest.update(path.read_bytes())
    return digest.hexdigest()[:10]


def load_notes():
    notes = []
    for path in sorted((BASE / "misc").glob("*/*.md")):
        text = path.read_text(encoding="utf-8")
        heading = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
        title = heading.group(1).strip() if heading else path.stem.replace("-", " ").title()
        body = text.replace(heading.group(0), "", 1) if heading else text
        body = re.sub(r"(?m)^(?![ \t]*(?:[-*+]|\d+\.)[ \t])(\S.*)\n(?=[ \t]*[-*+][ \t]\S)", r"\1\n\n", body)
        html = markdown.markdown(body, extensions=["fenced_code", "tables", "sane_lists"])
        html = re.sub(r"<h1>(\d+)\.\s*", r"<h2>", html).replace("</h1>", "</h2>")
        html = html.replace("<table>", '<div class="table-scroll"><table>').replace("</table>", "</table></div>")
        html = html.replace("<pre>", '<pre tabindex="0">')
        notes.append({
            "title": title,
            "topic": path.parent.name.replace("-", " ").title(),
            "path": f"/misc/{path.parent.name}/{path.stem}/",
            "source": f"misc/{path.parent.name}/{path.name}",
            "html": Markup(html),
        })
    return notes


def team_stats(our_team):
    teams = sorted(load("static/data/skills.json"), key=lambda team: -team["score"])
    scores = [team["score"] for team in teams]
    quartiles = statistics.quantiles(scores, n=4, method="inclusive")
    deciles = statistics.quantiles(scores, n=10, method="inclusive")
    mean = statistics.mean(scores)
    deviation = statistics.stdev(scores)

    upper = math.ceil((max(scores) + 1) / HISTOGRAM_BIN) * HISTOGRAM_BIN
    bins = []
    for start in range(0, upper, HISTOGRAM_BIN):
        members = [team for team in teams if start <= team["score"] < start + HISTOGRAM_BIN]
        bins.append({
            "start": start,
            "end": start + HISTOGRAM_BIN,
            "count": len(members),
            "ours": any(team["team"] == our_team for team in members),
        })

    scale = len(scores) * HISTOGRAM_BIN / (deviation * math.sqrt(2 * math.pi))
    curve = [
        {"x": x, "y": scale * math.exp(-((x - mean) ** 2) / (2 * deviation ** 2))}
        for x in range(0, upper + 1, 4)
    ]
    width, height = 720, 320
    left, right, top, bottom = 40, 12, 28, 44
    plot_w, plot_h = width - left - right, height - top - bottom
    y_max = math.ceil((max(b["count"] for b in bins) + 1) / 4) * 4

    def sx(value):
        return left + value / upper * plot_w

    def sy(value):
        return top + plot_h - value / y_max * plot_h

    for item in bins:
        x0, x1 = sx(item["start"]) + 1, sx(item["end"]) - 1
        y0, base = sy(item["count"]), sy(0)
        radius = min(4, (x1 - x0) / 2, base - y0)
        item["path"] = (
            f"M{x0:.1f},{base:.1f} V{y0 + radius:.1f} Q{x0:.1f},{y0:.1f} {x0 + radius:.1f},{y0:.1f} "
            f"H{x1 - radius:.1f} Q{x1:.1f},{y0:.1f} {x1:.1f},{y0 + radius:.1f} V{base:.1f} Z"
        ) if item["count"] else ""
        item["x"] = round(sx(item["start"]), 1)
        item["w"] = round(sx(item["end"]) - sx(item["start"]), 1)
        item["cx"] = round((x0 + x1) / 2, 1)
        item["top"] = round(y0, 1)
        mid = (item["start"] + item["end"]) / 2
        reference = sy(scale * math.exp(-((mid - mean) ** 2) / (2 * deviation ** 2)))
        item["label_y"] = round(min(y0, reference) - 34, 1)
    chart = {
        "width": width,
        "height": height,
        "left": left,
        "right": width - right,
        "top": top,
        "base": top + plot_h,
        "plot_h": plot_h,
        "x_ticks": [{"value": v, "x": round(sx(v), 1)} for v in range(0, upper + 1, 40)],
        "y_ticks": [{"value": v, "y": round(sy(v), 1)} for v in range(0, y_max + 1, 4)],
        "curve": "M" + " L".join(f"{sx(p['x']):.1f},{sy(p['y']):.1f}" for p in curve),
    }

    rank = next((index + 1 for index, team in enumerate(teams) if team["team"] == our_team), None)
    ours = next((team for team in teams if team["team"] == our_team), None)

    return {
        "teams": teams,
        "count": len(teams),
        "median": round(statistics.median(scores)),
        "top_quarter": round(quartiles[2]),
        "top_tenth": round(deciles[8]),
        "leader": max(scores),
        "mean": round(mean),
        "deviation": round(deviation, 1),
        "bins": bins,
        "chart": chart,
        "bin_width": HISTOGRAM_BIN,
        "our_team": our_team,
        "our_rank": rank,
        "our_score": ours["score"] if ours else None,
        "top_count": 15,
    }


def load_experience(research):
    """Research roles take their finding and contributions from data/research.json."""
    entries = load("data/experience.json")
    for entry in entries:
        entry["paper"] = research if entry.get("publication") == research["slug"] else None
        if entry["paper"]:
            entry["result"] = research["summary"]
            entry["bullets"] = research["contributions"]
    return entries


@lru_cache(maxsize=1)
def content():
    site = load("data/site.json")
    projects = load("data/projects.json")
    research = load("data/research.json")
    robotics = load("data/robotics.json")
    notes = load_notes()
    registry = route_registry.build(site, projects, research, notes)
    categories = []
    for project in projects:
        project["path"] = registry[project["slug"]]["path"]
        for category in project["categories"]:
            if category not in categories:
                categories.append(category)
    return {
        "site": site,
        "routes": registry,
        "public_routes": route_registry.public(registry),
        "nav": route_registry.NAV,
        "experience": load_experience(research),
        "projects": projects,
        "project_categories": categories,
        "show_project_filters": len(projects) >= PROJECT_FILTER_MIN,
        "research": research,
        "robotics": robotics,
        "misc": load("data/misc.json"),
        "notes": notes,
        "stats": team_stats(robotics["stats"]["our_team"]),
        "cv": {
            "education": load("cv_doc/education.json"),
            "projects": load("cv_doc/projects.json"),
            "coursework": load("cv_doc/coursework.json"),
            "skills": load("cv_doc/skills.json"),
            "updated": load("cv_doc/meta.json")["updated"],
        },
        "asset_version": asset_version(),
        "slugify": slugify,
    }


def pages():
    data = content()
    registry = data["routes"]
    research = data["research"]
    headline = " \u00b7 ".join(data["site"]["headline"])
    listing = [
        {
            "id": "home",
            "template": "home.html",
            "key": "home",
            "title": f"Henry Tran | {headline}",
            "description": "Henry Tran is a UCLA electrical engineering student: ML research accepted to the COLM 2026 ER Workshop, 13th worldwide in VEX U Skills, seeking internships.",
            "priority": "1.0",
        },
        {
            "id": "cv",
            "template": "cv.html",
            "key": "cv",
            "title": "CV | Henry Tran",
            "description": "Curriculum vitae of Henry Tran: education, publication, projects, coursework, and skills.",
            "priority": "0.8",
        },
        {
            "id": research["slug"],
            "template": "before-you-scale.html",
            "key": "experience",
            "title": f"{research['short_title']} | Henry Tran",
            "description": f"{research['title']}. Accepted to the {research['venue']}.",
            "og_type": "article",
            "priority": "0.9",
        },
        {
            "id": "robotics",
            "template": "mtsac-robotics.html",
            "key": "experience",
            "title": "Mt.SAC Robotics | Henry Tran",
            "description": "Henry Tran's season as lead programmer of the Mt.SAC Robotics Team: 13th in Skills at the VEX-U World Championship 2026.",
            "priority": "0.8",
        },
        {
            "id": "team-stats",
            "template": "team-stats.html",
            "key": "experience",
            "title": "Team Stats | Mt.SAC Robotics",
            "description": "Skills score distribution across the field at the VEX-U World Championship 2026, with the Mt.SAC Robotics result highlighted.",
            "priority": "0.5",
        },
        {
            "id": "misc",
            "template": "misc.html",
            "key": "misc",
            "title": "Misc | Henry Tran",
            "description": "Henry Tran outside of engineering, plus study notes.",
            "priority": "0.4",
        },
    ]
    for project in data["projects"]:
        listing.append({
            "id": project["slug"],
            "template": "project.html",
            "key": "projects",
            "title": f"{project['name']} | Henry Tran",
            "description": project["description"],
            "og_type": "article",
            "priority": "0.7",
            "extra": {"project": project},
        })
    for note in data["notes"]:
        listing.append({
            "id": f"note-{note['path'].strip('/').split('/')[-1]}",
            "template": "note.html",
            "key": "misc",
            "title": f"{note['title']} | Henry Tran",
            "description": f"{note['title']}: study notes by Henry Tran.",
            "priority": "0.3",
            "extra": {"note": note},
        })
    for page in listing:
        page["path"] = registry[page["id"]]["path"]
    listing.append({
        "id": "",
        "path": "/cv/print/",
        "template": "cv-print.html",
        "key": "cv",
        "title": "Henry Tran CV",
        "description": "Print layout of Henry Tran's CV.",
        "noindex": True,
    })
    return listing


NOT_FOUND = {
    "id": "",
    "path": "/404.html",
    "template": "404.html",
    "key": "",
    "title": "Page not found | Henry Tran",
    "description": "This page does not exist.",
    "noindex": True,
}


def context(page, api_base=""):
    data = dict(content())
    data.update(page.get("extra", {}))
    data["page"] = page
    data["api_base"] = api_base
    return data


@lru_cache(maxsize=1)
def environment():
    env = Environment(
        loader=FileSystemLoader(TEMPLATES),
        autoescape=select_autoescape(["html", "xml"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["as_person"] = lambda name: {"@type": "Person", "name": name}
    env.globals["route"] = lambda destination: content()["routes"][destination]["href"]
    return env


def render(page, api_base=""):
    return environment().get_template(page["template"]).render(**context(page, api_base))

"""Builds the chatbot's PROFILE from the same JSON files that render the site."""

import re
from functools import lru_cache

from .site import content


def plain(text):
    return re.sub(r"<[^>]+>", "", text)


@lru_cache(maxsize=1)
def profile():
    data = content()
    site = data["site"]
    research = data["research"]
    robotics = data["robotics"]
    cv = data["cv"]
    lines = [
        f"Name: {site['name']}",
        "School: Third Year at UCLA, B.S. Electrical Engineering",
        "Interests: " + ", ".join(item.lower() for item in site["about"]["focus"]),
        f"Outside of engineering: {site['about']['personal']}",
        f"Email: {site['email']}",
        f"Portfolio: {site['url']}",
        f"CV: {site['url']}/cv/",
        f"Resume PDF: {site['url']}{site['resume']}",
        f"GitHub: {site['links']['github']}",
        f"LinkedIn: {site['links']['linkedin']}",
        "",
        "EDUCATION",
    ]
    for school in cv["education"]:
        lines.append(f"- {school['major']}, {school['name']} (class of {school['graduation_year']})")
    for group in cv["coursework"]:
        lines.append(f"- Coursework, {group['name']}: {', '.join(group['courses'])}")

    lines += ["", "EXPERIENCE"]
    for job in data["experience"]:
        lines.append(f"- {job['title']}, {job['company']} ({job['timeline']}). {plain(job['description'])}")
        lines += [f"  - {bullet}" for bullet in job["bullets"]]

    lines += [
        "",
        "RESEARCH PAPER",
        f"Title: {research['title']}",
        f"Venue: {research['status']} to the {research['venue']}, {research['venue_location']}",
        f"Authors: {', '.join(research['authors'])}",
        f"Summary: {research['summary']}",
        f"Project page: {site['url']}/{research['slug']}/",
    ]
    lines += [f"{link['label']}: {link['href']}" for link in research["links"]]
    for section in research["sections"]:
        lines.append(f"{section['title']} (in Henry's words): {' '.join(section['body'])}")

    lines += [
        "",
        "ROBOTICS",
        f"About the team: {robotics['about']}",
        f"Henry's role (in his words): {robotics['role']}",
        f"Team page: {site['url']}/mtsac-robotics/",
    ]

    lines += ["", "PROJECTS"]
    for project in data["projects"]:
        study = project["case_study"]
        lines.append(f"- {project['name']} ({project['date']}): {project['description']}")
        lines.append(f"  Stack: {', '.join(project['skills'])}")
        lines.append(f"  Team: {', '.join(project['team'])}")
        if project.get("role"):
            lines.append(f"  Henry's role: {project['role']}")
        lines.append(f"  Approach: {' '.join(study['approach'])}")
        lines.append(f"  Results: {' '.join(study['results'])}")
        lines.append(f"  Code: {project['link']}")
        if project.get("demo"):
            lines.append(f"  Live demo: {project['demo']}")
        lines.append(f"  Case study: {site['url']}{project['path']}")
    for item in cv["projects"]:
        lines.append(f"- CV entry ({item['year']}): {item['name']}. Skills: {item['skills']}. {item['link']}")

    lines += ["", "SKILLS"]
    lines += [f"- {group['name']}: {', '.join(group['items'])}" for group in site["skills"]]
    spoken = next((group for group in cv["skills"] if group["name"] == "Languages"), None)
    if spoken:
        lines.append(f"- Spoken languages: {', '.join(spoken['skill_name'])}")
    return "\n".join(lines)

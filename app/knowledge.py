"""loc ai's knowledge base: verified public facts, assembled from the same JSON files
that render the site. Nothing here is written by hand, so the two cannot drift apart."""

import re
from functools import lru_cache

from .site import content


def plain(text):
    return re.sub(r"<[^>]+>", "", text)


def get_coursework():
    coursework = content()["cv"]["coursework"]
    return {
        "note": "Courses Henry has completed. Grades and GPA are not published.",
        "terms": [
            {
                "term": term["term"],
                "school": term["school"],
                "courses": [
                    {
                        "code": course["code"],
                        "title": course["title"],
                        "area": course["category"],
                        "topics": course["topics"],
                    }
                    for course in term["courses"]
                ],
            }
            for term in coursework["terms"]
        ],
        "earlier_coursework": {group["name"]: group["courses"] for group in coursework["earlier"]},
    }


def get_skills():
    data = content()
    skills = {group["name"]: group["items"] for group in data["site"]["skills"]}
    spoken = next((group for group in data["cv"]["skills"] if group["name"] == "Languages"), None)
    if spoken:
        skills["Spoken languages"] = spoken["skill_name"]
    return skills


def get_experience():
    data = content()
    return {
        "roles": [
            {
                "title": job["title"],
                "organization": job["company"],
                "dates": job["timeline"],
                "team_result": job["result"],
                "henrys_contributions": job["bullets"],
                "technologies": job["tech"],
            }
            for job in data["experience"]
        ],
        "robotics_in_his_words": data["robotics"]["role"],
    }


def get_projects(project_id=None):
    projects = content()["projects"]
    selected = [project for project in projects if project["slug"] == project_id] or projects
    return {
        "projects": [
            {
                "id": project["slug"],
                "name": project["name"],
                "date": project["date"],
                "categories": project["categories"],
                "summary": project["description"],
                "stack": project["skills"],
                "team": project["team"],
                "role": project.get("role", "Solo project"),
                "approach": project["case_study"]["approach"],
                "implementation": project["case_study"]["implementation"],
                "challenges": project["case_study"]["challenges"],
                "results": project["case_study"]["results"],
                "has_live_demo": bool(project.get("demo")),
            }
            for project in selected
        ],
        "other_cv_entries": [
            {"name": item["name"], "year": item["year"], "skills": item["skills"]}
            for item in content()["cv"]["projects"]
        ] if not project_id else [],
    }


def get_research():
    research = content()["research"]
    return {
        "id": research["slug"],
        "title": research["title"],
        "status": f"{research['status']} to the {research['venue']}, {research['venue_location']}",
        "authors": research["authors"],
        "summary": research["summary"],
        "henrys_contributions": research["contributions"],
        "in_his_words": {section["title"]: section["body"] for section in research["sections"]},
    }


DATA_TOOLS = {
    "get_coursework": get_coursework,
    "get_skills": get_skills,
    "get_experience": get_experience,
    "get_projects": get_projects,
    "get_research": get_research,
}


@lru_cache(maxsize=1)
def facts():
    data = content()
    site = data["site"]
    return {
        "personal": {
            "name": site["name"],
            "tagline": site["headline"],
            "introduction": site["intro"],
            "looking_for": site["seeking"],
            "year": "Third Year at UCLA, B.S. Electrical Engineering",
            "interests": site["about"]["focus"],
            "outside_of_engineering": site["about"]["outside"],
        },
        "education": data["cv"]["education"],
        "coursework": get_coursework(),
        "research": get_research(),
        "experience": get_experience(),
        "skills": get_skills(),
        "projects": get_projects(),
        "contact": {
            "email": site["email"],
            "github": site["links"]["github"],
            "linkedin": site["links"]["linkedin"],
            "website": site["url"],
        },
        "destinations": [
            {"id": item["id"], "kind": item["kind"], "label": item["label"], "about": item["description"]}
            for item in data["routes"].values()
        ],
    }


def is_scalar(value):
    return isinstance(value, (str, int, float, bool)) or value is None


def lines(value, indent=0):
    pad = "  " * indent
    out = []
    if isinstance(value, dict):
        for key, item in value.items():
            label = str(key).replace("_", " ")
            if is_scalar(item):
                out.append(f"{pad}{label}: {item}")
            elif isinstance(item, list) and all(is_scalar(entry) for entry in item):
                out.append(f"{pad}{label}: {', '.join(str(entry) for entry in item)}")
            else:
                out.append(f"{pad}{label}:")
                out += lines(item, indent + 1)
    elif isinstance(value, list):
        for item in value:
            if is_scalar(item):
                out.append(f"{pad}- {item}")
                continue
            block = lines(item, indent + 1)
            if block:
                block[0] = f"{pad}- {block[0].strip()}"
            out += block
    return out


def render(value):
    return "\n".join(lines(value))


@lru_cache(maxsize=1)
def compact_profile():
    """Short profile that always sits in the prompt. Detail comes from the data tools."""
    data = facts()
    person = data["personal"]
    research = data["research"]
    out = [
        f"Name: {person['name']}",
        f"Tagline: {' / '.join(person['tagline'])}",
        f"School: {person['year']}",
        f"Introduction (his words): {person['introduction']}",
        f"Looking for: {', '.join(person['looking_for'])}",
        f"Interests: {', '.join(person['interests'])}",
        f"Outside of engineering: {', '.join(person['outside_of_engineering'])}",
        "Education: " + "; ".join(
            f"{s['major']}, {s['name']} ({'expected ' if s.get('expected') else ''}{s['graduation_year']})"
            for s in data["education"]
        ),
        "Latest coursework: " + "; ".join(
            f"{term['term']} at {term['school']}: " + ", ".join(f"{c['code']} {c['title']}" for c in term["courses"])
            for term in data["coursework"]["terms"]
        ),
        "Experience: " + "; ".join(
            f"{role['title']}, {role['organization']} ({role['dates']})" for role in data["experience"]["roles"]
        ),
        f"Research paper: {research['title']}. {research['status']}. Authors: {', '.join(research['authors'])}.",
        "Projects: " + "; ".join(f"{p['name']} ({', '.join(p['categories'])})" for p in data["projects"]["projects"]),
        f"Contact: {data['contact']['email']}",
    ]
    return "\n".join(out)


@lru_cache(maxsize=1)
def full_profile():
    """Everything, as text. Used when tool calling is unavailable."""
    data = dict(facts())
    data.pop("destinations")
    return render(data)

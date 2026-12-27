"""The one registry of destinations: every page, section, project, file and outside
link that templates, the chat widget and loc ai are allowed to point at."""

ACTION_KINDS = {
    "navigate": ("page",),
    "scroll": ("section",),
    "open_project": ("project",),
    "open_publication": ("publication",),
}
CARD_ONLY_KINDS = ("file", "external")
NAV = ["home", "about", "experience", "projects", "cv", "contact"]
PUBLIC_FIELDS = ("id", "kind", "path", "section", "href", "label", "description", "external")


def entry(id, kind, label, path="", section="", url="", description="", confirm="", aliases=(), nav_label=""):
    href = url or (f"{path}#{section}" if section else path)
    return {
        "id": id,
        "kind": kind,
        "label": label,
        "nav_label": nav_label or label,
        "path": path,
        "section": section,
        "href": href,
        "external": bool(url),
        "description": description,
        "confirm": confirm or f"Taking you to {label}.",
        "aliases": [alias.lower() for alias in aliases],
    }


def build(site, projects, research, notes):
    listing = [
        entry("home", "page", "Home", path="/",
              description="The homepage",
              confirm="Returning to the homepage.",
              aliases=["home", "homepage", "home page", "main page", "landing page", "start page", "front page"]),
        entry("about", "section", "About", path="/", section="about",
              description="Who Henry is, education and interests",
              confirm="Taking you to the About section.",
              aliases=["about", "about section", "about henry", "about him", "about me", "bio", "biography"]),
        entry("experience", "section", "Experience & Research", path="/", section="experience", nav_label="Experience",
              description="Research and robotics roles, most recent first",
              confirm="Taking you to Henry's experience and research.",
              aliases=["experience", "experience section", "work experience", "experiences", "timeline", "work history",
                       "experience and research", "experience research", "experience and research section"]),
        entry("research", "section", "Research", path="/", section="research",
              description="Henry's research entry under Experience & Research",
              confirm="Taking you to Henry's research.",
              aliases=["research", "research section", "research experience", "research entry", "research work",
                       "publications", "papers", "publication section"]),
        entry("projects", "section", "Projects", path="/", section="projects",
              description="Project cards with case studies and code",
              confirm="Taking you to Henry's projects.",
              aliases=["projects", "projects section", "project section", "portfolio projects", "all projects", "all of the projects", "all of projects"]),
        entry("skills", "section", "Technical skills", path="/", section="skills",
              description="Languages, ML, software, embedded systems and tools",
              confirm="Taking you to Henry's technical skills.",
              aliases=["skills", "technical skills", "skills section", "tech skills", "tech stack", "skill set", "skillset"]),
        entry("contact", "section", "Contact", path="/", section="contact",
              description="Email, GitHub and LinkedIn",
              confirm="Taking you to the Contact section.",
              aliases=["contact", "contact section", "contact info", "contact information", "contact details", "contacts"]),
        entry("cv", "page", "CV", path="/cv/",
              description="Education, publication, projects, coursework and skills",
              confirm="Taking you to Henry's CV.",
              aliases=["cv", "c v", "curriculum vitae", "cv page", "full cv"]),
        entry("coursework", "section", "Coursework", path="/cv/", section="coursework",
              description="Courses by term on the CV",
              confirm="Taking you to the coursework on Henry's CV.",
              aliases=["coursework", "courses", "classes", "coursework section"]),
        entry("misc", "page", "Misc", path="/misc/",
              description="Henry outside of engineering, plus notes",
              confirm="Opening the misc page.",
              aliases=["misc", "miscellaneous", "misc page", "miscellaneous page", "personal page", "hobbies", "notes"]),
        entry("robotics", "page", "Mt.SAC Robotics", path="/mtsac-robotics/",
              description="Henry's season as lead programmer at VEX-U Worlds",
              confirm="Opening the Mt.SAC Robotics page.",
              aliases=["robotics", "robotics page", "mtsac robotics", "mt sac robotics", "robotics team", "vex", "vex u", "vex robotics", "robotics season"]),
        entry("team-stats", "page", "Team stats", path="/mtsac-robotics/team-stats/",
              description="Skills score distribution and leaderboard",
              confirm="Opening the team stats page.",
              aliases=["team stats", "team statistics", "leaderboard", "skills leaderboard", "score distribution", "stats page"]),
        entry(research["slug"], "publication", research["short_title"].title(), path=f"/{research['slug']}/",
              description=f"{research['title']} ({research['venue']})",
              confirm="Opening the Before You Scale project page.",
              aliases=["before you scale", "paper", "research paper", "publication", "paper page",
                       "prm distillation", "prm distillation paper", "prm paper", "colm paper"]),
        entry("resume", "file", "Resume (PDF)", path=site["resume"],
              description="One-page resume",
              confirm="Here's Henry's resume.",
              aliases=["resume", "résumé", "resume pdf", "resume file", "pdf resume"]),
        entry("cv-pdf", "file", "CV (PDF)", path=site["cv_pdf"],
              description="The full CV as a PDF",
              confirm="Here's Henry's CV as a PDF.",
              aliases=["cv pdf", "pdf cv", "cv file", "cv download", "curriculum vitae pdf", "pdf of the cv"]),
        entry("github", "external", "GitHub", url=site["links"]["github"],
              description="github.com/henrytran07",
              confirm="Here's Henry's GitHub.",
              aliases=["github", "github profile", "git hub", "repositories", "repos"]),
        entry("linkedin", "external", "LinkedIn", url=site["links"]["linkedin"],
              description="Henry's LinkedIn profile",
              confirm="Here's Henry's LinkedIn.",
              aliases=["linkedin", "linkedin profile", "linked in"]),
        entry("email", "external", "Email Henry", url=f"mailto:{site['email']}",
              description=site["email"],
              confirm="Here's Henry's email.",
              aliases=["email", "e mail", "mail", "email address"]),
    ]

    for link in research["links"]:
        listing.append(entry(link["id"], "external", f"{research['short_title'].title()}: {link['label']}", url=link["href"],
                             description=research["venue"],
                             confirm=f"Here's the link: {link['label']}.",
                             aliases=link.get("aliases", [])))

    for project in projects:
        listing.append(entry(project["slug"], "project", project["name"], path=f"/projects/{project['slug']}/",
                             description=project["description"],
                             confirm=f"Opening the {project['name']} case study.",
                             aliases=project.get("aliases", []) + [project["name"]]))
        listing.append(entry(f"{project['slug']}-code", "external", f"{project['name']}: code", url=project["link"],
                             description="Source on GitHub",
                             confirm=f"Here's the code for {project['name']}."))
        if project.get("demo"):
            listing.append(entry(f"{project['slug']}-demo", "external", f"{project['name']}: live demo", url=project["demo"],
                                 description="Hosted demo",
                                 confirm=f"Here's the live demo of {project['name']}."))

    for note in notes:
        listing.append(entry(f"note-{note['path'].strip('/').split('/')[-1]}", "page", note["title"], path=note["path"],
                             description=f"{note['topic']} notes",
                             confirm=f"Opening {note['title']}.",
                             aliases=[note["title"]]))

    registry = {}
    for item in listing:
        if item["id"] in registry:
            raise ValueError(f"duplicate destination id: {item['id']}")
        registry[item["id"]] = item
    return registry


def public(registry):
    return [{field: item[field] for field in PUBLIC_FIELDS} for item in registry.values()]


def ids_of(registry, *kinds):
    return [item["id"] for item in registry.values() if item["kind"] in kinds]


def resolve_action(registry, action_type, target):
    """Return the destination for an action, or None when the pair is not allowed."""
    kinds = ACTION_KINDS.get(action_type) if isinstance(action_type, str) else None
    destination = registry.get(target) if isinstance(target, str) else None
    if not kinds or not destination or destination["kind"] not in kinds:
        return None
    return destination


def action_for(destination):
    """The action type that reaches a destination, or None when it may only be offered as a card."""
    for action_type, kinds in ACTION_KINDS.items():
        if destination["kind"] in kinds:
            return {"type": action_type, "target": destination["id"]}
    return None

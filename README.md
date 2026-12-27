# henrytran07.github.io

Portfolio site. Static pages on GitHub Pages, plus a FastAPI backend for the `loc ai`
chatbot that runs as a single Vercel serverless function.

## Layout

```
templates/          Jinja sources. The single source of truth for every page
  base.html           head, metadata, floating nav, footer, chat widget, scripts
  macros.html         icons, tag lists, author lists, project cards
  partials/chat.html  the loc ai launcher and panel
  partials/cv-sections.html  CV sections shared by the online CV and the print layout
  home.html, cv.html, cv-print.html, before-you-scale.html, mtsac-robotics.html,
  team-stats.html, misc.html, note.html, project.html, 404.html
data/               content: site.json, experience.json, projects.json,
                    research.json, robotics.json, misc.json, files/Henry_Tran.pdf
cv_doc/             content for the CV page
misc/<topic>/*.md   notes; each Markdown file becomes /misc/<topic>/<name>/
static/css/site.css design tokens (top of file) and every component
static/js/          site.js (theme, nav, scroll spy, filters, chart) and chat.js
static/fonts/       Geist and Geist Mono, self-hosted (SIL Open Font License)
static/images/      optimized WebP images and the Open Graph image
static/data/        skills.json, the VEX-U Skills leaderboard

app/site.py         loads content, lists pages, renders templates
app/routes.py       the route registry: every page, section, project, file and link
app/main.py         FastAPI app: page routes, static mounts, CORS, 404
app/chat.py         /api/chat: origin check, rate limiting, hands off to the agent
app/intent.py       deterministic handling of plain navigation requests
app/agent.py        Groq tool-calling loop, action validation, fallbacks
app/knowledge.py    loc ai's knowledge base, built from data/ and cv_doc/
app/schemas.py      request and response models, size limits
api/index.py        Vercel entrypoint
build_static.py     renders every page to HTML, plus sitemap.xml and robots.txt
tests/              intent, registry, agent and API tests (the model is mocked)
tools/og.html       source for static/images/og.jpg
tools/make_cv_pdf.py  prints /cv/print/ to data/files/Henry_Tran_CV.pdf
```

Generated files, never edited by hand: `index.html`, `404.html`, `cv/`, `before-you-scale/`,
`mtsac-robotics/`, `misc/**/index.html`, `projects/`, `sitemap.xml`, `robots.txt`.

## Editing content

| To change | Edit |
| --- | --- |
| Name, headline, intro, links, skills | `data/site.json` |
| Experience & Research timeline | `data/experience.json` (a research entry takes its finding and contributions from `data/research.json`) |
| Projects and case studies | `data/projects.json` (add a 960 and 480 px WebP under `static/images/projects/`) |
| Research paper | `data/research.json` |
| Robotics pages | `data/robotics.json`, `static/data/skills.json` |
| CV | `cv_doc/*.json` (`meta.json` holds the last-updated date) |
| Coursework | `cv_doc/coursework.json`: add a new object at the top of `terms` each quarter |
| Destinations and their aliases | `app/routes.py`; project aliases live in `data/projects.json` |
| Misc interests and photos | `data/misc.json` (each interest takes a `photos` list of `src`, `width`, `height`, `alt`) |
| Notes | add `misc/<topic>/<name>.md` |

Category filters appear above the project grid once there are five or more projects
(`PROJECT_FILTER_MIN` in `app/site.py`).

loc ai reads the same files, so its answers stay in step with the site.

Then regenerate the static pages:

```bash
python build_static.py
```

## Local development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
echo "GROQ_API_KEY=your_key_here" > .env
uvicorn app.main:app --reload --port 8000
```

Open http://localhost:8000. Content is cached in memory, so restart the server after
editing a JSON or Markdown file. Template, CSS, and JavaScript edits show up on refresh.

To preview exactly what GitHub Pages serves:

```bash
python build_static.py && python -m http.server 8000
```

The chat panel needs the FastAPI server, or the Vercel deployment, to answer.

## Tests

```bash
pip install httpx
python -m unittest discover tests
```

The tests never call Groq. To run the app against a stand-in model, point `GROQ_API_URL`
at it before starting the server.

## Deploying

**GitHub Pages** serves the repository root. Run `python build_static.py`, commit the
generated HTML with your changes, and push. `.nojekyll` tells Pages to publish the files
as they are.

**Vercel** serves the chatbot API (and the same pages, rendered live):

1. Push to GitHub.
2. In the Vercel project: Settings → Environment Variables → add `GROQ_API_KEY` for
   Production, Preview and Development. The `.env` file is gitignored and never deployed.
3. Redeploy. `https://<your-deployment>/api/health` returns the model id and
   `key_loaded: true` when the variable is set.

On `github.io` the chat widget calls `https://henrytran07-github-io.vercel.app/api/chat`;
everywhere else it calls the current origin. To override, set `API_BASE` in
`build_static.py`.

## How loc ai acts on the site

Every place loc ai may send a visitor is an entry in the route registry (`app/routes.py`).
Templates link through it with `route('cv')`, the chat widget receives a copy of it in each
page, and the model's tools take their allowed values from it. Nothing navigates by URL.

1. **Plain navigation requests** ("take me to the CV", "back home") are resolved in
   `app/intent.py` by matching registry aliases. No model call is made.
2. **Everything else** goes to the Groq model with tools: `navigate_to`, `scroll_to`,
   `open_project`, `open_publication`, `show_link`, and the data tools `get_coursework`,
   `get_skills`, `get_experience`, `get_projects`, `get_research`. Tool arguments are enums
   of registry ids, and the server validates them again before using them.
3. **The reply** is structured: `{"message", "action": {"type", "target"}, "cards", "suggestions"}`.
   `reply` repeats `message` for older clients. Targets are registry ids, never URLs.
4. **The widget** checks the action type and target against its copy of the registry,
   takes the address from the registry, and only then scrolls or navigates.

Safeguards:

- The resume PDF and outside links are only ever offered as cards the visitor clicks.
- If the model proposes navigation but the visitor only asked a question, the action is
  downgraded to a card.
- If Groq rejects a tool call, the server recovers it when it names a declared tool, and
  otherwise answers without tools from the full knowledge base.
- The conversation is kept in `sessionStorage` so it survives page changes and is gone
  when the tab closes or the visitor clears it.

## Chatbot limits

- Requests must come from an origin in `ALLOWED_ORIGINS` (`app/chat.py`) or from the
  deployment's own origin.
- Questions are capped at 600 characters; up to 12 earlier turns may be sent as history.
- Each visitor gets 8 messages a minute and 40 an hour, with a cap of 400 an hour per
  server instance. The counters live in memory, so they reset when Vercel starts a new
  instance. For a hard limit, back them with a shared store such as Upstash Redis.

## CV PDF

`data/files/Henry_Tran_CV.pdf` is printed from `/cv/print/`, a text-only layout of the CV
(`templates/cv-print.html`, styled by `static/css/cv-print.css`). It shares its sections
with the online CV through `templates/partials/cv-sections.html`, so both stay in step,
but the PDF itself has to be regenerated after the CV changes:

```bash
python tools/make_cv_pdf.py
```

The script rebuilds the static pages, serves them locally, and prints the page with
headless Chrome or Chromium. Set `CHROME` to the browser's path if it is not found.

## Open Graph image

Serve the repository root (`python -m http.server 8000`), open `/tools/og.html` at
1200 × 630, and save a screenshot as `static/images/og.jpg`.

# henrytran07.github.io

Portfolio site. Static pages on GitHub Pages, plus a FastAPI backend for the `loc ai`
chatbot that runs as a single Vercel serverless function.

## Layout

```
templates/          Jinja sources. The single source of truth for every page
  base.html           head, metadata, floating nav, footer, chat widget, scripts
  macros.html         icons, tag lists, author lists, project cards
  partials/chat.html  the loc ai launcher and panel
  home.html, cv.html, before-you-scale.html, mtsac-robotics.html,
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
app/main.py         FastAPI app: page routes, static mounts, CORS, 404
app/chat.py         /api/chat (Groq), origin check, rate limiting
app/knowledge.py    builds the chatbot's PROFILE from data/ and cv_doc/
app/schemas.py      request models and size limits
api/index.py        Vercel entrypoint
build_static.py     renders every page to HTML, plus sitemap.xml and robots.txt
tests/test_api.py   API and page tests (the model is mocked)
tools/og.html       source for static/images/og.jpg
```

Generated files, never edited by hand: `index.html`, `404.html`, `cv/`, `before-you-scale/`,
`mtsac-robotics/`, `misc/**/index.html`, `projects/`, `sitemap.xml`, `robots.txt`.

## Editing content

| To change | Edit |
| --- | --- |
| Name, headline, intro, links, skills | `data/site.json` |
| Experience timeline | `data/experience.json` |
| Projects and case studies | `data/projects.json` (add a 960 and 480 px WebP under `static/images/projects/`) |
| Research paper | `data/research.json` |
| Robotics pages | `data/robotics.json`, `static/data/skills.json` |
| CV | `cv_doc/*.json` |
| Misc interests and photos | `data/misc.json` (each interest takes a `photos` list of `src`, `width`, `height`, `alt`) |
| Notes | add `misc/<topic>/<name>.md` |

Category filters appear above the project grid once there are five or more projects
(`PROJECT_FILTER_MIN` in `app/site.py`).

The chatbot reads the same files, so its answers stay in step with the site.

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

## Chatbot limits

- Requests must come from an origin in `ALLOWED_ORIGINS` (`app/chat.py`) or from the
  deployment's own origin.
- Questions are capped at 600 characters; up to 12 earlier turns may be sent as history.
- Each visitor gets 8 messages a minute and 40 an hour, with a cap of 400 an hour per
  server instance. The counters live in memory, so they reset when Vercel starts a new
  instance. For a hard limit, back them with a shared store such as Upstash Redis.

## Open Graph image

Serve the repository root (`python -m http.server 8000`), open `/tools/og.html` at
1200 × 630, and save a screenshot as `static/images/og.jpg`.

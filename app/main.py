import os

from dotenv import load_dotenv
from fastapi import FastAPI, Request, status
from fastapi.exception_handlers import http_exception_handler
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from .chat import ALLOWED_ORIGINS, MODEL_ID, router
from .site import BASE, NOT_FOUND, pages, render

load_dotenv(BASE / ".env")

STATIC_DIRS = ["static", "data", "cv_doc", "files"]
ROOT_FILES = ["robots.txt", "sitemap.xml", "favicon.ico", "google2a451ffc175dbe6b.html"]

app = FastAPI(title="henrytran07.github.io", docs_url=None, redoc_url=None, openapi_url=None)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
    expose_headers=["Retry-After"],
    max_age=600,
)

app.include_router(router)

for folder in STATIC_DIRS:
    directory = BASE / folder
    if directory.is_dir():
        app.mount(f"/{folder}", StaticFiles(directory=str(directory)), name=folder)


def page_route(page):
    def view():
        return HTMLResponse(render(page))

    return view


for page in pages():
    path = page["path"]
    app.add_api_route(path, page_route(page), methods=["GET"], include_in_schema=False)
    if path != "/":
        app.add_api_route(path.rstrip("/"), page_route(page), methods=["GET"], include_in_schema=False)


def root_file(name):
    def view():
        return FileResponse(BASE / name)

    return view


for name in ROOT_FILES:
    if (BASE / name).is_file():
        app.add_api_route(f"/{name}", root_file(name), methods=["GET"], include_in_schema=False)


@app.get("/api/health", status_code=status.HTTP_200_OK)
@app.get("/health", status_code=status.HTTP_200_OK)
def health_status():
    return {
        "status": "healthy",
        "model": MODEL_ID,
        "key_loaded": bool(os.environ.get("GROQ_API_KEY")),
    }


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, error: StarletteHTTPException):
    wants_page = request.method == "GET" and not request.url.path.startswith("/api/")
    if error.status_code == status.HTTP_404_NOT_FOUND and wants_page:
        return HTMLResponse(render(NOT_FOUND), status_code=status.HTTP_404_NOT_FOUND)
    return await http_exception_handler(request, error)

import logging
import os
import time
from collections import defaultdict, deque
from threading import Lock
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Request, status

from . import agent, intent
from .agent import MODEL_ID, Upstream
from .schemas import Answer, Question
from .site import content

router = APIRouter()
log = logging.getLogger("loc-ai")

MAX_BODY_BYTES = 32_000

ALLOWED_ORIGINS = [
    "https://henrytran07.github.io",
    "https://henrytran07-github-io.vercel.app",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:5501",
    "http://127.0.0.1:5501",
]

RATE_LIMITS = [(60, 8), (3600, 40)]
GLOBAL_LIMIT = (3600, 400)

class RateLimiter:
    def __init__(self, limits, global_limit):
        self.limits = limits
        self.global_limit = global_limit
        self.hits = defaultdict(deque)
        self.total = deque()
        self.lock = Lock()

    def reset(self):
        with self.lock:
            self.hits.clear()
            self.total.clear()

    def retry_after(self, key):
        now = time.monotonic()
        longest = max(window for window, _ in self.limits)
        with self.lock:
            recent = self.hits[key]
            while recent and now - recent[0] > longest:
                recent.popleft()
            window, cap = self.global_limit
            while self.total and now - self.total[0] > window:
                self.total.popleft()
            if len(self.total) >= cap:
                return max(1, int(window - (now - self.total[0])))
            for window, cap in self.limits:
                inside = [stamp for stamp in recent if now - stamp <= window]
                if len(inside) >= cap:
                    return max(1, int(window - (now - inside[0])))
            recent.append(now)
            self.total.append(now)
            if len(self.hits) > 5000:
                for stale in [k for k, v in self.hits.items() if not v]:
                    del self.hits[stale]
            return 0


limiter = RateLimiter(RATE_LIMITS, GLOBAL_LIMIT)


def client_key(request: Request):
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def check_origin(request: Request):
    origin = request.headers.get("origin")
    if not origin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Requests must come from the portfolio site")
    if origin in ALLOWED_ORIGINS:
        return
    if urlsplit(origin).netloc == request.headers.get("host"):
        return
    raise HTTPException(status.HTTP_403_FORBIDDEN, "Origin not allowed")


def check_size(request: Request):
    length = request.headers.get("content-length", "0")
    if not length.isdigit() or int(length) > MAX_BODY_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Message is too long")


UPSTREAM_ERRORS = {
    "timeout": (status.HTTP_504_GATEWAY_TIMEOUT, "The model took too long to answer"),
    "unreachable": (status.HTTP_502_BAD_GATEWAY, "The model could not be reached"),
    "busy": (status.HTTP_429_TOO_MANY_REQUESTS, "The assistant is busy. Try again shortly."),
    "tool_failed": (status.HTTP_502_BAD_GATEWAY, "The model returned an error"),
    "error": (status.HTTP_502_BAD_GATEWAY, "The model returned an error"),
}


@router.post("/api/chat", response_model=Answer)
@router.post("/chat", response_model=Answer)
def ask(question: Question, request: Request):
    check_origin(request)
    check_size(request)

    wait = limiter.retry_after(client_key(request))
    if wait:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many messages. Try again shortly.",
            headers={"Retry-After": str(wait)},
        )

    data = content()
    page_id = question.page if question.page in data["routes"] else None
    routed = intent.route(question.question, data["routes"], data["projects"])
    if routed:
        return agent.from_router(question.question, page_id, routed)

    key = os.environ.get("GROQ_API_KEY")
    if not key:
        log.error("GROQ_API_KEY is not set")
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The assistant is not configured")

    history = [{"role": turn.role, "content": turn.content} for turn in question.history]
    try:
        return agent.respond(key, question.question, history, page_id)
    except Upstream as error:
        code, detail = UPSTREAM_ERRORS.get(error.kind, UPSTREAM_ERRORS["error"])
        headers = {"Retry-After": "30"} if error.kind == "busy" else None
        raise HTTPException(code, detail, headers=headers)

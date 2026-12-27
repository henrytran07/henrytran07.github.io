"""Deterministic handling of plain navigation requests, so "take me to the CV" never
depends on a model. Anything less clear-cut returns None and goes to the model."""

import re
import unicodedata

MAX_TOKENS = 14

COMMANDS = [
    "take me", "bring me", "lead me", "direct me", "send me", "go", "navigate", "open", "show", "visit",
    "jump", "scroll", "head", "return", "back", "pull up", "bring up", "view", "see", "explore", "browse",
    "display", "check out", "look at", "switch", "move", "get me",
]
CUES = COMMANDS + ["where", "find", "link", "read", "look", "access", "download", "give me", "send", "share"]
QUESTION_WORDS = {
    "what", "whats", "why", "how", "when", "who", "whom", "which", "whose", "tell", "explain", "describe",
    "summarize", "summarise", "list", "does", "did", "do", "is", "are", "was", "were", "has", "have", "had",
    "should", "compare", "versus", "vs", "many", "much", "know",
}
FILLER = {
    "me", "to", "the", "his", "her", "their", "henry", "henrys", "trans", "tran", "your", "you", "please", "pls",
    "can", "could", "would", "will", "i", "id", "im", "want", "wanna", "like", "love", "lets", "let", "us", "we",
    "page", "pages", "section", "part", "area", "tab", "of", "a", "an", "on", "in", "at", "now", "again", "up",
    "pdf", "site", "website", "portfolio", "over", "just", "and", "then", "there", "here", "some", "all", "s",
    "my", "for", "it", "that", "this", "out", "down", "right", "straight", "quickly", "real", "quick", "hey",
    "hi", "hello", "loc", "ai", "thanks", "thank", "ok", "okay", "so", "one", "ones", "case", "study", "full",
    "with", "from", "into", "by", "or", "screen", "main", "actual", "whole", "entire", "be", "taken", "get",
}
CATEGORY_WORDS = {
    "Machine Learning": ["machine learning", "ml", "ai", "artificial intelligence", "deep learning"],
    "Software Engineering": ["software", "software engineering", "coding", "programming"],
    "Hardware": ["hardware", "electronics", "embedded"],
    "Robotics": ["robotics", "robot"],
}


def normalize(text):
    text = unicodedata.normalize("NFKC", text).lower()
    text = text.replace("σ", "sigma ").replace("é", "e")
    text = re.sub(r"[’'`]", "", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return text.split()


def find(tokens, phrase_tokens):
    size = len(phrase_tokens)
    return [index for index in range(len(tokens) - size + 1) if tokens[index:index + size] == phrase_tokens]


def has_navigation_cue(text):
    """Loose check used to decide whether a model-proposed action may run on its own."""
    tokens = normalize(text)
    return any(find(tokens, cue.split()) for cue in CUES)


def spans(tokens, phrases):
    covered = set()
    for phrase in phrases:
        words = normalize(phrase)
        for start in find(tokens, words):
            covered.update(range(start, start + len(words)))
    return covered


def match_destinations(tokens, registry):
    hits = []
    for destination in registry.values():
        for alias in destination["aliases"]:
            words = normalize(alias)
            if not words:
                continue
            for start in find(tokens, words):
                hits.append((start, start + len(words), destination["id"]))
    kept = []
    for hit in sorted(hits, key=lambda item: (item[0] - item[1], item[0])):
        if all(hit[1] <= other[0] or other[1] <= hit[0] for other in kept):
            kept.append(hit)
    return sorted(kept)


def match_category(tokens, projects):
    project_at = find(tokens, ["projects"]) or find(tokens, ["project"])
    if not project_at:
        return None
    for category, words in CATEGORY_WORDS.items():
        for word in words:
            parts = normalize(word)
            if find(tokens, parts):
                covered = spans(tokens, [word]) | {project_at[0]}
                members = [project["slug"] for project in projects if category in project["categories"]]
                return category, members, covered
    return None


def route(text, registry, projects):
    """Return {"target", "cards", "message", "covered"} for a clear navigation request,
    {"clarify": [...]} for an ambiguous one, or None to hand the message to the model."""
    tokens = normalize(text)
    if not tokens or len(tokens) > MAX_TOKENS:
        return None
    if QUESTION_WORDS & set(tokens):
        return None
    command_tokens = spans(tokens, COMMANDS)
    if not command_tokens:
        return None

    def leftovers(covered):
        return [
            token for index, token in enumerate(tokens)
            if index not in covered and index not in command_tokens and token not in FILLER
        ]

    category = match_category(tokens, projects)
    if category:
        name, members, covered = category
        if leftovers(covered) or not members:
            return None
        return {
            "target": "projects",
            "cards": members,
            "message": f"Here are Henry's {name.lower()} projects.",
        }

    hits = match_destinations(tokens, registry)
    targets = []
    covered = set()
    for start, end, target in hits:
        covered.update(range(start, end))
        if target not in targets:
            targets.append(target)

    if not targets:
        if find(tokens, ["project"]) and not leftovers(set(find(tokens, ["project"]))):
            options = [project["slug"] for project in projects]
            return {"clarify": options, "message": "Which project would you like to open?"}
        return None
    if leftovers(covered):
        return None
    if len(targets) > 1:
        return {"clarify": targets[:4], "message": "Which one would you like?"}
    return {"target": targets[0], "cards": [], "message": registry[targets[0]]["confirm"]}

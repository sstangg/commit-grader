"""Parse GitHub Classroom commit-log .txt files and compute grading stats (no UI)."""
import re
from collections import Counter
from dataclasses import dataclass, field
from functools import cached_property
from datetime import datetime
from pathlib import Path

COMMIT_RE = re.compile(
    r"^\*\s+[0-9a-fA-F]+"
    r":(?P<time>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} [+-]\d{4})"
    r":(?P<email>[^:]*)"
    r":(?P<name>[^:]*)"
    r":(?P<msg>.*)$"
)
CLASSROOM_PREFIX = "[Classroom 50]"

# AI mentions: case-insensitive, optional space/dot/underscore/hyphen between word
# parts, and nothing alphanumeric glued on either side ("claudette" won't match).
_SEP = r"[\s._-]*"
_AI_WORDS = {
    "ChatGPT": [["chat", "gpt"], ["gpt"]],
    "OpenAI": [["open", "ai"]],
    "Claude": [["claude"], ["anthropic"]],
    "Gemini": [["gemini"]],
    "Bard": [["bard"]],
    "Copilot": [["co", "pilot"]],
    "Llama": [["llama"]],
    "Mistral": [["mistral"]],
    "DeepSeek": [["deep", "seek"]],
    "Perplexity": [["perplexity"]],
}
AI_PATTERNS = {
    label: re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(_SEP.join(p) for p in variants)
                      + r")(?![A-Za-z])", re.IGNORECASE)
    for label, variants in _AI_WORDS.items()
}

# Common names for UTC offsets. An offset alone can't pin down one zone, so ambiguous
# ones list the likely candidates (e.g. -0500 is US Eastern standard or Central daylight).
TZ_NAMES = {
    "-1000": "HST", "-0900": "AKST", "-0800": "PST / AKDT", "-0700": "MST / PDT",
    "-0600": "CST / MDT", "-0500": "EST / CDT", "-0400": "EDT / AST", "-0300": "BRT / ADT",
    "+0000": "UTC / GMT", "+0100": "CET / BST", "+0200": "EET / CEST", "+0300": "MSK / EEST",
    "+0400": "GST (Gulf)", "+0530": "IST (India)", "+0545": "NPT", "+0700": "ICT / WIB",
    "+0800": "CST (China) / SGT", "+0900": "JST / KST", "+1000": "AEST", "+1100": "AEDT",
    "+1200": "NZST", "+1300": "NZDT",
}

# Duration tiers in whole minutes (inclusive upper bounds).
TIERS = [(30, "red"), (60, "orange"), (90, "yellow")]


@dataclass
class Commit:
    time: datetime
    email: str
    name: str
    message: str
    extra_lines: list[str] = field(default_factory=list)  # "| ..." continuation text


@dataclass
class Submission:
    path: Path
    raw: str
    commits: list[Commit]  # counted student commits, newest first
    cutoff_line: int       # index of the [Classroom 50] line; it and below are excluded
    name: str
    email: str
    github: str

    @property
    def count(self) -> int:
        return len(self.commits)

    @property
    def first(self) -> datetime | None:
        return self.commits[-1].time if self.commits else None

    @property
    def last(self) -> datetime | None:
        return self.commits[0].time if self.commits else None

    @cached_property  # computed once per file
    def minutes(self) -> int | None:
        """Whole minutes from the earliest counted commit to the top line."""
        if not self.commits:
            return None
        return int((self.last - self.first).total_seconds() // 60)

    @cached_property  # computed once per file
    def tier(self) -> str:
        m = self.minutes
        if m is None:
            return "red"
        return next((name for limit, name in TIERS if m <= limit), "")

    @cached_property  # computed once per file
    def ai_tags(self) -> list[str]:
        return find_ai_mentions("\n".join(
            line for c in self.commits for line in [c.message, *c.extra_lines]))

    @cached_property  # computed once per file
    def timezones(self) -> list[tuple[str, str, int]]:
        """(offset, common name, commit count) for each offset in counted commits."""
        counts = Counter(c.time.strftime("%z") for c in self.commits)
        return [(off, TZ_NAMES.get(off, "unknown"), n) for off, n in counts.most_common()]

    @cached_property  # computed once per file
    def search_text(self) -> str:
        authors = " ".join({c.name for c in self.commits})
        return f"{self.name} {authors} {self.email} {self.github}".lower()


def find_ai_mentions(text: str) -> list[str]:
    return [label for label, rx in AI_PATTERNS.items() if rx.search(text)]


def ai_spans(text: str) -> list[tuple[int, int]]:
    """Character spans of every AI mention in text (for highlighting)."""
    return [m.span() for rx in AI_PATTERNS.values() for m in rx.finditer(text)]


def format_minutes(m: int | None) -> str:
    if m is None:
        return "—"
    if m == 0:
        return "0m"
    d, rem = divmod(m, 1440)
    h, mins = divmod(rem, 60)
    return " ".join(f"{v}{u}" for v, u in ((d, "d"), (h, "h"), (mins, "m")) if v)


QUOTES = "\"'`“”‘’"


def clean(field: str) -> str:
    """Trim whitespace and stray quote marks (e.g. a pasted curly quote)."""
    return field.strip().strip(QUOTES).strip()


def github_from_filename(stem: str, emails: list[str]) -> str:
    """Filenames are assignment-emaillocal-github; both parts may contain hyphens,
    so split right after a known email local part. Fallback: the last segment."""
    for e in emails:
        if e and f"-{e}-" in stem:
            return stem.split(f"-{e}-", 1)[1]
    return stem.rsplit("-", 1)[-1]


def parse_text(raw: str, path: Path) -> Submission:
    commits: list[Commit] = []
    lines = raw.splitlines()
    cutoff_line = len(lines)
    classroom: Commit | None = None
    for i, line in enumerate(lines):
        m = COMMIT_RE.match(line)
        if m:
            c = Commit(datetime.strptime(m["time"], "%Y-%m-%d %H:%M:%S %z"),
                       clean(m["email"]), clean(m["name"]), m["msg"].strip())
            if c.message.startswith(CLASSROOM_PREFIX):
                classroom, cutoff_line = c, i
                break
            commits.append(c)
        elif commits and line.startswith("|") and line[1:].strip():
            commits[-1].extra_lines.append(line[1:].strip())

    # Email local part and name come from the top (latest) student commit. The bot
    # commits are unreliable: their local part may carry a numeric GitHub id prefix
    # ("<digits>+") and their name field isn't always the username.
    bot_email = re.sub(r"^\d+\+", "", classroom.email) if classroom else ""
    top = commits[0] if commits else None
    email = top.email if top else bot_email
    github = github_from_filename(path.stem, [email, bot_email])
    name = top.name if top else github
    return Submission(path, raw, commits, cutoff_line, name, email, github)


def load_folder(folder: Path) -> list[Submission]:
    return [parse_text(p.read_text(encoding="utf-8", errors="replace"), p)
            for p in sorted(Path(folder).glob("*.txt"))]

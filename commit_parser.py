"""Commit-log parsing and grading stats. No UI. See README.md."""
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from functools import cached_property
from pathlib import Path

COMMIT_RE = re.compile(
    r"^\*\s+[0-9a-fA-F]+"
    r":(?P<time>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} [+-]\d{4})"
    r":(?P<email>[^:]*)"
    r":(?P<name>[^:]*)"
    r":(?P<msg>.*)$"
)
TIME_FORMAT = "%Y-%m-%d %H:%M:%S %z"
CLASSROOM_PREFIX = "[Classroom 50]"
CONTINUATION = "|"
GITHUB_ID_PREFIX = re.compile(r"^\d+\+")
QUOTES = "\"'`“”‘’"

WORD_SEPARATOR = r"[\s._-]*"
AI_WORDS = {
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
    label: re.compile(
        r"(?<![A-Za-z0-9])(?:"
        + "|".join(WORD_SEPARATOR.join(parts) for parts in variants)
        + r")(?![A-Za-z])",
        re.IGNORECASE,
    )
    for label, variants in AI_WORDS.items()
}

TZ_NAMES = {
    "-1000": "HST", "-0900": "AKST", "-0800": "PST / AKDT", "-0700": "MST / PDT",
    "-0600": "CST / MDT", "-0500": "EST / CDT", "-0400": "EDT / AST", "-0300": "BRT / ADT",
    "+0000": "UTC / GMT", "+0100": "CET / BST", "+0200": "EET / CEST", "+0300": "MSK / EEST",
    "+0400": "GST (Gulf)", "+0530": "IST (India)", "+0545": "NPT", "+0700": "ICT / WIB",
    "+0800": "CST (China) / SGT", "+0900": "JST / KST", "+1000": "AEST", "+1100": "AEDT",
    "+1200": "NZST", "+1300": "NZDT",
}

TIERS = [(30, "red"), (60, "orange"), (90, "yellow")]
NO_COMMITS_TIER = "red"


@dataclass
class Commit:
    time: datetime
    email: str
    name: str
    message: str
    extra_lines: list[str] = field(default_factory=list)


@dataclass
class Submission:
    path: Path
    raw: str
    commits: list[Commit]
    cutoff_line: int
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

    @cached_property
    def minutes(self) -> int | None:
        if not self.commits:
            return None
        return int((self.last - self.first).total_seconds() // 60)

    @cached_property
    def tier(self) -> str:
        if self.minutes is None:
            return NO_COMMITS_TIER
        return next((name for limit, name in TIERS if self.minutes <= limit), "")

    @cached_property
    def ai_tags(self) -> list[str]:
        return find_ai_mentions("\n".join(
            line for c in self.commits for line in [c.message, *c.extra_lines]))

    @cached_property
    def timezones(self) -> list[tuple[str, str, int]]:
        counts = Counter(c.time.strftime("%z") for c in self.commits)
        return [(offset, TZ_NAMES.get(offset, "unknown"), n) for offset, n in counts.most_common()]

    @cached_property
    def search_text(self) -> str:
        authors = " ".join({c.name for c in self.commits})
        return f"{self.name} {authors} {self.email} {self.github}".lower()


def find_ai_mentions(text: str) -> list[str]:
    return [label for label, rx in AI_PATTERNS.items() if rx.search(text)]


def ai_spans(text: str) -> list[tuple[int, int]]:
    return [m.span() for rx in AI_PATTERNS.values() for m in rx.finditer(text)]


def message_start(line: str) -> int:
    m = COMMIT_RE.match(line)
    if m:
        return m.start("msg")
    return len(CONTINUATION) if line.startswith(CONTINUATION) else 0


def format_minutes(m: int | None) -> str:
    if m is None:
        return "—"
    if m == 0:
        return "0m"
    d, rem = divmod(m, 1440)
    h, mins = divmod(rem, 60)
    return " ".join(f"{v}{unit}" for v, unit in ((d, "d"), (h, "h"), (mins, "m")) if v)


def strip_quotes(value: str) -> str:
    return value.strip().strip(QUOTES).strip()


def github_from_filename(stem: str, emails: list[str]) -> str:
    for email in emails:
        if email and f"-{email}-" in stem:
            return stem.split(f"-{email}-", 1)[1]
    return stem.rsplit("-", 1)[-1]


def parse_text(raw: str, path: Path) -> Submission:
    lines = raw.splitlines()
    commits: list[Commit] = []
    classroom: Commit | None = None
    cutoff_line = len(lines)
    for i, line in enumerate(lines):
        m = COMMIT_RE.match(line)
        if m:
            commit = Commit(datetime.strptime(m["time"], TIME_FORMAT),
                            strip_quotes(m["email"]), strip_quotes(m["name"]), m["msg"].strip())
            if commit.message.startswith(CLASSROOM_PREFIX):
                classroom, cutoff_line = commit, i
                break
            commits.append(commit)
        elif commits and line.startswith(CONTINUATION) and line[1:].strip():
            commits[-1].extra_lines.append(line[1:].strip())

    bot_email = GITHUB_ID_PREFIX.sub("", classroom.email) if classroom else ""
    top = commits[0] if commits else None
    email = top.email if top else bot_email
    github = github_from_filename(path.stem, [email, bot_email])
    name = top.name if top else github
    return Submission(path, raw, commits, cutoff_line, name, email, github)


def load_folder(folder: Path) -> list[Submission]:
    return [parse_text(p.read_text(encoding="utf-8", errors="replace"), p)
            for p in sorted(Path(folder).glob("*.txt"))]

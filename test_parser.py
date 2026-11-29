import unittest
from pathlib import Path

from commit_parser import find_ai_mentions, format_minutes, load_folder, parse_text

SAMPLE = Path(__file__).parent / "sample-data" / "ps4b"
EXAMPLE = SAMPLE / "ps4b-emaillocalpart-githubusername.txt"

TAIL = """* e8ea3e4:2026-11-15 23:02:37 -0500:jdoe:jdoe-gh:[Classroom 50] Open Feedback PR (gh student accept)
|
| [skip ci]
* be01061:2026-11-15 23:02:33 -0500:jdoe:jdoe-gh:Initial commit
"""


def make(*time_message_newest_first: tuple[str, str]) -> str:
    lines = [f"* abc{i:04x}:{t}:jdoe:Jane Doe:{m}\n| "
             for i, (t, m) in enumerate(time_message_newest_first)]
    return "\n".join(lines) + ("\n" if lines else "") + TAIL


def sub(raw: str):
    return parse_text(raw, Path("ps4b-jdoe-jdoe-gh.txt"))


class ExampleFile(unittest.TestCase):
    def test_example(self):
        s = next(x for x in load_folder(SAMPLE) if x.path == EXAMPLE)
        self.assertEqual(s.count, 1)
        self.assertEqual(s.minutes, 0)
        self.assertEqual(format_minutes(s.minutes), "0m")
        self.assertEqual(s.tier, "red")
        self.assertEqual(s.name, "Firstname Lastname")
        self.assertEqual(s.github, "githubusername")
        self.assertEqual(s.email, "email-local-part")
        self.assertEqual(s.cutoff_line, 2)
        self.assertEqual(s.ai_tags, [])


class Counting(unittest.TestCase):
    def test_multi_day(self):
        s = sub(make(("2026-11-18 13:45:35 -0500", "c"),
                     ("2026-11-17 10:00:00 -0500", "b"),
                     ("2026-11-16 09:30:35 -0500", "a")))
        self.assertEqual(s.count, 3)
        self.assertEqual(format_minutes(s.minutes), "2d 4h 15m")
        self.assertEqual(s.tier, "")

    def test_zero_commits(self):
        s = sub(TAIL)
        self.assertEqual(s.count, 0)
        self.assertIsNone(s.minutes)
        self.assertEqual(format_minutes(None), "—")
        self.assertEqual(s.tier, "red")
        self.assertEqual(s.name, "jdoe-gh")

    def test_timezones(self):
        s = sub(make(("2026-11-18 10:00:00 -0800", "c"), ("2026-11-18 09:00:00 -0500", "b"),
                     ("2026-11-17 12:00:00 -0500", "a")))
        self.assertEqual(s.timezones, [("-0500", "EST / CDT", 2), ("-0800", "PST / AKDT", 1)])

    def test_colon_in_message(self):
        s = sub(make(("2026-11-18 13:45:35 -0500", "fix: handle a:b case")))
        self.assertEqual(s.commits[0].message, "fix: handle a:b case")

    def test_timezone_aware(self):
        s = sub(make(("2026-11-18 10:00:00 -0800", "b"),
                     ("2026-11-18 12:00:00 -0500", "a")))
        self.assertEqual(s.minutes, 60)



PREFIXES = ["7+", "4821+", "109900009+", "52617384+", "123456789012+"]


def bot_prefixed(prefix: str) -> str:
    return TAIL.replace(":jdoe:jdoe-gh:", f":{prefix}jdoe:jdoe-gh:")


class Identity(unittest.TestCase):
    def test_from_top_commit_not_bot(self):
        for prefix in PREFIXES:
            with self.subTest(prefix=prefix):
                raw = ("* abc:2026-11-18 13:45:35 -0500:jdoe2:Jane Q Doe:latest\n"
                       "* abd:2026-11-17 13:45:35 -0500:jdoe:Jane Doe:older\n"
                       + bot_prefixed(prefix))
                s = sub(raw)
                self.assertEqual((s.email, s.name, s.github), ("jdoe2", "Jane Q Doe", "jdoe-gh"))

    def test_zero_commits_strips_any_numeric_prefix(self):
        for prefix in PREFIXES:
            with self.subTest(prefix=prefix):
                s = sub(bot_prefixed(prefix))
                self.assertEqual((s.email, s.name), ("jdoe", "jdoe-gh"))


class GithubFromFilename(unittest.TestCase):
    def test_bot_name_field_is_ignored(self):
        raw = ("* abc:2026-11-18 13:45:35 -0500:yl30fy:Yan Li:work\n"
               "* e8e:2026-11-07 11:24:19 -0500:yl30fy:13:[Classroom 50] Open Feedback PR\n"
               "* 88d:2026-11-07 11:24:15 -0500:yl30fy:13:Initial commit\n")
        s = parse_text(raw, Path("ps4b-yl30fy-yanli-dev.txt"))
        self.assertEqual((s.github, s.email, s.name), ("yanli-dev", "yl30fy", "Yan Li"))

    def test_stray_quote_in_email(self):
        raw = ("* 7e19fe1:2026-11-19 11:53:20 -0500:“yl30fy:yl30fy:Added code for serialize_file\n"
               "* 88d:2026-11-07 11:24:15 -0500:yl30fy:13:[Classroom 50] Open Feedback PR\n")
        s = parse_text(raw, Path("ps4b-yl30fy-yanli-dev.txt"))
        self.assertEqual((s.email, s.github, s.name), ("yl30fy", "yanli-dev", "yl30fy"))

    def test_hyphenated_parts_and_fallback(self):
        from commit_parser import github_from_filename as g
        self.assertEqual(g("ps4b-email-local-part-gh-user", ["email-local-part"]), "gh-user")
        self.assertEqual(g("ps4b-other-ghuser", ["nomatch"]), "ghuser")


class Tiers(unittest.TestCase):
    def tier_for(self, minutes: int) -> str:
        h, m = divmod(minutes, 60)
        return sub(make((f"2026-11-18 {10 + h:02d}:{m:02d}:00 -0500", "b"),
                        ("2026-11-18 10:00:00 -0500", "a"))).tier

    def test_boundaries(self):
        cases = {0: "red", 30: "red", 31: "orange", 60: "orange", 61: "yellow",
                 90: "yellow", 91: "", 300: ""}
        for minutes, expected in cases.items():
            with self.subTest(minutes=minutes):
                self.assertEqual(self.tier_for(minutes), expected)

    def test_seconds_are_floored(self):
        s = sub(make(("2026-11-18 10:30:59 -0500", "b"), ("2026-11-18 10:00:00 -0500", "a")))
        self.assertEqual((s.minutes, s.tier), (30, "red"))


class AiTags(unittest.TestCase):
    def test_matches(self):
        cases = {
            "asked Chat-GPT": ["ChatGPT"], "chat gpt helped": ["ChatGPT"],
            "CHATGPT": ["ChatGPT"], "used gpt-4o": ["ChatGPT"],
            "CLAUDE said": ["Claude"], "via Anthropic": ["Claude"],
            "Gemini 2 fix": ["Gemini"], "co-pilot autocomplete": ["Copilot"],
            "GitHub Copilot": ["Copilot"], "open ai docs": ["OpenAI"],
            "Deep_Seek": ["DeepSeek"], "llama3": ["Llama"],
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(find_ai_mentions(text), expected)

    def test_non_matches(self):
        for text in ["claudette", "pilot light", "bardic", "deserialize_float", "openair", "Initial commit"]:
            with self.subTest(text=text):
                self.assertEqual(find_ai_mentions(text), [])

    def test_continuation_lines_scanned_and_bot_excluded(self):
        raw = ("* abc:2026-11-18 13:45:35 -0500:j:Jane:fix bug\n| \n| thanks claude\n" + TAIL)
        self.assertEqual(sub(raw).ai_tags, ["Claude"])


if __name__ == "__main__":
    unittest.main()

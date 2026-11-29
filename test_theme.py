"""WCAG 2.2 AA contrast checks for the app palette (no window is opened)."""
import unittest

import app as A


def luminance(hex_color: str) -> float:
    def ch(v: int) -> float:
        c = v / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def ratio(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


TEXT_PAIRS = [  # (fg, bg) — every text color on every surface it appears on: need 4.5:1
    *[(fg, bg) for fg in (A.TEXT, A.TEXT_2, A.TEXT_3) for bg in (A.BG, A.PANEL, A.RAISED)],
    *[(fg, bg) for fg in (A.TEXT, A.TEXT_2) for bg in A.TIER_BG.values()],
    (A.TEXT, A.SELECT_BG), (A.TEXT_2, A.SELECT_BG), (A.TEXT, A.HIGHLIGHT_BG),
    *[(A.TIER_FG[t], bg) for t in ("red", "orange", "yellow") for bg in (A.BG, A.PANEL)],
    *[(A.TIER_FG[t], A.TIER_BG[t]) for t in ("red", "orange", "yellow")],
    (A.ACCENT, A.BG),
]
UI_PAIRS = [  # borders / focus rings vs adjacent surface: need 3:1 (WCAG 1.4.11)
    (A.BORDER, A.BG), (A.BORDER, A.PANEL), (A.BORDER, A.RAISED), (A.ACCENT, A.BG),
]


class Contrast(unittest.TestCase):
    def test_text(self):
        for fg, bg in TEXT_PAIRS:
            with self.subTest(fg=fg, bg=bg):
                self.assertGreaterEqual(ratio(fg, bg), 4.5)

    def test_ui_components(self):
        for fg, bg in UI_PAIRS:
            with self.subTest(fg=fg, bg=bg):
                self.assertGreaterEqual(ratio(fg, bg), 3.0)



if __name__ == "__main__":
    unittest.main()

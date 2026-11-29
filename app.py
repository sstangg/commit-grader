"""Commit Grader — local Tkinter app for reviewing student commit logs.

Run:  python3 app.py [folder]
Everything runs locally; no network access.
"""
import sys
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import filedialog

from commit_parser import COMMIT_RE, Submission, ai_spans, format_minutes, load_folder

# ---- dark palette; contrast ratios checked in test_theme.py (WCAG 2.2 AA) ----
BG = "#161616"        # page / table / viewer
PANEL = "#202020"     # stats panel
RAISED = "#2B2B2B"    # button, badge
BORDER = "#7A7A7A"    # control + container borders, resize bar (>= 3:1)
TEXT = "#F0F0F0"      # primary
TEXT_2 = "#C8C8C8"    # secondary
TEXT_3 = "#A6A6A6"    # tertiary (still >= 4.5:1)
ACCENT = "#7DB8FF"
SELECT_BG = "#1F3A5C"
TIER_BG = {"red": "#4A1F1F", "orange": "#472C12", "yellow": "#3D3510", "": BG}
TIER_FG = {"red": "#FF8A8A", "orange": "#FFB070", "yellow": "#F2D35B", "": TEXT}
TIER_GLYPH = {"red": "◆", "orange": "▲", "yellow": "●", "": ""}  # shape, not just color
HIGHLIGHT_BG = "#6B5A12"

# (key, heading, width px)
COLUMNS = [("n", "Commits", 100), ("d", "Duration", 150), ("name", "Name", 300),
           ("email", "Email", 200), ("gh", "GitHub", 200)]
MARK_W = 20
SORT_KEYS = {
    "n": lambda s: s.count,
    "d": lambda s: -1 if s.minutes is None else s.minutes,
    "name": lambda s: s.name.lower(),
    "email": lambda s: s.email.lower(),
    "gh": lambda s: s.github.lower(),
}


def bordered(parent, bg=BG) -> tk.Frame:
    return tk.Frame(parent, bg=bg, highlightthickness=1, highlightbackground=BORDER,
                    highlightcolor=BORDER)


def label(parent, text="", fg=TEXT, bg=BG, font=None, **kw) -> tk.Label:
    return tk.Label(parent, text=text, fg=fg, bg=bg, font=font, anchor="w", **kw)


def scrolled_text(parent, **kw) -> tk.Text:
    frame = tk.Frame(parent, bg=BG)
    frame.pack(fill="both", expand=True)
    t = tk.Text(frame, bg=BG, bd=0, highlightthickness=0, selectbackground=SELECT_BG,
                selectforeground=TEXT, insertbackground=TEXT, **kw)
    sb = tk.Scrollbar(frame, command=t.yview)
    t.configure(yscrollcommand=sb.set)
    sb.pack(side="right", fill="y")
    t.pack(side="left", fill="both", expand=True)
    return t


class App:
    def __init__(self, root: tk.Tk, folder: Path | None):
        self.root = root
        self.subs: list[Submission] = []
        self.visible: list[Submission] = []
        self.selected: Submission | None = None
        self.sort_key, self.sort_asc = "d", True
        self._pending = None  # debounced search redraw

        base = tkfont.nametofont("TkDefaultFont").actual()["family"]
        self.f_primary = tkfont.Font(family=base, size=17, weight="bold")
        self.f_body = tkfont.Font(family=base, size=15)
        self.f_small = tkfont.Font(family=base, size=13)
        self.f_head = tkfont.Font(family=base, size=13, weight="bold")
        self.f_big = tkfont.Font(family=base, size=28, weight="bold")
        self.f_mono = tkfont.Font(family="Menlo", size=14)

        root.title("Commit Grader")
        root.geometry("1120x920")
        root.minsize(760, 560)
        root.configure(bg=BG)
        try:  # dark title bar on macOS
            root.tk.call("::tk::unsupported::MacWindowStyle", "appearance", root, "darkaqua")
        except tk.TclError:
            pass
        self._build()
        root.bind("<Up>", lambda e: self._move(-1))
        root.bind("<Down>", lambda e: self._move(1))
        root.bind("<Command-o>", lambda e: self.choose_folder())
        root.bind("<Command-f>", lambda e: self.search.focus_set())
        if folder:
            self.open_folder(folder)
        else:
            self.render_table()
            self.render_detail()

    # ---------- layout ----------
    def _build(self):
        top = tk.Frame(self.root, bg=BG, padx=16, pady=12)
        top.pack(fill="x")
        btn = label(top, "Open folder…", bg=RAISED, font=self.f_body, padx=12, pady=5,
                    cursor="hand2", takefocus=1, highlightthickness=2,
                    highlightbackground=BORDER, highlightcolor=ACCENT)
        btn.pack(side="left")
        for ev in ("<Button-1>", "<Return>", "<space>"):
            btn.bind(ev, lambda e: self.choose_folder())
        self.path_lbl = label(top, "No folder open", fg=TEXT_3, font=self.f_small)
        self.path_lbl.pack(side="left", padx=12)
        legend = tk.Frame(top, bg=BG)
        legend.pack(side="right")
        label(legend, "Duration", fg=TEXT_3, font=self.f_small).pack(side="left")
        for tier, text in (("red", "≤ 30m"), ("orange", "≤ 1h"), ("yellow", "≤ 1h 30m")):
            label(legend, TIER_GLYPH[tier], fg=TIER_FG[tier], font=self.f_small).pack(side="left", padx=(12, 3))
            label(legend, text, fg=TEXT_2, font=self.f_small).pack(side="left")

        sbar = tk.Frame(self.root, bg=BG, padx=16)
        sbar.pack(fill="x")
        self.query = tk.StringVar()
        self.query.trace_add("write", lambda *a: self._on_query())
        self.search = tk.Entry(sbar, textvariable=self.query, font=self.f_body, bg=BG, fg=TEXT,
                               insertbackground=TEXT, relief="flat", bd=0,
                               selectbackground=SELECT_BG, selectforeground=TEXT,
                               highlightthickness=2, highlightcolor=ACCENT,
                               highlightbackground=BORDER)
        self.search.pack(fill="x", ipady=7, ipadx=8)
        self.hint = label(sbar, "Search name, email, or GitHub  (⌘F)", fg=TEXT_3, font=self.f_body)
        self.hint.bind("<Button-1>", lambda e: self.search.focus_set())
        self._toggle_hint()

        # Resizable split: drag the gray bar between the table and the commit log.
        panes = tk.PanedWindow(self.root, orient="vertical", bg=BORDER, bd=0, sashwidth=6,
                               sashcursor="sb_v_double_arrow", opaqueresize=True)
        panes.pack(fill="both", expand=True, padx=16, pady=12)

        tbl = bordered(panes)
        tabs = [MARK_W + sum(w for _, _, w in COLUMNS[:i]) for i in range(len(COLUMNS))]
        common = dict(wrap="none", cursor="arrow", tabs=tuple(tabs), padx=10)
        self.header = tk.Text(tbl, height=1, font=self.f_head, bg=BG, fg=TEXT_2, bd=0,
                              highlightthickness=0, pady=8, **common)
        self.header.pack(fill="x")
        for key, _, _ in COLUMNS:
            self.header.tag_bind(f"h_{key}", "<Button-1>", lambda e, k=key: self.sort_by(k))
        self.render_header()
        tk.Frame(tbl, bg=BORDER, height=1).pack(fill="x")
        self.table = scrolled_text(tbl, font=self.f_body, fg=TEXT_2, spacing1=7, spacing3=7, **common)
        self.table.bind("<Button-1>", self._on_table_click)
        for tier in TIER_BG:
            self.table.tag_configure(f"tier_{tier}", background=TIER_BG[tier])
            self.table.tag_configure(f"glyph_{tier}", foreground=TIER_FG[tier], font=self.f_small)
        self.table.tag_configure("selrow", background=SELECT_BG)
        self.table.tag_configure("primary", font=self.f_primary, foreground=TEXT)
        self.table.tag_configure("badge", font=self.f_small, foreground=TEXT, background=RAISED)
        self.table.tag_configure("mark", foreground=ACCENT, font=self.f_primary)
        panes.add(tbl, minsize=120, height=230, stretch="never")

        det = bordered(panes, bg=PANEL)
        stats = tk.Frame(det, bg=PANEL, padx=16, pady=10)
        stats.pack(fill="x")
        self.stat_vals = {}
        for key, text in (("n", "Commits"), ("d", "Duration")):
            box = tk.Frame(stats, bg=PANEL)
            box.pack(side="left", padx=(0, 32), anchor="n")
            label(box, text, fg=TEXT_3, bg=PANEL, font=self.f_small).pack(anchor="w")
            self.stat_vals[key] = label(box, "—", bg=PANEL, font=self.f_big)
            self.stat_vals[key].pack(anchor="w")
        who = tk.Frame(stats, bg=PANEL)
        who.pack(side="left", anchor="n", pady=(2, 0), fill="x", expand=True)
        self.who = {k: label(who, fg=fg, bg=PANEL, font=f) for k, fg, f in (
            ("name", TEXT, self.f_body),
            ("ai", TEXT, self.f_small))}
        for lbl in self.who.values():
            lbl.pack(anchor="w")
        # Two label/value grids side by side: identity, then times (dates in
        # monospace so they line up).
        grids = tk.Frame(who, bg=PANEL)
        grids.pack(anchor="w", pady=(4, 0))
        self.f_mono_small = tkfont.Font(family="Menlo", size=13)
        for col, keys in enumerate((("Email", "GitHub", "File"), ("First", "Last", "Timezones"))):
            g = tk.Frame(grids, bg=PANEL)
            g.grid(row=0, column=col, sticky="nw", padx=(0, 40))
            for r, key in enumerate(keys):
                label(g, key, fg=TEXT_3, bg=PANEL, font=self.f_small).grid(row=r, column=0, sticky="w", padx=(0, 10))
                font = self.f_mono_small if key in ("First", "Last") else self.f_small
                self.who[key] = label(g, fg=TEXT_2, bg=PANEL, font=font)
                self.who[key].grid(row=r, column=1, sticky="w")
        grip = label(stats, "⇕", fg=TEXT_2, bg=PANEL, font=self.f_body, cursor="sb_v_double_arrow")
        grip.pack(side="right", anchor="n")
        grip.bind("<B1-Motion>", lambda e: panes.sash_place(0, 0, max(120, e.y_root - panes.winfo_rooty())))

        tk.Frame(det, bg=BORDER, height=1).pack(fill="x")
        self.viewer = scrolled_text(det, font=self.f_mono, fg=TEXT, wrap="word",
                                    padx=16, pady=12, spacing1=3)
        self.viewer.tag_configure("meta", foreground=TEXT_3)
        self.viewer.tag_configure("ai", background=HIGHLIGHT_BG, foreground=TEXT)
        self.viewer.tag_configure("note", foreground=TEXT_3, font=self.f_small)
        panes.add(det, minsize=260, stretch="always")

    def _on_query(self):
        # Debounce: redraw once typing pauses, not on every keystroke.
        self._toggle_hint()
        if self._pending:
            self.root.after_cancel(self._pending)
        self._pending = self.root.after(120, self.render_table)

    def _toggle_hint(self):
        if self.query.get():
            self.hint.place_forget()
        else:
            self.hint.place(in_=self.search, x=10, rely=0.5, anchor="w")

    # ---------- data ----------
    def choose_folder(self):
        d = filedialog.askdirectory(title="Choose an assignment folder")
        if d:
            self.open_folder(Path(d))

    def open_folder(self, folder: Path):
        folder = Path(folder).expanduser()
        self.subs = load_folder(folder)
        self.path_lbl.configure(text=f"{folder}  ·  {len(self.subs)} files")
        self.selected = None
        self.render_table()
        if self.visible:
            self.select(self.visible[0])
        else:
            self.render_detail()

    # ---------- table ----------
    def _fit(self, text: str, width: int, font: tkfont.Font) -> str:
        if font.measure(text) <= width:
            return text
        while text and font.measure(text + "…") > width:
            text = text[:-1]
        return text + "…"

    def render_header(self):
        h = self.header
        h.configure(state="normal")
        h.delete("1.0", "end")
        for key, text, _ in COLUMNS:
            active = key == self.sort_key
            tag = f"h_{key}"
            h.insert("end", "\t")
            h.insert("end", text + ((" ↑" if self.sort_asc else " ↓") if active else ""), (tag,))
            h.tag_configure(tag, foreground=TEXT if active else TEXT_2)
        h.configure(state="disabled")

    def sort_by(self, key: str):
        self.sort_asc = not self.sort_asc if key == self.sort_key else True
        self.sort_key = key
        self.render_header()
        self.render_table()

    def render_table(self):
        self._pending = None
        q = self.query.get().strip().lower()
        self.visible = sorted((s for s in self.subs if q in s.search_text),
                              key=SORT_KEYS[self.sort_key], reverse=not self.sort_asc)
        width = {k: w - 16 for k, _, w in COLUMNS}

        t = self.table
        scroll = t.yview()[0]  # keep scroll position across the redraw
        t.configure(state="normal")
        t.delete("1.0", "end")
        if not self.visible:
            t.insert("end", "\tOpen an assignment folder to see student commits  (⌘O)"
                     if not self.subs else "\tNo student matches that search.")
        for s in self.visible:
            start = t.index("end-1c")
            badge = " ✦ AI " if s.ai_tags else ""
            name_w = width["name"] - (self.f_small.measure("  " + badge) if badge else 0)
            t.insert("end", "▍" if s is self.selected else " ", ("mark",),
                     "\t" + str(s.count), ("primary",),
                     "\t" + format_minutes(s.minutes), ("primary",),
                     "  " + TIER_GLYPH[s.tier], (f"glyph_{s.tier}",),
                     "\t" + self._fit(s.name, name_w, self.f_body), (),
                     "  " if badge else "", (), badge, ("badge",),
                     "\t" + self._fit(s.email, width["email"], self.f_body)
                     + "\t" + self._fit(s.github, width["gh"], self.f_body) + "\n", ())
            t.tag_add("selrow" if s is self.selected and not s.tier else f"tier_{s.tier}",
                      start, "end-1c")
        t.configure(state="disabled")
        t.yview_moveto(scroll)

    def _on_table_click(self, event):
        line = int(self.table.index(f"@{event.x},{event.y}").split(".")[0])
        if 1 <= line <= len(self.visible):
            self.select(self.visible[line - 1])
        return "break"

    def _move(self, delta: int):
        if self.root.focus_get() is self.search or not self.visible:
            return
        i = self.visible.index(self.selected) if self.selected in self.visible else -1
        i = max(0, min(len(self.visible) - 1, i + delta))
        self.select(self.visible[i])
        self.table.see(f"{i + 1}.0")

    def select(self, s: Submission):
        """Restyle only the old and new rows instead of redrawing the table."""
        old, self.selected = self.selected, s
        t = self.table
        t.configure(state="normal")
        for row, on in ((old, False), (s, True)):
            if row not in self.visible:
                continue
            line = self.visible.index(row) + 1
            t.delete(f"{line}.0")
            t.insert(f"{line}.0", "▍" if on else " ", ("mark",))
            if not row.tier:
                t.tag_remove("selrow", f"{line}.0", f"{line}.end+1c")
                if on:
                    t.tag_add("selrow", f"{line}.0", f"{line}.end+1c")
        t.configure(state="disabled")
        self.render_detail()

    # ---------- detail ----------
    def render_detail(self):
        s = self.selected
        v = self.viewer
        v.configure(state="normal")
        v.delete("1.0", "end")
        if s is None:
            for lbl in [*self.stat_vals.values(), *self.who.values()]:
                lbl.configure(text="")
            v.insert("end", "Select a student to see their full commit file.", ("note",))
            v.configure(state="disabled")
            return

        fmt = lambda d: d.strftime("%Y-%m-%d %H:%M %z") if d else "—"
        self.stat_vals["n"].configure(text=str(s.count))
        self.stat_vals["d"].configure(text=f"{format_minutes(s.minutes)}  {TIER_GLYPH[s.tier]}",
                                      fg=TIER_FG[s.tier])
        self.who["name"].configure(text=s.name)
        self.who["Email"].configure(text=s.email)
        self.who["GitHub"].configure(text=s.github)
        self.who["File"].configure(text=s.path.name)
        self.who["ai"].configure(text=f"✦ Mentions {', '.join(s.ai_tags)}" if s.ai_tags else "")
        self.who["First"].configure(text=fmt(s.first))
        self.who["Last"].configure(text=fmt(s.last))
        self.who["Timezones"].configure(text="   ·   ".join(
            f"{off} {name} ({n})" for off, name, n in s.timezones) or "—")

        # Commit message text is primary; everything else (hash, time, email, name,
        # "|" gutters, and the excluded Classroom/Initial lines) is gray.
        lines = s.raw.splitlines()
        for i, line in enumerate(lines, start=1):
            v.insert("end", line + "\n")
            if i - 1 >= s.cutoff_line:
                v.tag_add("meta", f"{i}.0", f"{i}.end")
                continue
            m = COMMIT_RE.match(line)
            msg_start = m.start("msg") if m else (1 if line.startswith("|") else 0)
            v.tag_add("meta", f"{i}.0", f"{i}.{msg_start}")
            for a, b in ai_spans(line[msg_start:]):
                v.tag_add("ai", f"{i}.{msg_start + a}", f"{i}.{msg_start + b}")
        if s.cutoff_line < len(lines):
            v.insert("end", "\nExcluded from counts: the [Classroom 50] commit and everything below it.",
                     ("note",))
        v.configure(state="disabled")


def main():
    root = tk.Tk()
    App(root, Path(sys.argv[1]) if len(sys.argv) > 1 else None)
    root.mainloop()


if __name__ == "__main__":
    main()

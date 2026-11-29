"""Commit Grader desktop UI. Run: python3 app.py [folder]. See README.md."""
import sys
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import filedialog

from commit_parser import TIERS, Submission, ai_spans, format_minutes, load_folder, message_start

BG = "#161616"
PANEL = "#202020"
RAISED = "#2B2B2B"
BORDER = "#7A7A7A"
TEXT = "#F0F0F0"
TEXT_2 = "#C8C8C8"
TEXT_3 = "#A6A6A6"
ACCENT = "#7DB8FF"
SELECT_BG = "#1F3A5C"
HIGHLIGHT_BG = "#6B5A12"
TIER_BG = {"red": "#4A1F1F", "orange": "#472C12", "yellow": "#3D3510", "": BG}
TIER_FG = {"red": "#FF8A8A", "orange": "#FFB070", "yellow": "#F2D35B", "": TEXT}
TIER_GLYPH = {"red": "◆", "orange": "▲", "yellow": "●", "": ""}

DATE_FORMAT = "%Y-%m-%d %H:%M %z"
SEARCH_DEBOUNCE_MS = 120
MIN_TABLE_HEIGHT = 120
SELECTED_MARK, UNSELECTED_MARK = "▍", " "
AI_BADGE = " ✦ AI "

COLUMNS = [("n", "Commits", 100), ("d", "Duration", 150), ("name", "Name", 300),
           ("email", "Email", 200), ("gh", "GitHub", 200)]
MARK_W = 20
CELL_PAD = 16
SORT_KEYS = {
    "n": lambda s: s.count,
    "d": lambda s: -1 if s.minutes is None else s.minutes,
    "name": lambda s: s.name.lower(),
    "email": lambda s: s.email.lower(),
    "gh": lambda s: s.github.lower(),
}
IDENTITY_FIELDS = ("Email", "GitHub", "File")
TIME_FIELDS = ("First", "Last", "Timezones")
MONO_FIELDS = ("First", "Last")


def bordered(parent, bg=BG) -> tk.Frame:
    return tk.Frame(parent, bg=bg, highlightthickness=1, highlightbackground=BORDER,
                    highlightcolor=BORDER)


def label(parent, text="", fg=TEXT, bg=BG, font=None, **kw) -> tk.Label:
    return tk.Label(parent, text=text, fg=fg, bg=bg, font=font, anchor="w", **kw)


def scrolled_text(parent, **kw) -> tk.Text:
    frame = tk.Frame(parent, bg=BG)
    frame.pack(fill="both", expand=True)
    text = tk.Text(frame, bg=BG, bd=0, highlightthickness=0, selectbackground=SELECT_BG,
                   selectforeground=TEXT, insertbackground=TEXT, **kw)
    bar = tk.Scrollbar(frame, command=text.yview)

    def update_bar(first, last):
        bar.set(first, last)
        if float(first) <= 0 and float(last) >= 1:
            bar.pack_forget()
        elif not bar.winfo_ismapped():
            bar.pack(side="right", fill="y", before=text)

    text.configure(yscrollcommand=update_bar)
    text.pack(side="left", fill="both", expand=True)
    return text


def fit(text: str, width: int, font: tkfont.Font) -> str:
    if font.measure(text) <= width:
        return text
    while text and font.measure(text + "…") > width:
        text = text[:-1]
    return text + "…"


def format_date(d) -> str:
    return d.strftime(DATE_FORMAT) if d else "—"


class App:
    def __init__(self, root: tk.Tk, folder: Path | None):
        self.root = root
        self.subs: list[Submission] = []
        self.visible: list[Submission] = []
        self.selected: Submission | None = None
        self.sort_key, self.sort_asc = "d", True
        self._pending_search = None

        family = tkfont.nametofont("TkDefaultFont").actual()["family"]
        self.f_primary = tkfont.Font(family=family, size=17, weight="bold")
        self.f_body = tkfont.Font(family=family, size=15)
        self.f_small = tkfont.Font(family=family, size=13)
        self.f_head = tkfont.Font(family=family, size=13, weight="bold")
        self.f_big = tkfont.Font(family=family, size=28, weight="bold")
        self.f_mono = tkfont.Font(family="Menlo", size=14)
        self.f_mono_small = tkfont.Font(family="Menlo", size=13)

        root.title("Commit Grader")
        root.geometry("1120x920")
        root.minsize(760, 560)
        root.configure(bg=BG)
        try:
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

    def _build(self):
        self._build_toolbar()
        self._build_search()
        self._panes = panes = tk.PanedWindow(self.root, orient="vertical", bg=BORDER, bd=0,
                                             sashwidth=6, sashcursor="sb_v_double_arrow",
                                             opaqueresize=True)
        panes.pack(fill="both", expand=True, padx=16, pady=12)
        panes.add(self._build_table(panes), minsize=MIN_TABLE_HEIGHT, height=230, stretch="never")
        panes.add(self._build_detail(panes), minsize=260, stretch="always")

    def _build_toolbar(self):
        top = tk.Frame(self.root, bg=BG, padx=16, pady=12)
        top.pack(fill="x")
        button = label(top, "Open folder…", bg=RAISED, font=self.f_body, padx=12, pady=5,
                       cursor="hand2", takefocus=1, highlightthickness=2,
                       highlightbackground=BORDER, highlightcolor=ACCENT)
        button.pack(side="left")
        for event in ("<Button-1>", "<Return>", "<space>"):
            button.bind(event, lambda e: self.choose_folder())
        self.path_lbl = label(top, "No folder open", fg=TEXT_3, font=self.f_small)
        self.path_lbl.pack(side="left", padx=12)
        legend = tk.Frame(top, bg=BG)
        legend.pack(side="right")
        label(legend, "Duration", fg=TEXT_3, font=self.f_small).pack(side="left")
        for limit, tier in TIERS:
            label(legend, TIER_GLYPH[tier], fg=TIER_FG[tier], font=self.f_small).pack(side="left", padx=(12, 3))
            label(legend, f"≤ {format_minutes(limit)}", fg=TEXT_2, font=self.f_small).pack(side="left")

    def _build_search(self):
        bar = tk.Frame(self.root, bg=BG, padx=16)
        bar.pack(fill="x")
        self.query = tk.StringVar()
        self.query.trace_add("write", lambda *a: self._on_query())
        self.search = tk.Entry(bar, textvariable=self.query, font=self.f_body, bg=BG, fg=TEXT,
                               insertbackground=TEXT, relief="flat", bd=0,
                               selectbackground=SELECT_BG, selectforeground=TEXT,
                               highlightthickness=2, highlightcolor=ACCENT,
                               highlightbackground=BORDER)
        self.search.pack(fill="x", ipady=7, ipadx=8)
        self.hint = label(bar, "Search name, email, or GitHub  (⌘F)", fg=TEXT_3, font=self.f_body)
        self.hint.bind("<Button-1>", lambda e: self.search.focus_set())
        self._toggle_hint()

    def _build_table(self, parent) -> tk.Frame:
        frame = bordered(parent)
        tabs = tuple(MARK_W + sum(w for _, _, w in COLUMNS[:i]) for i in range(len(COLUMNS)))
        common = dict(wrap="none", cursor="arrow", tabs=tabs, padx=10)
        self.header = tk.Text(frame, height=1, font=self.f_head, bg=BG, fg=TEXT_2, bd=0,
                              highlightthickness=0, pady=8, **common)
        self.header.pack(fill="x")
        for key, _, _ in COLUMNS:
            self.header.tag_bind(f"h_{key}", "<Button-1>", lambda e, k=key: self.sort_by(k))
        self.render_header()
        tk.Frame(frame, bg=BORDER, height=1).pack(fill="x")
        self.table = scrolled_text(frame, font=self.f_body, fg=TEXT_2, spacing1=7, spacing3=7, **common)
        self.table.bind("<Button-1>", self._on_table_click)
        for tier in TIER_BG:
            self.table.tag_configure(f"tier_{tier}", background=TIER_BG[tier])
            self.table.tag_configure(f"glyph_{tier}", foreground=TIER_FG[tier], font=self.f_small)
        self.table.tag_configure("selrow", background=SELECT_BG)
        self.table.tag_configure("primary", font=self.f_primary, foreground=TEXT)
        self.table.tag_configure("badge", font=self.f_small, foreground=TEXT, background=RAISED)
        self.table.tag_configure("mark", foreground=ACCENT, font=self.f_primary)
        return frame

    def _build_detail(self, parent) -> tk.Frame:
        frame = bordered(parent, bg=PANEL)
        stats = tk.Frame(frame, bg=PANEL, padx=16, pady=10)
        stats.pack(fill="x")
        self.fields: dict[str, tk.Label] = {}
        for key in ("Commits", "Duration"):
            box = tk.Frame(stats, bg=PANEL)
            box.pack(side="left", padx=(0, 32), anchor="n")
            label(box, key, fg=TEXT_3, bg=PANEL, font=self.f_small).pack(anchor="w")
            self.fields[key] = label(box, bg=PANEL, font=self.f_big)
            self.fields[key].pack(anchor="w")

        who = tk.Frame(stats, bg=PANEL)
        who.pack(side="left", anchor="n", pady=(2, 0), fill="x", expand=True)
        for key, fg, font in (("Name", TEXT, self.f_body), ("AI", TEXT, self.f_small)):
            self.fields[key] = label(who, fg=fg, bg=PANEL, font=font)
            self.fields[key].pack(anchor="w")
        grids = tk.Frame(who, bg=PANEL)
        grids.pack(anchor="w", pady=(4, 0))
        for col, keys in enumerate((IDENTITY_FIELDS, TIME_FIELDS)):
            grid = tk.Frame(grids, bg=PANEL)
            grid.grid(row=0, column=col, sticky="nw", padx=(0, 40))
            for row, key in enumerate(keys):
                label(grid, key, fg=TEXT_3, bg=PANEL, font=self.f_small).grid(row=row, column=0, sticky="w", padx=(0, 10))
                font = self.f_mono_small if key in MONO_FIELDS else self.f_small
                self.fields[key] = label(grid, fg=TEXT_2, bg=PANEL, font=font)
                self.fields[key].grid(row=row, column=1, sticky="w")

        grip = label(stats, "⇕", fg=TEXT_2, bg=PANEL, font=self.f_body, cursor="sb_v_double_arrow")
        grip.pack(side="right", anchor="n")
        grip.bind("<B1-Motion>", self._drag_split)

        tk.Frame(frame, bg=BORDER, height=1).pack(fill="x")
        self.viewer = scrolled_text(frame, font=self.f_mono, fg=TEXT, wrap="word",
                                    padx=16, pady=12, spacing1=3)
        self.viewer.tag_configure("meta", foreground=TEXT_3)
        self.viewer.tag_configure("ai", background=HIGHLIGHT_BG, foreground=TEXT)
        self.viewer.tag_configure("note", foreground=TEXT_3, font=self.f_small)
        return frame

    def _drag_split(self, event):
        y = event.y_root - self._panes.winfo_rooty()
        self._panes.sash_place(0, 0, max(MIN_TABLE_HEIGHT, y))

    def _on_query(self):
        self._toggle_hint()
        if self._pending_search:
            self.root.after_cancel(self._pending_search)
        self._pending_search = self.root.after(SEARCH_DEBOUNCE_MS, self.render_table)

    def _toggle_hint(self):
        if self.query.get():
            self.hint.place_forget()
        else:
            self.hint.place(in_=self.search, x=10, rely=0.5, anchor="w")

    def choose_folder(self):
        folder = filedialog.askdirectory(title="Choose an assignment folder")
        if folder:
            self.open_folder(Path(folder))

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

    def render_header(self):
        h = self.header
        h.configure(state="normal")
        h.delete("1.0", "end")
        for key, text, _ in COLUMNS:
            active = key == self.sort_key
            arrow = (" ↑" if self.sort_asc else " ↓") if active else ""
            h.insert("end", "\t", (), text + arrow, (f"h_{key}",))
            h.tag_configure(f"h_{key}", foreground=TEXT if active else TEXT_2)
        h.configure(state="disabled")

    def sort_by(self, key: str):
        self.sort_asc = not self.sort_asc if key == self.sort_key else True
        self.sort_key = key
        self.render_header()
        self.render_table()

    def render_table(self):
        self._pending_search = None
        query = self.query.get().strip().lower()
        self.visible = sorted((s for s in self.subs if query in s.search_text),
                              key=SORT_KEYS[self.sort_key], reverse=not self.sort_asc)
        width = {key: w - CELL_PAD for key, _, w in COLUMNS}

        t = self.table
        scroll = t.yview()[0]
        t.configure(state="normal")
        t.delete("1.0", "end")
        if not self.visible:
            t.insert("end", "\tNo student matches that search." if self.subs
                     else "\tOpen an assignment folder to see student commits  (⌘O)")
        for s in self.visible:
            start = t.index("end-1c")
            badge = AI_BADGE if s.ai_tags else ""
            name_w = width["name"] - (self.f_small.measure("  " + badge) if badge else 0)
            t.insert("end", UNSELECTED_MARK, ("mark",),
                     "\t" + str(s.count), ("primary",),
                     "\t" + format_minutes(s.minutes), ("primary",),
                     "  " + TIER_GLYPH[s.tier], (f"glyph_{s.tier}",),
                     "\t" + fit(s.name, name_w, self.f_body), (),
                     "  " if badge else "", (), badge, ("badge",),
                     "\t" + fit(s.email, width["email"], self.f_body)
                     + "\t" + fit(s.github, width["gh"], self.f_body) + "\n", ())
            t.tag_add(f"tier_{s.tier}", start, "end-1c")
        self._style_row(self.selected, selected=True)
        t.configure(state="disabled")
        t.yview_moveto(scroll)

    def _style_row(self, s: Submission | None, selected: bool):
        if s not in self.visible:
            return
        line = self.visible.index(s) + 1
        t = self.table
        t.delete(f"{line}.0")
        t.insert(f"{line}.0", SELECTED_MARK if selected else UNSELECTED_MARK, ("mark",))
        if not s.tier:
            t.tag_remove("selrow", f"{line}.0", f"{line}.end+1c")
            if selected:
                t.tag_add("selrow", f"{line}.0", f"{line}.end+1c")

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
        previous, self.selected = self.selected, s
        self.table.configure(state="normal")
        self._style_row(previous, selected=False)
        self._style_row(s, selected=True)
        self.table.configure(state="disabled")
        self.render_detail()

    def render_detail(self):
        s = self.selected
        values = dict.fromkeys(self.fields, "") if s is None else {
            "Commits": str(s.count),
            "Duration": f"{format_minutes(s.minutes)}  {TIER_GLYPH[s.tier]}",
            "Name": s.name,
            "AI": f"✦ Mentions {', '.join(s.ai_tags)}" if s.ai_tags else "",
            "Email": s.email,
            "GitHub": s.github,
            "File": s.path.name,
            "First": format_date(s.first),
            "Last": format_date(s.last),
            "Timezones": "   ·   ".join(f"{o} {n} ({c})" for o, n, c in s.timezones) or "—",
        }
        for key, value in values.items():
            self.fields[key].configure(text=value)
        self.fields["Duration"].configure(fg=TIER_FG[s.tier] if s else TEXT)

        v = self.viewer
        v.configure(state="normal")
        v.delete("1.0", "end")
        if s is None:
            v.insert("end", "Select a student to see their full commit file.", ("note",))
        else:
            self._render_log(s)
        v.configure(state="disabled")

    def _render_log(self, s: Submission):
        v = self.viewer
        lines = s.raw.splitlines()
        for i, line in enumerate(lines, start=1):
            v.insert("end", line + "\n")
            if i - 1 >= s.cutoff_line:
                v.tag_add("meta", f"{i}.0", f"{i}.end")
                continue
            start = message_start(line)
            v.tag_add("meta", f"{i}.0", f"{i}.{start}")
            for a, b in ai_spans(line[start:]):
                v.tag_add("ai", f"{i}.{start + a}", f"{i}.{start + b}")
        if s.cutoff_line < len(lines):
            v.insert("end", "\nExcluded from counts: the [Classroom 50] commit and everything below it.",
                     ("note",))


def main():
    root = tk.Tk()
    App(root, Path(sys.argv[1]) if len(sys.argv) > 1 else None)
    root.mainloop()


if __name__ == "__main__":
    main()

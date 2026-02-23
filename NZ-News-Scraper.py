#!/usr/bin/env python3
"""
NZ News Keyword Scraper
- Live tab:       searches NZ Herald, RNZ, The Spinoff, Scoop via RSS
- Historical tab: searches Wayback Machine CDX API for archived NZ news articles

Requirements:
    pip install requests beautifulsoup4
"""

import tkinter as tk
from tkinter import ttk, messagebox
import threading
import webbrowser
import requests
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET
import re
import urllib.parse
from datetime import datetime

# Colour palette
BG          = "#0f0f13"
SURFACE     = "#1a1a24"
CARD_BG     = "#1f1f2e"
CARD_HOVER  = "#2a2a3e"
ACCENT_NZH  = "#e8443a"
ACCENT_RNZ  = "#1a8a4a"
ACCENT_SPN  = "#e8a93a"
ACCENT_SCP  = "#7b5ea7"
ACCENT_HIST = "#4a9eda"
TEXT_PRI    = "#f0eff4"
TEXT_SEC    = "#9896a8"
TEXT_DIM    = "#5e5d6e"
BORDER      = "#2e2e42"
WHITE       = "#ffffff"
WARN        = "#e8a93a"

FONT_TITLE  = ("Georgia", 20, "bold")
FONT_HEAD   = ("Georgia", 13, "bold")
FONT_BODY   = ("Helvetica", 10)
FONT_META   = ("Helvetica", 9)
FONT_LABEL  = ("Helvetica", 11)
FONT_BTN    = ("Helvetica", 11, "bold")
FONT_TAG    = ("Helvetica", 8, "bold")
FONT_SMALL  = ("Helvetica", 8)

# Live RSS sources
SOURCES = {
    "NZ Herald": {
        "feeds": [
            "https://www.nzherald.co.nz/arc/outboundfeeds/rss/curated/78/?outputType=xml&_website=nzh",
            "https://www.nzherald.co.nz/arc/outboundfeeds/rss/section/nz/?outputType=xml&_website=nzh",
            "https://www.nzherald.co.nz/arc/outboundfeeds/rss/section/business/?outputType=xml&_website=nzh",
            "https://www.nzherald.co.nz/arc/outboundfeeds/rss/section/sport/?outputType=xml&_website=nzh",
            "https://www.nzherald.co.nz/arc/outboundfeeds/rss/section/world/?outputType=xml&_website=nzh",
            "https://www.nzherald.co.nz/arc/outboundfeeds/rss/section/entertainment/?outputType=xml&_website=nzh",
            "https://www.nzherald.co.nz/arc/outboundfeeds/rss/section/technology/?outputType=xml&_website=nzh",
            "https://www.nzherald.co.nz/arc/outboundfeeds/rss/section/lifestyle/?outputType=xml&_website=nzh",
            "https://www.nzherald.co.nz/arc/outboundfeeds/rss/section/travel/?outputType=xml&_website=nzh",
            "https://www.nzherald.co.nz/arc/outboundfeeds/rss/topic/rugby/?outputType=xml&_website=nzh",
        ],
        "color": ACCENT_NZH,
        "short": "NZH",
    },
    "RNZ": {
        "feeds": [
            "https://www.rnz.co.nz/rss/national.xml",
            "https://www.rnz.co.nz/rss/political.xml",
            "https://www.rnz.co.nz/rss/business.xml",
            "https://www.rnz.co.nz/rss/world.xml",
            "https://www.rnz.co.nz/rss/sport.xml",
            "https://www.rnz.co.nz/rss/te-ao-maori.xml",
            "https://www.rnz.co.nz/rss/pacific.xml",
        ],
        "color": ACCENT_RNZ,
        "short": "RNZ",
    },
    "The Spinoff": {
        "feeds": ["https://thespinoff.co.nz/feed"],
        "color": ACCENT_SPN,
        "short": "SPINOFF",
    },
    "Scoop": {
        "feeds": [
            "https://www.scoop.co.nz/storyindex/index.rss",
            "https://www.scoop.co.nz/storyindex/feed/1/politics.rss",
            "https://www.scoop.co.nz/storyindex/feed/1/business.rss",
            "https://www.scoop.co.nz/storyindex/feed/1/scitech.rss",
        ],
        "color": ACCENT_SCP,
        "short": "SCOOP",
    },
}

# Historical sites searched via Wayback Machine
HIST_SITES = [
    ("NZ Herald",   "www.nzherald.co.nz",   ACCENT_NZH,  "NZH"),
    ("Stuff",       "www.stuff.co.nz",       ACCENT_SCP,  "STUFF"),
    ("RNZ",         "www.rnz.co.nz",         ACCENT_RNZ,  "RNZ"),
    ("Scoop",       "www.scoop.co.nz",       ACCENT_SPN,  "SCOOP"),
    ("Newstalk ZB", "www.newstalkzb.co.nz",  ACCENT_HIST, "ZB"),
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/rss+xml, application/xml, text/xml, */*",
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def clean_html(raw):
    if not raw:
        return ""
    text = BeautifulSoup(raw, "html.parser").get_text(separator=" ")
    return re.sub(r"\s+", " ", text).strip()


def fetch_rss(url):
    try:
        r = requests.get(url, headers=HEADERS, timeout=12)
        r.raise_for_status()
    except requests.exceptions.HTTPError as e:
        return [], "HTTP {}: {}".format(e.response.status_code, url)
    except Exception as e:
        return [], "Error ({}): {}".format(e, url)

    try:
        root = ET.fromstring(r.content)
    except ET.ParseError:
        return [], "XML parse error: {}".format(url)

    ns = {"content": "http://purl.org/rss/1.0/modules/content/",
          "atom":    "http://www.w3.org/2005/Atom"}

    items = root.findall(".//item") or root.findall(".//atom:entry", ns)
    if not items:
        return [], "No items: {}".format(url)

    articles = []
    for item in items:
        def t(tag, _i=item):
            el = _i.find(tag)
            return (el.text or "").strip() if el is not None else ""

        title   = clean_html(t("title"))
        link    = t("link") or t("guid")
        desc    = clean_html(t("description")) or clean_html(t("summary"))
        pubdate = t("pubDate") or t("published") or t("updated")

        cel = item.find("content:encoded", ns)
        if cel is not None and cel.text:
            longer = clean_html(cel.text)
            if len(longer) > len(desc):
                desc = longer

        if title and link:
            snippet = desc[:200] + ("..." if len(desc) > 200 else "")
            articles.append({
                "title":   title,
                "link":    link,
                "snippet": snippet,
                "date":    pubdate,
            })
    return articles, None


def search_live(keywords, log_cb=None):
    kw_lower = [k.lower() for k in keywords if k.strip()]
    results, debug = [], []

    for source_name, meta in SOURCES.items():
        seen, total = set(), 0
        for feed_url in meta["feeds"]:
            if log_cb:
                log_cb("Fetching {}...".format(source_name))
            arts, err = fetch_rss(feed_url)
            if err:
                debug.append("WARN  {}".format(err))
                continue
            debug.append("OK    {} - {} items".format(source_name, len(arts)))
            total += len(arts)
            for art in arts:
                if art["link"] in seen:
                    continue
                seen.add(art["link"])
                if any(kw in (art["title"] + " " + art["snippet"]).lower() for kw in kw_lower):
                    results.append(dict(art, source=source_name,
                                        color=meta["color"], short=meta["short"]))
        matches = sum(1 for r in results if r["source"] == source_name)
        debug.append("-->   {}: {} fetched, {} matches".format(source_name, total, matches))
    return results, debug


def search_wayback(keywords, year_from, year_to, max_results, log_cb=None):
    """
    Search Wayback Machine CDX API.
    Fetches archived URLs from NZ news domains, then filters by keyword
    in Python (CDX regex filtering doesn't work reliably).
    """
    kw_lower = [k.lower() for k in keywords if k.strip()]
    results  = []
    debug    = []
    seen     = set()
    from_ts  = "{}0101".format(year_from)
    to_ts    = "{}1231".format(year_to)

    search_targets = [
        ("Stuff",       "stuff.co.nz",       "domain", ACCENT_SCP,  "STUFF"),
        ("NZ Herald",   "nzherald.co.nz",    "domain", ACCENT_NZH,  "NZH"),
        ("RNZ",         "rnz.co.nz",         "domain", ACCENT_RNZ,  "RNZ"),
        ("Scoop",       "scoop.co.nz",       "domain", ACCENT_SPN,  "SCOOP"),
        ("Newstalk ZB", "newstalkzb.co.nz",  "domain", ACCENT_HIST, "ZB"),
        ("The Spinoff", "thespinoff.co.nz",  "domain", ACCENT_SPN,  "SPINOFF"),
        ("Newsroom",    "newsroom.co.nz",    "domain", ACCENT_HIST, "NEWSRM"),
        ("1 News",      "1news.co.nz",       "domain", ACCENT_HIST, "1NEWS"),
        ("NZ Govt",     "govt.nz",           "domain", ACCENT_RNZ,  "GOVT"),
        ("NZ Herald (regional)", "nzherald.co.nz", "domain", ACCENT_NZH, "NZH"),
    ]

    # Fetch enough URLs per site to have a good chance of finding keyword matches
    fetch_limit = max(500, max_results * 20)
    per_target  = max_results  # max results to keep per site

    for site_name, domain, match_type, color, short in search_targets:
        if log_cb:
            log_cb("Scanning {} ({}-{})...".format(site_name, year_from, year_to))

        params = {
            "url":       domain,
            "matchType": match_type,
            "output":    "json",
            "fl":        "timestamp,original,statuscode,mimetype",
            "filter":    ["statuscode:200", "mimetype:text/html"],
            "from":      from_ts,
            "to":        to_ts,
            "limit":     fetch_limit,
            "collapse":  "urlkey",
        }

        try:
            r = requests.get(
                "https://web.archive.org/cdx/search/cdx",
                params=params,
                timeout=30,
                headers={"User-Agent": HEADERS["User-Agent"]},
            )
            r.raise_for_status()
            rows = r.json()
        except Exception as e:
            debug.append("WARN  {} - CDX error: {}".format(site_name, e))
            continue

        if not rows or len(rows) <= 1:
            debug.append("-->   {} - no archived pages found".format(site_name))
            continue

        data_rows = rows[1:]
        debug.append("OK    {} - {} total archived URLs fetched".format(site_name, len(data_rows)))

        # Now filter in Python by checking if any keyword appears in the URL
        added = 0
        for row in data_rows:
            if added >= per_target:
                break
            try:
                ts, orig_url = row[0], row[1]

                # Check keyword appears anywhere in the URL
                if not any(kw in orig_url.lower() for kw in kw_lower):
                    continue

                wb_url = "https://web.archive.org/web/{}/{}".format(ts, orig_url)
                if wb_url in seen:
                    continue
                seen.add(wb_url)

                try:
                    date_str = datetime.strptime(ts[:8], "%Y%m%d").strftime("%d %b %Y")
                except Exception:
                    date_str = ts[:8]

                parsed = urllib.parse.urlparse(orig_url)
                path   = parsed.path
                slug   = path.rstrip("/").split("/")[-1]
                slug   = re.sub(r"[-_]", " ", slug)
                slug   = re.sub(r"\.\w+$", "", slug)
                title  = slug.title() if len(slug) > 4 else path.strip("/").replace("/", " > ").title()

                snippet = "Archived from {} on {}. Keyword found in article URL. Click to open the archived snapshot.".format(
                    domain, date_str)

                results.append({
                    "title":    title or orig_url,
                    "link":     wb_url,
                    "snippet":  snippet,
                    "date":     date_str,
                    "source":   site_name,
                    "color":    color,
                    "short":    short,
                    "is_hist":  True,
                    "orig_url": orig_url,
                })
                added += 1

            except Exception as e:
                debug.append("WARN  row error: {}".format(e))
                continue

        debug.append("-->   {} - {} keyword matches found".format(site_name, added))
        if log_cb:
            log_cb("{}: {} results found".format(site_name, added))

    debug.append("TOTAL {} results across all sources".format(len(results)))
    return results, debug


# ── Card widget ───────────────────────────────────────────────────────────────

class NewsCard(tk.Frame):
    def __init__(self, parent, article, **kwargs):
        super().__init__(parent, bg=CARD_BG, cursor="hand2",
                         relief="flat", bd=0, **kwargs)
        self.url    = article["link"]
        self.color  = article["color"]
        self._labels = []
        self._frames = []
        self._build(article)

    def _build(self, a):
        bar = tk.Frame(self, bg=self.color, width=4)
        bar.pack(side="left", fill="y")

        body = tk.Frame(self, bg=CARD_BG, padx=14, pady=11)
        body.pack(side="left", fill="both", expand=True)
        self._frames.append(body)

        meta_row = tk.Frame(body, bg=CARD_BG)
        meta_row.pack(fill="x", pady=(0, 5))
        self._frames.append(meta_row)

        badge = tk.Label(meta_row, text=a["short"], font=FONT_TAG,
                         bg=self.color, fg=WHITE, padx=5, pady=2)
        badge.pack(side="left")

        if a.get("is_hist"):
            arch = tk.Label(meta_row, text="  ARCHIVED", font=FONT_TAG,
                            bg="#333350", fg=ACCENT_HIST, padx=4, pady=2)
            arch.pack(side="left", padx=(4, 0))
            self._labels.append(arch)

        if a.get("date"):
            dl = tk.Label(meta_row, text="  {}".format(a["date"][:25]),
                          font=FONT_META, bg=CARD_BG, fg=TEXT_DIM)
            dl.pack(side="left")
            self._labels.append(dl)

        tl = tk.Label(body, text=a["title"], font=FONT_HEAD,
                      bg=CARD_BG, fg=TEXT_PRI, wraplength=640,
                      justify="left", anchor="w")
        tl.pack(fill="x")
        self._labels.append(tl)

        if a.get("snippet"):
            sl = tk.Label(body, text=a["snippet"], font=FONT_BODY,
                          bg=CARD_BG, fg=TEXT_SEC, wraplength=640,
                          justify="left", anchor="w")
            sl.pack(fill="x", pady=(4, 0))
            self._labels.append(sl)

        if a.get("orig_url"):
            ol = tk.Label(body, text=a["orig_url"], font=FONT_SMALL,
                          bg=CARD_BG, fg=TEXT_DIM, wraplength=640,
                          justify="left", anchor="w")
            ol.pack(fill="x", pady=(2, 0))
            self._labels.append(ol)

        ll = tk.Label(body, text="\u2197  Open article", font=FONT_META,
                      bg=CARD_BG, fg=self.color, anchor="w")
        ll.pack(fill="x", pady=(5, 0))
        self._labels.append(ll)

        for w in [self, bar, body, meta_row, badge] + self._labels:
            w.bind("<Enter>",    lambda e: self._recolor(CARD_HOVER))
            w.bind("<Leave>",    lambda e: self._recolor(CARD_BG))
            w.bind("<Button-1>", lambda e: webbrowser.open(self.url))

    def _recolor(self, color):
        self.configure(bg=color)
        for w in self._frames:
            try: w.configure(bg=color)
            except Exception: pass
        for w in self._labels:
            try: w.configure(bg=color)
            except Exception: pass


# ── Scrollable results pane ───────────────────────────────────────────────────

class ResultsPane(tk.Frame):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, bg=BG, **kwargs)
        self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0)
        sb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.inner = tk.Frame(self.canvas, bg=BG)
        self._win  = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>",  self._on_inner)
        self.canvas.bind("<Configure>", self._on_canvas)
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.canvas.bind(seq, self._scroll)

    def _on_inner(self, _=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas(self, e):
        self.canvas.itemconfig(self._win, width=e.width)

    def _scroll(self, e):
        if e.num == 4:       self.canvas.yview_scroll(-1, "units")
        elif e.num == 5:     self.canvas.yview_scroll(1,  "units")
        else:                self.canvas.yview_scroll(int(-1*(e.delta/120)), "units")

    def clear(self):
        for w in self.inner.winfo_children():
            w.destroy()
        self.canvas.yview_moveto(0)

    def show_results(self, results, sources_meta, empty_msg="No results found."):
        self.clear()
        if not results:
            tk.Label(self.inner, text=empty_msg, font=FONT_LABEL,
                     bg=BG, fg=TEXT_DIM, justify="left").pack(pady=60, padx=40, anchor="w")
            return

        by_source = {}
        for art in results:
            by_source.setdefault(art["source"], []).append(art)

        for source_name, arts in by_source.items():
            color = arts[0]["color"]
            sec = tk.Frame(self.inner, bg=BG, padx=24)
            sec.pack(fill="x", pady=(18, 6))
            tk.Label(sec, text=source_name.upper(), font=("Helvetica", 10, "bold"),
                     bg=BG, fg=color).pack(side="left")
            count_txt = "  {} result{}".format(len(arts), "s" if len(arts) != 1 else "")
            tk.Label(sec, text=count_txt, font=FONT_META,
                     bg=BG, fg=TEXT_DIM).pack(side="left", pady=(2, 0))
            tk.Frame(self.inner, bg=color, height=1).pack(fill="x", padx=24)
            for art in arts:
                NewsCard(self.inner, art).pack(fill="x", padx=24, pady=(10, 0))

        tk.Frame(self.inner, bg=BG, height=30).pack()


# ── Debug window ──────────────────────────────────────────────────────────────

class DebugWindow(tk.Toplevel):
    def __init__(self, parent, log_lines):
        super().__init__(parent)
        self.title("Debug - Feed Status")
        self.configure(bg=BG)
        self.geometry("740x440")
        tk.Label(self, text="Feed fetch log", font=("Helvetica", 12, "bold"),
                 bg=BG, fg=TEXT_PRI, padx=16, pady=10).pack(anchor="w")
        txt = tk.Text(self, font=("Courier", 9), bg=SURFACE, fg=TEXT_SEC,
                      relief="flat", bd=0, padx=12, pady=8, wrap="word")
        txt.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        for line in log_lines:
            color = (ACCENT_RNZ if line.startswith("OK")   else
                     WARN       if line.startswith("WARN") else
                     TEXT_PRI   if line.startswith("-->")  else TEXT_DIM)
            tag = "t{}".format(id(line))
            txt.tag_configure(tag, foreground=color)
            txt.insert("end", line + "\n", tag)
        txt.configure(state="disabled")


# ── Main app ──────────────────────────────────────────────────────────────────

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("NZ News Keyword Scraper")
        self.configure(bg=BG)
        self.geometry("880x760")
        self.minsize(640, 520)
        self._live_debug = []
        self._hist_debug = []
        self._build_ui()

    def _build_ui(self):
        header = tk.Frame(self, bg=SURFACE, padx=24, pady=16)
        header.pack(fill="x")
        tk.Label(header, text="NZ NEWS", font=FONT_TITLE,
                 bg=SURFACE, fg=TEXT_PRI).pack(side="left")
        tk.Label(header, text="  keyword scraper", font=("Georgia", 13),
                 bg=SURFACE, fg=TEXT_DIM).pack(side="left", pady=(5, 0))

        style = ttk.Style()
        style.theme_use("default")
        style.configure("Custom.TNotebook", background=BG, borderwidth=0, tabmargins=0)
        style.configure("Custom.TNotebook.Tab", background=SURFACE, foreground=TEXT_DIM,
                         padding=[20, 8], font=("Helvetica", 10, "bold"), borderwidth=0)
        style.map("Custom.TNotebook.Tab",
                  background=[("selected", BG)],
                  foreground=[("selected", TEXT_PRI)])

        self.nb = ttk.Notebook(self, style="Custom.TNotebook")
        self.nb.pack(fill="both", expand=True)

        # Footer
        footer = tk.Frame(self, bg=SURFACE, padx=24, pady=6)
        footer.pack(fill="x", side="bottom")
        tk.Label(footer, text="\u00a9 2026 Teddy Jones  |  Powered by Wayback Machine & NZ RSS Feeds",
                 font=("Helvetica", 8), bg=SURFACE, fg=TEXT_DIM).pack(side="left")

        live_tab = tk.Frame(self.nb, bg=BG)
        self.nb.add(live_tab, text="  Live RSS  ")
        self._build_live_tab(live_tab)

        hist_tab = tk.Frame(self.nb, bg=BG)
        self.nb.add(hist_tab, text="  Historical Archive  ")
        self._build_hist_tab(hist_tab)

    # Live tab

    def _build_live_tab(self, parent):
        sf = tk.Frame(parent, bg=BG, padx=24, pady=14)
        sf.pack(fill="x")

        tk.Label(sf, text="Keywords  (comma-separated):",
                 font=FONT_LABEL, bg=BG, fg=TEXT_SEC).pack(anchor="w")

        er = tk.Frame(sf, bg=BG)
        er.pack(fill="x", pady=(6, 0))

        self.live_entry = tk.Entry(er, font=("Helvetica", 12),
                                   bg=SURFACE, fg=TEXT_PRI, insertbackground=TEXT_PRI,
                                   relief="flat", bd=0, highlightthickness=1,
                                   highlightbackground=BORDER, highlightcolor=ACCENT_NZH)
        self.live_entry.pack(side="left", fill="x", expand=True, ipady=8, ipadx=10)
        self.live_entry.bind("<Return>", lambda _: self._live_search())
        self.live_entry.focus()

        self.live_btn = tk.Button(er, text="Search", font=FONT_BTN,
                                  bg=ACCENT_NZH, fg=WHITE, activebackground="#c93830",
                                  activeforeground=WHITE, relief="flat", bd=0,
                                  padx=20, pady=8, cursor="hand2",
                                  command=self._live_search)
        self.live_btn.pack(side="left", padx=(10, 0))

        tk.Button(er, text="Debug", font=FONT_META, bg=SURFACE, fg=TEXT_DIM,
                  relief="flat", bd=0, padx=10, pady=8, cursor="hand2",
                  command=lambda: self._show_debug("live")).pack(side="left", padx=(6, 0))

        leg = tk.Frame(sf, bg=BG)
        leg.pack(anchor="w", pady=(10, 0))
        for src, meta in SOURCES.items():
            tk.Label(leg, text="  ", bg=meta["color"]).pack(side="left")
            tk.Label(leg, text="  {}    ".format(src), font=FONT_META,
                     bg=BG, fg=TEXT_DIM).pack(side="left")

        tk.Frame(parent, bg=BORDER, height=1).pack(fill="x")

        self.live_status = tk.StringVar(value="Enter keywords above and press Search.")
        sb = tk.Frame(parent, bg=SURFACE, padx=24, pady=5)
        sb.pack(fill="x")
        tk.Label(sb, textvariable=self.live_status, font=FONT_META,
                 bg=SURFACE, fg=TEXT_DIM).pack(side="left")

        self.live_pane = ResultsPane(parent)
        self.live_pane.pack(fill="both", expand=True)

    # Historical tab

    def _build_hist_tab(self, parent):
        sf = tk.Frame(parent, bg=BG, padx=24, pady=14)
        sf.pack(fill="x")

        tk.Label(sf, text="Keywords  (comma-separated):",
                 font=FONT_LABEL, bg=BG, fg=TEXT_SEC).pack(anchor="w")

        er = tk.Frame(sf, bg=BG)
        er.pack(fill="x", pady=(6, 0))

        self.hist_entry = tk.Entry(er, font=("Helvetica", 12),
                                   bg=SURFACE, fg=TEXT_PRI, insertbackground=TEXT_PRI,
                                   relief="flat", bd=0, highlightthickness=1,
                                   highlightbackground=BORDER, highlightcolor=ACCENT_HIST)
        self.hist_entry.pack(side="left", fill="x", expand=True, ipady=8, ipadx=10)
        self.hist_entry.bind("<Return>", lambda _: self._hist_search())

        self.hist_btn = tk.Button(er, text="Search Archive", font=FONT_BTN,
                                  bg=ACCENT_HIST, fg=WHITE, activebackground="#3a8eca",
                                  activeforeground=WHITE, relief="flat", bd=0,
                                  padx=20, pady=8, cursor="hand2",
                                  command=self._hist_search)
        self.hist_btn.pack(side="left", padx=(10, 0))

        tk.Button(er, text="Debug", font=FONT_META, bg=SURFACE, fg=TEXT_DIM,
                  relief="flat", bd=0, padx=10, pady=8, cursor="hand2",
                  command=lambda: self._show_debug("hist")).pack(side="left", padx=(6, 0))

        dr = tk.Frame(sf, bg=BG)
        dr.pack(fill="x", pady=(12, 0))

        tk.Label(dr, text="From year:", font=FONT_LABEL, bg=BG, fg=TEXT_SEC).pack(side="left")
        self.year_from = ttk.Spinbox(dr, from_=1996, to=2020, width=6, font=("Helvetica", 11))
        self.year_from.set(2010)
        self.year_from.pack(side="left", padx=(6, 20))

        tk.Label(dr, text="To year:", font=FONT_LABEL, bg=BG, fg=TEXT_SEC).pack(side="left")
        self.year_to = ttk.Spinbox(dr, from_=1996, to=2020, width=6, font=("Helvetica", 11))
        self.year_to.set(2015)
        self.year_to.pack(side="left", padx=(6, 20))

        tk.Label(dr, text="Max results per site:", font=FONT_LABEL,
                 bg=BG, fg=TEXT_SEC).pack(side="left")
        self.max_results = ttk.Spinbox(dr, from_=5, to=100, width=5, font=("Helvetica", 11))
        self.max_results.set(15)
        self.max_results.pack(side="left", padx=(6, 0))

        info = tk.Frame(sf, bg="#1a1a2e", padx=12, pady=8)
        info.pack(fill="x", pady=(12, 0))
        tk.Label(info,
                 text=(
                     "\u2139  Searches the entire Wayback Machine (archive.org) globally "
                     "\u2014 not just NZ sites.\n"
                     "Any archived webpage from any domain whose URL contains your keyword "
                     "will appear as a result.\n"
                     "Results link to the exact archived snapshot from that date."
                 ),
                 font=FONT_SMALL, bg="#1a1a2e", fg=TEXT_SEC,
                 justify="left", wraplength=780).pack(anchor="w")
        tk.Frame(parent, bg=BORDER, height=1).pack(fill="x")

        self.hist_status = tk.StringVar(
            value="Enter keywords and a date range, then press Search Archive.")
        sb = tk.Frame(parent, bg=SURFACE, padx=24, pady=5)
        sb.pack(fill="x")
        tk.Label(sb, textvariable=self.hist_status, font=FONT_META,
                 bg=SURFACE, fg=TEXT_DIM).pack(side="left")

        self.hist_pane = ResultsPane(parent)
        self.hist_pane.pack(fill="both", expand=True)

    # Actions

    def _live_search(self):
        raw = self.live_entry.get().strip()
        if not raw:
            messagebox.showwarning("No keywords", "Please enter at least one keyword.")
            return
        keywords = [k.strip() for k in raw.split(",") if k.strip()]
        self.live_pane.clear()
        self.live_btn.configure(state="disabled", text="Searching...")
        self.live_status.set("Fetching feeds for: {} ...".format(", ".join(keywords)))
        self._live_debug = []
        threading.Thread(target=self._run_live, args=(keywords,), daemon=True).start()

    def _run_live(self, keywords):
        log = []
        def cb(msg):
            log.append(msg)
            self.after(0, lambda m=msg: self.live_status.set(m))
        results, debug = search_live(keywords, log_cb=cb)
        self._live_debug = debug
        self.after(0, self._finish_live, results, keywords)

    def _finish_live(self, results, keywords):
        self.live_btn.configure(state="normal", text="Search")
        total = len(results)
        if results:
            self.live_status.set("Found {} article{} for '{}'".format(
                total, "s" if total != 1 else "", ", ".join(keywords)))
        else:
            self.live_status.set("No results for '{}'. Try broader keywords.".format(
                ", ".join(keywords)))
        empty = (
            "No articles found.\n\n"
            "Tips:\n"
            "  - Try a single broad keyword (e.g. 'housing' not 'Auckland housing crisis')\n"
            "  - RSS feeds only carry the most recent 20-50 articles per section\n"
            "  - For older articles, use the Historical Archive tab"
        )
        self.live_pane.show_results(results, SOURCES, empty_msg=empty)

    def _hist_search(self):
        raw = self.hist_entry.get().strip()
        if not raw:
            messagebox.showwarning("No keywords", "Please enter at least one keyword.")
            return
        keywords = [k.strip() for k in raw.split(",") if k.strip()]
        try:
            y_from = int(self.year_from.get())
            y_to   = int(self.year_to.get())
            maxr   = int(self.max_results.get())
        except ValueError:
            messagebox.showerror("Invalid input", "Please enter valid years and max results.")
            return
        if y_from > y_to:
            messagebox.showerror("Invalid range", "'From' year must be before 'To' year.")
            return
        self.hist_pane.clear()
        self.hist_btn.configure(state="disabled", text="Searching...")
        self.hist_status.set("Querying Wayback Machine for '{}' ({}-{}) ...".format(
            ", ".join(keywords), y_from, y_to))
        self._hist_debug = []
        threading.Thread(target=self._run_hist,
                         args=(keywords, y_from, y_to, maxr), daemon=True).start()

    def _run_hist(self, keywords, y_from, y_to, maxr):
        log = []
        def cb(msg):
            log.append(msg)
            self.after(0, lambda m=msg: self.hist_status.set(m))
        results, debug = search_wayback(keywords, y_from, y_to, maxr, log_cb=cb)
        self._hist_debug = debug
        self.after(0, self._finish_hist, results, keywords, y_from, y_to)

    def _finish_hist(self, results, keywords, y_from, y_to):
        self.hist_btn.configure(state="normal", text="Search Archive")
        total = len(results)
        if results:
            self.hist_status.set("Found {} archived article{} for '{}' between {}-{}".format(
                total, "s" if total != 1 else "", ", ".join(keywords), y_from, y_to))
        else:
            self.hist_status.set(
                "No archived results found. Try different keywords or a wider date range.")
        empty = (
            "No archived results found.\n\n"
            "Tips:\n"
            "  - Try a single simple keyword (e.g. 'waihi' not 'waihi gold mine 2012')\n"
            "  - Widen the date range\n"
            "  - The CDX API matches keywords in the URL slug, not page body text\n"
            "  - Not all pages were crawled - Wayback Machine coverage varies by site\n"
            "  - Click 'Debug' to see raw API responses"
        )
        self.hist_pane.show_results(results, {}, empty_msg=empty)

    def _show_debug(self, which):
        log = self._live_debug if which == "live" else self._hist_debug
        if not log:
            messagebox.showinfo("Debug", "Run a search first to see feed status.")
            return
        DebugWindow(self, log)


# Entry point

if __name__ == "__main__":
    app = App()
    app.mainloop()
"""Checks behind the `shipgates` CLI. Stdlib only. Each check returns a Report."""
import hashlib
import html.parser
import os
import random
import re
import struct
import urllib.error
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (compatible; shipgates/0.1; +https://github.com/tj-nova-labs/ship-gates)"


class Report:
    def __init__(self, title):
        self.title, self.items = title, []

    def ok(self, msg):
        self.items.append(("ok", msg))

    def bad(self, msg):
        self.items.append(("fail", msg))

    def warn(self, msg):
        self.items.append(("warn", msg))

    def info(self, msg):
        self.items.append(("info", msg))

    @property
    def failed(self):
        return sum(1 for k, _ in self.items if k == "fail")

    def render(self):
        mark = {"ok": "PASS", "fail": "FAIL", "warn": "WARN", "info": "    "}
        lines = ["== " + self.title]
        lines += ["  %s  %s" % (mark[k], m) for k, m in self.items]
        lines.append("  -> %s (%d failed, %d warnings)" % ("FAILED" if self.failed else "passed", self.failed,
                                                         sum(1 for k, _ in self.items if k == "warn")))
        return "\n".join(lines)


# ---------------------------------------------------------------- helpers
def sniff(b):
    """Image type from magic bytes; None if it is not an image (e.g. an SPA fallback page)."""
    if b[:4] == b"\x00\x00\x01\x00":
        return "ico"
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if b[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if b[:4] == b"GIF8":
        return "gif"
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "webp"
    if b"<svg" in b[:600].lower():
        return "svg"
    return None


def png_size(b):
    if b[:8] == b"\x89PNG\r\n\x1a\n" and len(b) >= 24:
        return struct.unpack(">II", b[16:24])
    return None


def fetch(url, timeout=15, limit=5_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(limit)
    except urllib.error.HTTPError as e:
        return e.code, e.read(limit) if hasattr(e, "read") else b""
    except Exception as e:  # network error: report, never crash
        return 0, str(e).encode()


class _Links(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.icons, self.meta = [], [], {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "link" and "icon" in (a.get("rel") or "").lower():
            self.icons.append((a.get("rel", "").lower(), a.get("href") or "", a.get("sizes") or ""))
        if tag == "meta" and (a.get("property") or a.get("name")):
            self.meta[(a.get("property") or a.get("name")).lower()] = a.get("content") or ""
        for k in ("href", "src"):
            if a.get(k) and tag in ("a", "link", "script", "img", "source", "iframe", "video", "audio"):
                self.links.append((tag, a[k]))


def parse_html(text):
    p = _Links()
    try:
        p.feed(text)
    except Exception:
        pass
    return p


# ---------------------------------------------------------------- favicon
def favicon_dir(root):
    r = Report("favicon set (local): %s" % root)
    need = {"favicon.ico": True, "apple-touch-icon.png": True, "favicon.svg": False}
    for name, required in need.items():
        p = os.path.join(root, name)
        if os.path.isfile(p):
            b = open(p, "rb").read()
            kind = sniff(b)
            if not kind:
                r.bad("%s exists but is not an image" % name)
            else:
                dim = png_size(b)
                r.ok("%s (%s, %d B%s)" % (name, kind, len(b), (", %dx%d" % dim) if dim else ""))
                if name == "apple-touch-icon.png" and dim and dim[0] < 180:
                    r.bad("apple-touch-icon.png is %dx%d; iOS wants 180x180" % dim)
        elif required:
            r.bad("missing %s (bookmarks, share cards and old browsers request it directly)" % name)
        else:
            r.warn("no %s (optional, sharper on high-DPI screens)" % name)
    idx = os.path.join(root, "index.html")
    if os.path.isfile(idx):
        p = parse_html(open(idx, encoding="utf-8", errors="replace").read())
        rels = " ".join(i[0] for i in p.icons)
        (r.ok if "icon" in rels.replace("apple-touch-icon", "") else r.bad)("index.html declares <link rel=icon>")
        (r.ok if "apple-touch-icon" in rels else r.bad)("index.html declares apple-touch-icon")
        if any(i[1].startswith("data:") for i in p.icons):
            r.bad("an icon is an inline data: URI; share cards and bookmarks need a real file")
        (r.ok if "og:image" in p.meta else r.warn)("og:image (link preview image)")
    else:
        r.warn("no index.html, declarations not checked")
    return r


def favicon_url(base):
    base = base if base.startswith("http") else "https://" + base
    base = base.rstrip("/")
    r = Report("favicon set (live): %s" % base)
    code, body = fetch(base + "/")
    if code != 200:
        r.bad("home page returned %s" % code)
        return r
    code, b = fetch(base + "/favicon.ico")
    kind = sniff(b) if code == 200 else None
    if code != 200:
        r.bad("/favicon.ico returned %s" % code)
    elif not kind:
        r.bad("/favicon.ico returns 200 but the body is not an image (likely an SPA fallback route): %r" % b[:40])
    else:
        r.ok("/favicon.ico is a real %s (%d B)" % (kind, len(b)))
    p = parse_html(body.decode("utf-8", "replace"))
    if not p.icons:
        r.bad("no <link rel=icon> in the HTML")
    for rel, href, sizes in p.icons[:6]:
        if href.startswith("data:"):
            r.bad("%s is an inline data: URI" % rel)
            continue
        c, b = fetch(urllib.parse.urljoin(base + "/", href))
        k = sniff(b) if c == 200 else None
        (r.ok if k else r.bad)("%s %s -> %s %s" % (rel, href, c, k or "not an image"))
    return r


# ---------------------------------------------------------------- lazy icon
def icon_quality(root):
    """Reject placeholder icons: a coloured square with a letter on it."""
    r = Report("icon quality: %s" % root)
    svg = os.path.join(root, "favicon.svg")
    if os.path.isfile(svg):
        s = open(svg, encoding="utf-8", errors="replace").read()
        if re.search(r"<text\b", s):
            r.bad("favicon.svg contains <text>: letters on a square are a placeholder, not an icon")
        else:
            r.ok("favicon.svg has no <text> letters")
        n = len(re.findall(r"<(path|circle|ellipse|rect|polygon|polyline|g|use|image|linearGradient|radialGradient)\b", s))
        (r.ok if n >= 5 else r.bad)("favicon.svg has %d drawing elements (fewer than 5 = placeholder level)" % n)
        if re.search(r"Gradient|filter|mask|clipPath", s):
            r.ok("favicon.svg has depth (gradient, mask or filter)")
        else:
            r.warn("favicon.svg is completely flat (no gradient, mask or filter)")
    else:
        r.info("no favicon.svg")
    at = os.path.join(root, "apple-touch-icon.png")
    if os.path.isfile(at):
        size = os.path.getsize(at)
        (r.ok if size >= 8000 else r.bad)("apple-touch-icon.png is %d B (under 8 KB at 180x180 is almost always a flat colour block)" % size)
    return r


# ---------------------------------------------------------------- robots
AI_AGENTS = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-User", "Claude-SearchBot", "anthropic-ai",
             "PerplexityBot", "Perplexity-User", "Google-Extended", "Applebot-Extended", "CCBot", "Amazonbot",
             "meta-externalagent", "cohere-ai", "Bytespider", "DuckAssistBot"]
TRAINING_ONLY = ["GPTBot", "ClaudeBot", "anthropic-ai", "Google-Extended", "Applebot-Extended", "CCBot",
                 "meta-externalagent", "cohere-ai", "Bytespider"]


def groups_of(text):
    g = {}
    cur = []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        k, _, v = line.partition(":")
        k, v = k.strip().lower(), v.strip()
        if k == "user-agent":
            if cur and any(g[u]["rules"] for u in cur):
                cur = []
            cur.append(v)
            g.setdefault(v, {"rules": []})
        elif k in ("allow", "disallow") and cur:
            for u in cur:
                g[u]["rules"].append((k, v))
    return g


def first_match_allows(groups, agent, path):
    """How a crawler that applies the FIRST matching rule reads the file (older parsers behave this
    way, e.g. Python's urllib.robotparser in 3.9-3.13; RFC 9309 parsers use the longest match instead). A named group replaces the * group."""
    group = next((v for k, v in groups.items() if k.lower() == agent.lower()), groups.get("*"))
    if not group:
        return True
    for kind, rule in group["rules"]:
        if rule and path.startswith(rule.rstrip("*").split("$")[0]):
            return kind == "allow"
    return True


def robots(text, origin="https://example.com"):
    """Named crawler groups ignore the * group entirely, and some crawlers apply the FIRST matching
    rule: a leading `Allow: /` then silently cancels every Disallow below it."""
    r = Report("robots.txt")
    g = groups_of(text)
    star = {v for k, v in g.get("*", {"rules": []})["rules"] if k == "disallow" and v}
    r.info("%d groups, %d Disallow rules in the * group" % (len(g), len(star)))
    if star:
        absent = [a for a in AI_AGENTS if a not in g]
        if absent:
            r.warn("%d AI crawlers have no named group and follow only *: %s" % (len(absent), ", ".join(absent[:6])))
        for ua, v in g.items():
            if ua == "*":
                continue
            dis = {x for k, x in v["rules"] if k == "disallow"}
            if "/" in dis:
                continue
            miss = star - dis
            if miss:
                r.bad("group %s is missing %d of the * group's Disallow rules (it does not inherit them): %s"
                      % (ua, len(miss), ", ".join(sorted(miss)[:3])))
    for ua, v in g.items():
        rules = v["rules"]
        if rules and rules[0] == ("allow", "/") and any(k == "disallow" for k, _ in rules[1:]):
            r.bad("group %s starts with `Allow: /`; first-match crawlers ignore every Disallow after it. Put Allow: / last." % ua)
    leaks = ["%s -> %s" % (ua, path) for path in sorted(star)[:12] for ua in ("GPTBot", "ClaudeBot", "Googlebot", "CCBot")
             if first_match_allows(g, ua, path)]
    if leaks:
        r.bad("evaluated the way first-match crawlers read it, these private paths are allowed: " + "; ".join(leaks[:6]))
    elif star:
        r.ok("no private path from the * group is reachable for GPTBot, ClaudeBot, Googlebot, CCBot")
    return r


def robots_template(private_paths, policy="answer-engines", sitemap=""):
    """policy: answer-engines = search and AI answer engines may read public pages;
               no-training    = block crawlers that only collect training data."""
    private_paths = private_paths or ["/admin", "/api/"]
    out = ["# Generated by shipgates. Named groups repeat every rule because a named crawler",
           "# ignores the * group; Disallow lines come first because some crawlers use the first match.", ""]
    agents = ["*"] + AI_AGENTS
    for ua in agents:
        out.append("User-agent: %s" % ua)
        if policy == "no-training" and ua in TRAINING_ONLY:
            out.append("Disallow: /")
        else:
            out += ["Disallow: %s" % p for p in private_paths] + ["Allow: /"]
        out.append("")
    if sitemap:
        out.append("Sitemap: %s" % sitemap)
    return "\n".join(out).rstrip() + "\n"


# ---------------------------------------------------------------- local links
SKIP = re.compile(r"^(https?:|mailto:|tel:|sms:|javascript:|data:|#|//|\{\{|\$\{)", re.I)


def links(root):
    """Every href/src in every .html under root must resolve to a file on disk, the way a static host
    resolves it: /a -> a, a.html, a/index.html."""
    r = Report("local links and assets: %s" % root)
    pages = [os.path.join(d, f) for d, _, fs in os.walk(root) for f in fs if f.endswith((".html", ".htm"))]
    missing, checked = [], 0
    for page in pages:
        p = parse_html(open(page, encoding="utf-8", errors="replace").read())
        for tag, ref in p.links:
            ref = ref.strip()
            if not ref or SKIP.match(ref):
                continue
            path = urllib.parse.unquote(ref.split("#", 1)[0].split("?", 1)[0])
            if not path:
                continue
            base = root if path.startswith("/") else os.path.dirname(page)
            target = os.path.normpath(os.path.join(base, path.lstrip("/")))
            checked += 1
            cands = [target, target + ".html", os.path.join(target, "index.html")]
            if not any(os.path.isfile(c) for c in cands):
                missing.append("%s: <%s> %s" % (os.path.relpath(page, root), tag, ref))
    r.info("%d pages, %d local references" % (len(pages), checked))
    for m in missing[:40]:
        r.bad("broken: " + m)
    if not missing:
        r.ok("every local reference resolves to a file")
    return r


# ---------------------------------------------------------------- leaks
LEAKY = re.compile(r"(\.sh|\.py|\.ps1|\.sql|\.bak[^/]*|\.env[^/]*|\.map|\.git/config|\.DS_Store|\.pem|\.key|\.log)$")
DEFAULT_PROBES = [".env", ".env.local", ".git/config", ".DS_Store", "backup.sql", "deploy.sh", "config.bak",
                  "wrangler.toml", "package.json", "id_rsa", "server.key"]


def leaks_local(root):
    r = Report("files that should not be published: %s" % root)
    found = []
    for d, dirs, fs in os.walk(root):
        if ".git" in dirs:
            found.append(os.path.relpath(os.path.join(d, ".git"), root) + "/")
        for f in fs:
            rel = os.path.relpath(os.path.join(d, f), root)
            if LEAKY.search(rel) or f in ("id_rsa", "id_ed25519"):
                found.append(rel)
    for f in found[:40]:
        r.bad("in the publish root: " + f)
    if not found:
        r.ok("no scripts, env files, backups, source maps or keys in the publish root")
    return r


def _shape(path, tag):
    d, b = os.path.split(path)
    stem = "__shipgates_absent_%s%s" % (tag, random.randint(10 ** 8, 10 ** 9))
    ext = os.path.splitext(b)[1] if "." in b.lstrip(".") else ""
    name = ("." if b.startswith(".") else "") + stem + ext
    return (d + "/" + name) if d else name


def leaks_live(base, root=None, extra=()):
    """Probe a live site for files that should not be public. Sites with a catch-all route answer
    200 to everything, so a status code proves nothing: the probe first calibrates what "absent" looks
    like for each path shape (two random paths of the same shape must give identical bodies), and,
    when the local publish root is given, proves it can see a real file (md5 match). Without a working
    calibration it says "cannot tell" instead of "clean"."""
    base = (base if base.startswith("http") else "https://" + base).rstrip("/")
    r = Report("leak probe (live): %s" % base)
    code, home = fetch(base + "/")
    if code == 0 or not home:
        r.bad("site unreachable; nothing can be concluded")
        return r
    md5 = lambda b: hashlib.md5(b).hexdigest()
    if root:
        for known in ("robots.txt", "favicon.ico", "index.html"):
            lp = os.path.join(root, known)
            if os.path.isfile(lp):
                c, b = fetch(base + "/" + known)
                if c == 200 and md5(b) == md5(open(lp, "rb").read()):
                    r.ok("positive control: /%s online equals the local file (the probe can see files)" % known)
                    break
        else:
            r.warn("no local file matched its online copy; is this the tree that is deployed?")
    probes = list(DEFAULT_PROBES) + list(extra)
    if root:
        probes += [os.path.relpath(os.path.join(d, f), root) for d, _, fs in os.walk(root) for f in fs
                   if LEAKY.search(f)]
    baseline = {}
    leaked = unknown = absent = 0
    for path in sorted(set(probes)):
        key = os.path.splitext(path)[1] + ("dot" if os.path.basename(path).startswith(".") else "")
        if key not in baseline:
            a = fetch(base + "/" + _shape(path, "a"))
            b = fetch(base + "/" + _shape(path, "b"))
            baseline[key] = (a[0], len(a[1])) if (a[0], len(a[1])) == (b[0], len(b[1])) else None
        c, body = fetch(base + "/" + path)
        lp = os.path.join(root, path) if root else ""
        if lp and os.path.isfile(lp) and md5(body) == md5(open(lp, "rb").read()):
            r.bad("LEAK /%s (%d B, identical to the local file)" % (path, len(body)))
            leaked += 1
        elif baseline[key] and (c, len(body)) == baseline[key]:
            absent += 1
        elif c in (403, 404, 410) and not baseline[key]:
            absent += 1
        elif re.match(rb"\s*(#!|\[[\w.]+\]|export |[A-Z_]{3,}=|-----BEGIN|ref: refs/|\{\s*\"name\")", body[:200]):
            r.bad("LIKELY LEAK /%s (%d B, looks like a script, config or key: %r)" % (path, len(body), body[:40]))
            leaked += 1
        else:
            r.warn("cannot tell for /%s (HTTP %s, %d B; no stable baseline for this path shape)" % (path, c, len(body)))
            unknown += 1
    r.info("probed %d paths: %d leaked, %d confirmed absent, %d undecidable" % (len(set(probes)), leaked, absent, unknown))
    return r


# ---------------------------------------------------------------- dead buttons
DEAD_PATTERNS = [
    (re.compile(r"""<a\b[^>]*\bhref\s*=\s*["']\s*(#|javascript:void\(0\);?)\s*["'][^>]*>""", re.I),
     "link to # or javascript:void(0) with no onclick/data hook"),
    (re.compile(r"""<button\b(?![^>]*\b(onclick|type\s*=\s*["']submit|data-|id\s*=|form\s*=|@click|v-on:|x-on:|hx-))[^>]*>""", re.I),
     "button with no handler, id, data attribute or form role"),
]


def dead_buttons(root):
    """Static scan for the two patterns that always produce buttons that do nothing."""
    r = Report("dead buttons (static): %s" % root)
    hits = []
    for d, _, fs in os.walk(root):
        for f in fs:
            if not f.endswith((".html", ".htm")):
                continue
            p = os.path.join(d, f)
            text = open(p, encoding="utf-8", errors="replace").read()
            for rx, why in DEAD_PATTERNS:
                for m in rx.finditer(text):
                    tag = m.group(0)
                    if "onclick" in tag.lower() or "data-" in tag.lower() or re.search(r"\bid\s*=", tag, re.I):
                        continue
                    line = text.count("\n", 0, m.start()) + 1
                    hits.append("%s:%d %s: %s" % (os.path.relpath(p, root), line, why, tag[:80]))
    for h in hits[:40]:
        r.warn(h)
    if not hits:
        r.ok("no handler-less links or buttons")
    return r

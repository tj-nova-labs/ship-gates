"""shipgates - pre-ship checks for static websites. Exit code 1 when any check fails.

  shipgates check <dir> [--url URL]     run every local check (and the live ones if --url is given)
  shipgates favicon <dir|url>           favicon set: real image files and the <link> declarations
  shipgates icon <dir>                  strict placeholder-icon heuristics (also: check --strict-icon)
  shipgates robots <file|url>           named-group inheritance and first-match pitfalls
  shipgates robots-template [--private /admin,/api/] [--policy answer-engines|no-training] [--sitemap URL]
  shipgates links <dir>                 every local href/src resolves to a file
  shipgates leaks <dir>                 scripts, env files, backups, keys inside the publish root
  shipgates leaks-live <url> [--root DIR]   calibrated probe of the live site for exposed files
  shipgates buttons <dir>               links to # and buttons with no handler
"""
import argparse
import os
import sys

from . import checks as C


def _robots_source(src):
    if os.path.isfile(src):
        return open(src, encoding="utf-8", errors="replace").read(), "https://example.com"
    base = (src if src.startswith("http") else "https://" + src).rstrip("/")
    if base.endswith("/robots.txt"):
        base = base[: -len("/robots.txt")]
    code, body = C.fetch(base + "/robots.txt")
    if code != 200:
        sys.exit("could not fetch %s/robots.txt (HTTP %s)" % (base, code))
    return body.decode("utf-8", "replace"), base


def main(argv=None):
    ap = argparse.ArgumentParser(prog="shipgates", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    from shipgates import __version__
    ap.add_argument("--version", action="version", version="ship-gates " + __version__)
    ap.add_argument("cmd")
    ap.add_argument("target", nargs="?")
    ap.add_argument("--url")
    ap.add_argument("--root")
    ap.add_argument("--private", default="/admin,/api/")
    ap.add_argument("--policy", default="answer-engines", choices=["answer-engines", "no-training"])
    ap.add_argument("--sitemap", default="")
    ap.add_argument("--strict-icon", action="store_true", help="include the opinionated placeholder-icon heuristics in check")
    a = ap.parse_args(argv)
    reports = []
    t = a.target
    if a.cmd == "robots-template":
        sys.stdout.write(C.robots_template([p for p in a.private.split(",") if p], a.policy, a.sitemap))
        return 0
    if not t:
        ap.error("this command needs a target")
    if a.cmd == "check":
        reports += [C.favicon_dir(t), C.links(t), C.leaks_local(t), C.dead_buttons(t)]
        if a.strict_icon:
            reports.append(C.icon_quality(t))
        rp = os.path.join(t, "robots.txt")
        if os.path.isfile(rp):
            reports.append(C.robots(open(rp, encoding="utf-8", errors="replace").read()))
        if a.url:
            reports += [C.favicon_url(a.url), C.leaks_live(a.url, root=t)]
    elif a.cmd == "favicon":
        reports.append(C.favicon_dir(t) if os.path.isdir(t) else C.favicon_url(t))
    elif a.cmd == "icon":
        reports.append(C.icon_quality(t))
    elif a.cmd == "robots":
        text, origin = _robots_source(t)
        reports.append(C.robots(text, origin))
    elif a.cmd == "links":
        reports.append(C.links(t))
    elif a.cmd == "leaks":
        reports.append(C.leaks_local(t))
    elif a.cmd == "leaks-live":
        reports.append(C.leaks_live(t, root=a.root))
    elif a.cmd == "buttons":
        reports.append(C.dead_buttons(t))
    else:
        ap.error("unknown command %s" % a.cmd)
    for r in reports:
        print(r.render())
    failed = sum(r.failed for r in reports)
    print("\n%s" % ("ALL CHECKS PASSED" if not failed else "%d FAILURE(S)" % failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

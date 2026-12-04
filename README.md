<p align="center"><img src="docs/hero.png" alt="ship-gates — pre-ship checks for static sites" width="100%"></p>

**One command before you deploy a static site. Each check exists because a real site shipped with that problem; exit code 1 when anything would embarrass you in production.**

<p align="center"><a href="#quick-start">Quick start</a> · <a href="#what-it-checks">What it checks</a> · <a href="#github-actions">GitHub Actions</a> · <a href="#how-it-compares">Compare</a> · <a href="#faq">FAQ</a> · <a href="README.zh-CN.md">中文</a></p>

<p align="center"><img src="docs/demo.gif" alt="shipgates check finding 10 problems in a broken site" width="100%"></p>

## Quick start

```bash
pip install git+https://github.com/tj-nova-labs/ship-gates
shipgates check ./public                                  # all local checks
shipgates check ./public --url https://www.example.com    # plus the live favicon and leak probe
shipgates robots-template --private /admin,/api/ > public/robots.txt
```

Try it on the bundled fixtures: `python -m shipgates check examples/broken-site` (10 failures) and `examples/good-site` (passes). Stdlib only, Python 3.9+, Linux, macOS, Windows.

## What it checks

| Check | Catches |
|---|---|
| `favicon` | Missing `favicon.ico` / `apple-touch-icon.png`, icons as `data:` URIs, undersized touch icons; on live sites a `/favicon.ico` that answers **200 with an HTML page** because an SPA fallback route ate it. |
| `icon` | Placeholder icons: a coloured square with letters (`<text>`, fewer than 5 shapes, no depth), or a touch icon too small in bytes to be a real picture. |
| `robots` | The two traps that leak private paths: named groups (`GPTBot`, `ClaudeBot` ...) **do not inherit** the `*` group, and a group that starts with `Allow: /` cancels every Disallow below it for first-match crawlers. |
| `robots-template` | A robots.txt that repeats your private paths in every named AI-crawler group, Disallow first. `--policy no-training` refuses training-only crawlers and keeps search and answer engines. |
| `links` | Every local `href` / `src` resolves to a file the way static hosts resolve it (`/about` → `about.html` or `about/index.html`). |
| `leaks` | Scripts, `.env`, backups, source maps, keys or `.git` inside the folder you are about to publish. |
| `leaks-live` | The same on the live site, done properly: many hosts answer 200 to every path, so the probe calibrates "absent" per path shape, runs a positive control, and says *undecidable* rather than *clean* when it cannot tell. |
| `buttons` | Links to `#` / `javascript:void(0)` and buttons with no handler, id, data attribute or form role. |

## GitHub Actions

```yaml
- uses: tj-nova-labs/ship-gates@v0.1.0
  with:
    dir: public
    url: https://www.example.com   # optional
```

## How it compares

| | ship-gates | lychee, linkinator | gitleaks, trufflehog |
|---|---|---|---|
| Broken local links | yes | yes, far more thorough (incl. external) | — |
| Files that should not be published | yes, folder and live | — | secrets in git history |
| Leak probe that survives catch-all 200 routes | yes, calibrated | — | — |
| Favicon and placeholder-icon checks | yes | — | — |
| robots.txt inheritance and first-match traps | yes | — | — |

Use it next to them: ship-gates answers "is this publish folder and this live site clean right now".

## FAQ

**Will the live probe hammer my site?** No. GET only, one request per path, an identifying User-Agent. Probe only sites you own or may test.

**Why not just trust HTTP status codes?** Many static hosts and SPAs answer 200 for every path. The probe compares against a calibrated baseline and a known file, and reports "cannot tell" when neither works.

**Why is a dead-button match only a warning?** Handlers attached by class from JavaScript are invisible to a static scan.

**Can I add my own checks?** Yes: add a function returning a `Report` in `shipgates/checks.py` plus a failing fixture in `tests/`. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT. Part of [tj-nova-labs](https://github.com/tj-nova-labs): [paipan](https://github.com/tj-nova-labs/paipan) · [claude-code-house-rules](https://github.com/tj-nova-labs/claude-code-house-rules) · [app-review-preflight](https://github.com/tj-nova-labs/app-review-preflight) · [web-sentinel](https://github.com/tj-nova-labs/web-sentinel).

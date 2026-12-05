<p align="center"><img src="docs/header.png" alt="ship-gates" width="100%"></p>

<p align="center"><b>Zero-dependency CLI and GitHub Action for static sites. Catches exposed <code>.env</code> and <code>.git</code> files (even behind SPA routes that answer 200 to everything), robots.txt rules that leak private paths to AI crawlers, dead local links and broken favicons.</b></p>

<p align="center"><a href="https://github.com/tj-nova-labs/ship-gates/actions/workflows/ci.yml"><img src="https://github.com/tj-nova-labs/ship-gates/actions/workflows/ci.yml/badge.svg" alt="CI"></a> <a href="https://pypi.org/project/ship-gates/"><img src="https://img.shields.io/pypi/v/ship-gates" alt="PyPI"></a></p>

<p align="center"><a href="#quick-start">Quick start</a> · <a href="#what-it-checks">What it checks</a> · <a href="#generating-robotstxt">robots.txt</a> · <a href="#how-it-compares">Compare</a> · <a href="#faq">FAQ</a> · <a href="README.zh-CN.md">中文</a></p>

## Quick start

```bash
pip install ship-gates
ship-gates check ./public                                  # the folder you are about to publish
ship-gates check ./public --url https://www.example.com    # plus the live site
```

```yaml
# .github/workflows/deploy.yml
- uses: tj-nova-labs/ship-gates@v0.1.2
  with:
    dir: public
    url: https://www.example.com   # optional
```

`shipgates` works as well as `ship-gates`. Python 3.9+, Linux, macOS, Windows.

<p align="center"><img src="docs/demo.gif" alt="ship-gates finding a leaked .env behind a catch-all route" width="100%"></p>

## What it checks

| Check | Catches |
|---|---|
| `leaks-live` | Files that should not be public on the live site. Many hosts answer 200 to every path, so status codes prove nothing: the probe learns what "absent" looks like for each path shape, proves it can see a file it knows is deployed, and reports *undecidable* instead of *clean* when it cannot tell. |
| `leaks` | Scripts, `.env`, backups, source maps, keys or `.git` inside the publish folder. |
| `robots` | Named crawler groups (`GPTBot`, `ClaudeBot` ...) do not inherit the `*` group, and a group that starts with `Allow: /` cancels every Disallow after it for first-match crawlers. Both evaluated rule by rule. |
| `links` | Every local `href` / `src` resolves to a file the way static hosts resolve it (`/about` → `about.html` or `about/index.html`). |
| `favicon` | Missing `favicon.ico` / `apple-touch-icon.png`, `data:` URI icons, undersized touch icons, and a live `/favicon.ico` that answers 200 with an HTML page. |
| `buttons` | Links to `#` / `javascript:void(0)` and buttons with no handler, id, data attribute or form role (warning). |
| `icon` | Opt-in (`--strict-icon` or `ship-gates icon`): placeholder heuristics for a letter on a coloured square. |

## Generating robots.txt

```bash
ship-gates robots-template --private /admin,/api/ --sitemap https://www.example.com/sitemap.xml > public/robots.txt
ship-gates robots-template --private /admin --policy no-training      # refuse training-only crawlers, keep search
```

Every named AI-crawler group repeats your private paths, Disallow lines first.

## How it compares

| | ship-gates | [lychee](https://github.com/lycheeverse/lychee) | [htmltest](https://github.com/wjdp/htmltest) | [Lighthouse CI](https://github.com/GoogleChrome/lighthouse-ci) | [gitleaks](https://github.com/gitleaks/gitleaks) |
|---|---|---|---|---|---|
| Local links | yes | yes, also external | yes | — | — |
| Files that should not be published | folder and live site | — | — | — | secrets in git history |
| Probe that survives catch-all 200 routes | yes | — | — | — | — |
| robots.txt inheritance and first-match traps | yes | — | — | basic validity | — |
| Performance, accessibility, SEO scores | — | — | — | yes | — |

## FAQ

**How do I skip a check?** Run the single commands you want (`ship-gates leaks ./public`, `ship-gates links ./public`) instead of `check`.

**Will the live probe load my site?** GET only, one request per path, with an identifying User-Agent. Probe only sites you own or may test.

**Why is a dead-button match only a warning?** Handlers attached from JavaScript by class name are invisible to a static scan.

**Can I add a check?** Add a function that returns a `Report` in `shipgates/checks.py` and a failing fixture in `tests/`. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT.

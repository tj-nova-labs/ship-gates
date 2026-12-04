# ship-gates

**Pre-ship checks for static websites, each one born from a site that actually shipped broken.** One command before you deploy; exit code 1 if anything would embarrass you in production.

![shipgates check on a broken site](docs/demo.png)

| Check | Catches |
|---|---|
| `favicon` | Missing `favicon.ico` / `apple-touch-icon.png`, icons declared as `data:` URIs, undersized touch icons, and on live sites a `/favicon.ico` that returns **200 with an HTML page** (an SPA fallback route ate it, so bookmarks and share cards get nothing). |
| `icon` | Placeholder icons: an SVG that is a coloured square with letters on it (`<text>`, fewer than 5 shapes, no depth), or a touch icon too small in bytes to be a real picture. |
| `robots` | The two robots.txt traps that leak private paths: a named group (`GPTBot`, `ClaudeBot`...) **does not inherit** the `*` group's Disallow rules, and a group that starts with `Allow: /` silently cancels every Disallow below it for first-match crawlers. Evaluated rule by rule the way first-match crawlers read it, not just by eye. |
| `robots-template` | Writes a robots.txt that repeats your private paths in every named AI-crawler group, Disallow first. `--policy no-training` blocks training-only crawlers while keeping search and answer engines. |
| `links` | Every local `href`/`src` in every page resolves to a file, the way static hosts resolve them (`/about` → `about.html` or `about/index.html`). |
| `leaks` | Scripts, `.env` files, backups, source maps, keys or a `.git` directory inside the folder you are about to publish. |
| `leaks-live` | The same on the live site, done properly: many hosts answer **200 to every path**, so a status code proves nothing. The probe calibrates what "absent" looks like per path shape, runs a positive control against a file it knows is deployed, and reports *undecidable* instead of *clean* when it cannot tell. |
| `buttons` | Links to `#` / `javascript:void(0)` and `<button>`s with no handler, id, data attribute or form role. |

## Quick start

```bash
pip install git+https://github.com/tj-nova-labs/ship-gates
shipgates check ./public                                  # all local checks
shipgates check ./public --url https://www.example.com    # plus the live favicon and leak probe
shipgates robots-template --private /admin,/api/ --sitemap https://www.example.com/sitemap.xml > public/robots.txt
```

From a clone, try it on the bundled fixtures: `python -m shipgates check examples/broken-site` (10 failures) and `examples/good-site` (passes).

### In GitHub Actions

```yaml
- uses: tj-nova-labs/ship-gates@v0.1.0
  with:
    dir: public
```

## Design rules

- **Stdlib only**, Python 3.9+, Linux / macOS / Windows.
- **A check that cannot decide says so.** "Undecidable" is never reported as "clean".
- **Every check has a failing fixture** in `tests/`; the test suite is also run with each check deliberately broken to make sure it notices.
- Live probes are GET-only, one request per path, with an identifying User-Agent. Probe only sites you own or are allowed to test.

## How it compares

[lychee](https://github.com/lycheeverse/lychee) and [linkinator](https://github.com/JustinBeckwith/linkinator) are thorough link checkers; [gitleaks](https://github.com/gitleaks/gitleaks) and [trufflehog](https://github.com/trufflesecurity/trufflehog) find secrets in git history. ship-gates sits at the moment before upload: is the **publish folder** itself clean, are the icons and robots.txt right, and is the **live** site exposing files despite a catch-all route.

## License

MIT. 中文说明见 [README.zh-CN.md](README.zh-CN.md).

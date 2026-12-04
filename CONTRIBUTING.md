# Contributing

Every check in ship-gates exists because a real site shipped with that problem. To add one:

1. Write the failing fixture first (`tests/test_shipgates.py` builds a good site and a broken site), then the check.
2. Break the check on purpose and confirm the test fails: a check that passes everything is worse than no check.
3. Stdlib only, Python 3.9+, works on Linux, macOS and Windows.
4. Messages say what is wrong *and* why it matters (who requests `/favicon.ico`, which crawler applies the first matching rule).
5. Live probes must stay polite: GET only, one request per path, a clear User-Agent.

Wanted: sitemap and canonical checks, `hreflang` validation, a JSON output mode, more leak signatures.

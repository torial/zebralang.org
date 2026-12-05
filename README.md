# zebralang.org

The website for the Zebra programming language: one static page, no build step, no
external resources.

| file | what it is |
|---|---|
| `index.html` | the page |
| `style.css` | all styling; light and dark follow `prefers-color-scheme` |
| `site.js` | syntax colouring for Zebra code, the install tabs, copy buttons |
| `favicon.svg` | the mark: a Z on a striped tile |
| `CNAME` | `zebralang.org`, for GitHub Pages |
| `tools/check_examples.py` | compiles every example on the page and compares it with the page |

## The examples are checked, not trusted

Every Zebra program on the page is a `<pre data-check="KIND" data-file="NAME.zbr">` block,
and the script compiles it:

| `data-check` | what must hold |
|---|---|
| `ok` | `zebra --check-full` succeeds (front end and Zig analysis; nothing runs) |
| `run` | the program builds and runs, exits with `data-rc` (default 0), and prints exactly the `<pre data-out="NAME.zbr">` block |
| `reject` | `zebra -c` fails, and its output contains every line of the `data-out` block |

```
python -I tools/check_examples.py --zebra path/to/zebra
```

It exits 0 when every example matches, 1 naming each mismatch, and 2 when it cannot vouch
for itself: before reading the page it runs four planted examples that must fail (a program
that does not compile marked `ok`, a wrong output marked `run`, a valid program marked
`reject`, a diagnostic the compiler does not print), and it refuses if any of them passes or
if the page yields fewer than 8 examples (what a broken parse looks like).

Two normalisations, both on the `run` comparison: a panic line on stderr is appended to
stdout with its thread id removed (`thread 6892 panic: x` reads `panic: x` on the page),
and trailing whitespace is ignored. Nothing else is.

**Run it before publishing and after every Zebra release.** The page states what the
compiler prints, word for word, so a reworded diagnostic makes the page wrong. As of this
writing the examples were checked against a development build (`1.0.0-dev`), not the 0.9.0
release the page names; see Concerns.

The commands in the Install section (`irm ... | iex`, `curl ... | sh`, `zig build`) are
not run by the script.

## Writing rules the page follows

- Every claim about Zebra is one the repository can back: release facts from the release
  page, the testing line from the 0.9.0 daily tier recorded in the compiler repo's
  `CLAUDE.md`, the backend line from `install/README-INSTALL.md`. Speed and safety are not
  claimed, because they have not been measured against anything.
- No external fonts, scripts or images, so the page has no third-party requests.
- Monospace text has ligatures turned off. Cascadia Code (the Windows default monospace)
  draws `>=` and `!=` as single glyphs, and a reader typing from the screen would type a
  character Zebra does not have. `pre` uses `font-size`/`line-height`, not the `font`
  shorthand, because the shorthand resets `font-variant-ligatures` to `normal`.
- `site.js` colours keywords from `docs/SURFACE.md`'s list as of 0.9.0. A keyword added
  later is shown uncoloured until the list in `site.js` is updated; nothing else breaks.

## Preview locally

```
python -m http.server 8765 --directory .
```

then open `http://127.0.0.1:8765/`.

## Hosting

GitHub Pages, from the root of `master` in `torial/zebralang.org` (enabled 2026-12-05).
Every push to `master` republishes the site. The `CNAME` file names the custom domain, so
`torial.github.io/zebralang.org` redirects to `zebralang.org`. **That means the site can
only be reached once the domain's DNS points at GitHub:**

| record | name | value |
|---|---|---|
| A | `@` | `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153` |
| AAAA (optional) | `@` | `2606:50c0:8000::153`, `2606:50c0:8001::153`, `2606:50c0:8002::153`, `2606:50c0:8003::153` |
| CNAME | `www` | `torial.github.io` |

On 2026-12-05 the apex resolved to `66.223.49.32` (not GitHub) and `www` was a CNAME to the
apex. Once DNS has moved, tick "Enforce HTTPS" in the repository's Pages settings; GitHub
issues the certificate itself. Verifying the domain under the account's Pages settings
stops another account from claiming it.

Nothing runs `tools/check_examples.py` on push yet. A workflow that installs the latest
release and runs it would make the tour's "every program was compiled" true on every
change rather than on the day it was written.

## Concerns

- **The examples were run against a development compiler, not 0.9.0.** `zebra 1.0.0-dev`
  built from `main`; the page says 0.9.0. The 0.9.0 tag's source (`v0.9.0_zig0.17`) was then
  searched for everything the page quotes or names: all four diagnostic texts, the
  `require failed at <file>:<line>:` panic, `--check-full`, `--turbo`, `tryInt`,
  `catch |e| e.message`, `zebra up`, the install one-liners, and `examples/counter.zbr`
  (identical) are present. `--emit-exe` was not -- it arrived after 0.9.0 -- and was taken
  off the page. What a search cannot confirm is the line:column of each diagnostic and the
  exit codes; only running the checker against a 0.9.0 binary does. Do that before the
  page goes live.
- **The status section is dated.** The version, the release month and the test-run counts
  are 0.9.0's and must be edited by hand at the next release. Nothing checks them.
- **The install commands are not tested here.** They are copied from the compiler repo's
  `install/README-INSTALL.md`; if that changes, this page does not follow.
- **Platform detection on the install tabs is a guess** from `navigator.platform`. A wrong
  guess shows the other tab first; all three remain one click away.

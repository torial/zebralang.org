# zebralang.org

The website for the Zebra programming language: four static pages, no build step, no
external resources.

| file | what it is |
|---|---|
| `index.html` | the home page: tour, feature list, diagnostics, GUI, status, install |
| `python.html` | Zebra for Python programmers: Python/Zebra pairs checked to print the same |
| `why.html` | what Zebra is for and not for, the UNGIT rule its tools follow, its heritage, acknowledgements (prose, no examples) |
| `ai.html` | Made with AI: how the language was built, by whom, and how mistakes are handled (prose, no examples) |
| `style.css` | all styling; light and dark follow `prefers-color-scheme` |
| `site.js` | syntax colouring for Zebra code, the install tabs, copy buttons |
| `favicon.svg` | the mark: a Z on a striped tile |
| `img/` | the mascot: `zebra.webp` (the home page hero) and `zebra-<pose>.webp`, cut-outs on transparent backgrounds placed beside section headings (decorative, `alt=""`, hidden below 900 px). Drawn on a Tiiny Pocket Lab with Z-Image-Turbo and FLUX.2-klein-4B, recoloured and cut out locally |
| `CNAME` | `zebralang.org`, for GitHub Pages |
| `tools/check_examples.py` | compiles every example on every page and compares it with the page |
| `.github/workflows/examples.yml` | runs the checker against the latest release, Linux and Windows |

## The examples are checked, not trusted

Every program on a page is a `<pre data-check="KIND" data-file="NAME">` block, and the
script runs it. It checks every `*.html` git tracks, and each page declares how many
examples it holds (`<meta name="checked-examples" content="N">`, 0 for prose); a page
without the declaration, or with a different count, is refused, so a block that stops
being recognised cannot quietly drop out.

| `data-check` | what must hold |
|---|---|
| `ok` | `zebra --check-full` succeeds (front end and Zig analysis; nothing runs) |
| `run` | the program builds and runs, exits with `data-rc` (default 0), and prints exactly the `<pre data-out="NAME.zbr">` block |
| `reject` | `zebra -c` fails, and its output contains every line of the `data-out` block |
| `test` | `zebra test` exits with `data-rc`, and its `RUN:`/`PASS:`/`FAIL:` lines and summary equal the `data-out` block |
| `python` | a `.py` program, run with Python 3, prints the `data-out` block named by `data-expect` (its Zebra twin's, on the Python page) |

```
python -I tools/check_examples.py --zebra path/to/zebra
```

It exits 0 when every example matches, 1 naming each mismatch (with what the compiler
printed instead), and 2 when it cannot vouch for itself: before reading the pages it runs
six planted examples that must fail (a program that does not compile marked `ok`, a wrong
output marked `run`, a valid program marked `reject`, a diagnostic the compiler does not
print, a wrong test failure, a wrong Python output), and it refuses if any of them passes,
if a page's count differs from its declaration, or if all pages together hold fewer than 8.

`--release-must-match` (CI uses it) also fails a page whose
`<meta name="zebra-release" content="0.9.0">` names a release other than the compiler's.

Two normalisations, both on the `run` comparison: a panic line on stderr is appended to
stdout with its thread id removed (`thread 6892 panic: x` reads `panic: x` on the page),
and trailing whitespace is ignored. Nothing else is.

**CI runs it against the latest release**, on Linux and Windows, on every push and pull
request, and every Monday (a release can reword a diagnostic without anyone touching the
site). The pages show what **the release** prints. Run against a development compiler, some
examples can differ: on 2026-12-05 `errors_bad` did, because the development compiler adds a
column to that diagnostic. That is expected; CI is the authority.

The script does not run the Install section's commands; CI runs two of them (see
Concerns).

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

The domain has an Epik hosting plan, so the records that are served are the ones in that
plan's **cPanel Zone Editor**, not on Epik's domain page (which applies only with Epik's
`ns3`/`ns4` nameservers). They were set there on 2026-12-05. The MX record still names
`zebralang.org`, which now points at GitHub: mail to the domain will not arrive until MX
points at a mail host (for example `mail.zebralang.org` as an A record to the hosting
plan's `66.223.49.32`). Once DNS has moved, tick "Enforce HTTPS" in the repository's Pages settings; GitHub
issues the certificate itself. Verifying the domain under the account's Pages settings
stops another account from claiming it.

**Work on a branch and merge to `master` only when CI is green**: a push to `master` is
live within a minute, before CI can say anything. The workflow's first run, on
2026-12-05, found two examples on the published page that 0.9.0 does not compile as shown
(a `map` on `filter`'s result, and a diagnostic's column); both were fixed before merging.

## Concerns

- **Python programs are checked with Python 3.11 locally and 3.12 in CI.** The pairs use
  nothing version-specific, but a future Python could change one (none of them print a
  float that would).
- **The feature list is not checked by the script.** Each item was taken from 0.9.0's
  derived `docs/SURFACE.md` and its reference section; a release that removes one does not
  turn anything red.
- **The status section is dated.** The version, the release month and the test-run counts
  are 0.9.0's. CI fails when the latest release is no longer 0.9.0 (the `zebra-release`
  meta), which is the signal to edit them; the counts themselves are not checked.
- **Two of the three install commands are tested.** CI installs with the page's
  `install.sh` (Linux) and `install.ps1` (Windows) one-liners on every run. The
  from-source `zig build` and macOS are not exercised.
- **Platform detection on the install tabs is a guess** from `navigator.platform`. A wrong
  guess shows the other tab first; all three remain one click away.

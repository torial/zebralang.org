"""Compile every Zebra example on the site and compare it with what the page shows.

Usage:  python -I tools/check_examples.py [--zebra PATH] [--python PATH]
                                          [--release-must-match] [page.html ...]

--release-must-match (used by CI, which installs the latest release): a page carrying
<meta name="zebra-release" content="0.9.0"> fails unless `zebra --version` names that
release, so the status facts cannot silently describe an older one.

With no pages named, it checks every *.html file git tracks in this repository, so a new
page cannot be left out by accident. Each page must declare how many examples it holds:

    <meta name="checked-examples" content="N">

and the count found must equal N (0 is allowed, for a page of prose). A page with no
declaration is refused. The declared count is what catches a block that stopped being
recognised -- a typo in an attribute, or a broken parse -- which would otherwise just
make the page shorter and still pass.

Each example is a <pre ... data-check="KIND" data-file="NAME"><code>...</code></pre>.
KIND is one of:
  ok      `zebra --check-full` must succeed (front end and Zig analysis; nothing runs)
  run     the program is built and run; its exit code must be data-rc (default 0) and
          what it prints must equal the <pre data-out="NAME"> block on the page
  reject  `zebra -c` must FAIL, and its output must contain every line of the page's
          data-out block (the diagnostic the page claims the compiler prints)
  test    `zebra test NAME` is run; its exit code must be data-rc (default 0), and its
          RUN:/PASS:/FAIL: lines and its "N passed" summary must equal the data-out block
  python  a Python program (NAME.py), run with the Python given by --python; its output
          must equal the data-out block named by data-expect -- normally the Zebra
          program beside it, so a side-by-side pair is checked to print the same thing

The file is written under its data-file name so the diagnostics' file:line:col match.
For `run`, the compared text is the program's stdout plus any `panic:` line from stderr,
with the thread id removed ("thread 6892 panic: x" -> "panic: x"), since that varies.
Everything else the compiler prints on stderr (its progress lines, `note:` lines) is
left out of every comparison, and the pages say so.

Before checking the pages, the script checks itself: one planted example of each kind
that must FAIL. If a control passes, the checker cannot see failures, and it exits 2
without judging the pages.

Exit: 0 all examples match, 1 a mismatch (each named), 2 the checker itself is unsound.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from html.parser import HTMLParser

MIN_TOTAL = 8          # across all pages; fewer means the parse, not the site, is broken
TIMEOUT = 300
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


class Blocks(HTMLParser):
    """Collect checkable code blocks, their expected-output blocks and the declared count."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.examples = []   # (kind, file, rc, source, expect)
        self.outputs = {}    # file -> text
        self.declared = None
        self.release = None
        self._cur = None     # ("code", attrs) or ("out", file)
        self._buf = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and a.get("name") == "checked-examples":
            self.declared = int(a.get("content", "-1"))
            return
        if tag == "meta" and a.get("name") == "zebra-release":
            self.release = a.get("content", "")
            return
        if tag != "pre":
            return
        if "data-check" in a:
            self._cur = ("code", a)
            self._buf = []
        elif "data-out" in a:
            self._cur = ("out", a["data-out"])
            self._buf = []

    def handle_data(self, data):
        if self._cur is not None:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if tag != "pre" or self._cur is None:
            return
        text = "".join(self._buf)
        kind, val = self._cur
        if kind == "code":
            name = val.get("data-file", "")
            self.examples.append((val["data-check"], name, int(val.get("data-rc", "0")),
                                  text, val.get("data-expect", name)))
        else:
            if val in self.outputs:
                raise SystemExit("check_examples: two output blocks for %s" % val)
            self.outputs[val] = text
        self._cur = None


def norm_lines(text):
    return [ln.rstrip() for ln in text.strip("\n").split("\n")]


def run(cmd, cwd):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=TIMEOUT)
    return p.returncode, p.stdout, p.stderr


def compare(got, want):
    """None if the line lists are equal, else the first differing line."""
    if got == want:
        return None
    for i in range(max(len(got), len(want))):
        g = got[i] if i < len(got) else "<missing>"
        w = want[i] if i < len(want) else "<missing>"
        if g != w:
            return "output line %d: printed %r, page shows %r" % (i + 1, g, w)
    return None


def first_error(err):
    """The line that says why a build or run failed: the first `error`/`panic` line,
    else the last stderr line. The last line alone is often a `note:`, which hides it."""
    lines = [ln.strip() for ln in err.splitlines() if ln.strip()]
    hit = next((ln for ln in lines if "error" in ln or "panic" in ln), None)
    return hit or (lines[-1] if lines else "(no stderr)")


TEST_LINE = re.compile(r"^(RUN: |PASS: |FAIL: |\d+ passed)")


def check_one(tools, kind, name, want_rc, source, expected, work):
    """Return None if the example matches the page, else a one-line reason."""
    zebra, python = tools
    want_ext = ".py" if kind == "python" else ".zbr"
    if not name.endswith(want_ext):
        return "data-file must name a %s file" % want_ext
    if kind in ("run", "reject", "test", "python") and expected is None:
        return "no data-out block to compare %s with" % name
    d = tempfile.mkdtemp(dir=work)
    with open(os.path.join(d, name), "w", encoding="utf-8", newline="\n") as f:
        f.write(source if source.endswith("\n") else source + "\n")

    if kind == "ok":
        rc, out, err = run([zebra, "--check-full", name], d)
        if rc != 0:
            first = next((ln for ln in (out + err).splitlines() if "error" in ln), "(no error line)")
            return "--check-full failed (rc=%d): %s" % (rc, first.strip())
        return None

    if kind == "reject":
        rc, out, err = run([zebra, "-c", name], d)
        if rc == 0:
            return "-c ACCEPTED a program the page says is refused"
        got = out + err
        for line in norm_lines(expected):
            if line and line not in got:
                printed = [ln.strip() for ln in got.splitlines() if "error" in ln]
                return "diagnostic not printed: %r; the compiler printed: %s" % (
                    line, " | ".join(printed) or "(no error line)")
        return None

    if kind == "run":
        rc, out, err = run([zebra, name], d)
        panics = [re.sub(r"^thread \d+ ", "", ln.strip())
                  for ln in err.splitlines() if " panic: " in ln or ln.startswith("panic: ")]
        got = norm_lines(out.rstrip("\n") + ("\n" + "\n".join(panics) if panics else ""))
        if rc != want_rc:
            tail = first_error(err)
            return "exit code %d, page says %d; stderr says: %s" % (rc, want_rc, tail)
        return compare(got, norm_lines(expected))

    if kind == "test":
        rc, out, err = run([zebra, "test", name], d)
        got = [ln.rstrip() for ln in (out + "\n" + err).splitlines() if TEST_LINE.match(ln)]
        if rc != want_rc:
            tail = first_error(err)
            return "exit code %d, page says %d; stderr says: %s" % (rc, want_rc, tail)
        if not got:
            return "zebra test printed no RUN/PASS/FAIL lines"
        want = [ln for ln in norm_lines(expected) if ln]
        return compare(got, want)

    if kind == "python":
        if not python:
            return "no Python to run it with (pass --python PATH)"
        rc, out, err = run([python, "-I", name], d)
        if rc != want_rc:
            tail = first_error(err)
            return "python exit code %d, page says %d; stderr says: %s" % (rc, want_rc, tail)
        return compare(norm_lines(out), norm_lines(expected))

    return "unknown data-check kind %r" % kind


CONTROLS = [
    # (kind, file, rc, source, expected) -- each MUST be reported as a mismatch.
    ("ok", "ctl_ok.zbr", 0, "def main()\n    print(undefined_name)\n", None),
    ("run", "ctl_run.zbr", 0, "def main()\n    print(41)\n", "42"),
    ("reject", "ctl_reject.zbr", 0, "def main()\n    print(1)\n", "error: anything"),
    ("reject", "ctl_reject_msg.zbr", 0, "def main()\n    print(nope)\n",
     "ctl_reject_msg.zbr:2:11: error: a message the compiler does not print"),
    ("test", "ctl_test.zbr", 1, "def test_a()\n    assert 1 + 1 == 3\n",
     "RUN: test_a\nFAIL: test_a: a failure message the compiler does not print\n\n0 passed, 1 failed"),
    ("python", "ctl_py.py", 0, "print(41)\n", "42"),
]


def tracked_pages():
    """Every *.html git tracks here. Refuses rather than falling back to a directory glob,
    which would also pick up an untracked scratch page nobody else has."""
    p = subprocess.run(["git", "-C", ROOT, "ls-files", "*.html"],
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise SystemExit("check_examples: cannot list tracked pages (not a git checkout?): "
                         + p.stderr.strip())
    return [os.path.join(ROOT, f) for f in p.stdout.split()]


def main():
    args = sys.argv[1:]
    zebra = os.environ.get("ZEBRA") or shutil.which("zebra")
    python = os.environ.get("PYTHON") or sys.executable
    release_must_match = "--release-must-match" in args
    if release_must_match:
        args.remove("--release-must-match")
    for flag in ("--zebra", "--python"):
        if flag in args:
            i = args.index(flag)
            if flag == "--zebra":
                zebra = args[i + 1]
            else:
                python = args[i + 1]
            del args[i:i + 2]
    pages = args or tracked_pages()
    if not zebra or not os.path.exists(zebra):
        print("check_examples: no zebra compiler (pass --zebra PATH or set ZEBRA)")
        return 2
    tools = (zebra, python)
    ver = subprocess.run([zebra, "--version"], capture_output=True, text=True).stdout.strip()
    pyver = subprocess.run([python, "--version"], capture_output=True, text=True).stdout.strip()
    print("check_examples: compiler %s (%s)" % (zebra, ver or "version unknown"))
    print("check_examples: python %s (%s)" % (python, pyver or "version unknown"))

    work = tempfile.mkdtemp(prefix="zbrsite-")
    try:
        # Controls first: a checker that cannot fail must not judge the pages.
        for kind, name, rc, src, exp in CONTROLS:
            if check_one(tools, kind, name, rc, src, exp, work) is None:
                print("check_examples: CONTROL %s (%s) was not caught -- the checker "
                      "cannot see this failure; refusing to judge the pages" % (name, kind))
                return 2
        print("check_examples: %d controls caught" % len(CONTROLS))

        failures, total = 0, 0
        for page in pages:
            p = Blocks()
            with open(page, encoding="utf-8") as f:
                p.feed(f.read())
            n = len(p.examples)
            label = os.path.relpath(page, ROOT)
            if p.declared is None:
                print("check_examples: %s declares no <meta name=\"checked-examples\"> -- "
                      "refusing (say how many examples it holds, 0 for none)" % label)
                return 2
            if n != p.declared:
                print("check_examples: %s declares %d examples and %d were found -- a block "
                      "was added, removed, or stopped being recognised" % (label, p.declared, n))
                return 2
            total += n
            print("%s: %d examples" % (label, n))
            if release_must_match and p.release is not None:
                if not re.search(r"\b%s\b" % re.escape(p.release), ver):
                    print("  FAIL   %s says Zebra %s, the compiler is %r -- the page's "
                          "release facts are stale" % (label, p.release, ver))
                    failures += 1
            names = [e[1] for e in p.examples]
            dups = sorted({x for x in names if names.count(x) > 1})
            if dups:
                print("check_examples: duplicate data-file names: %s" % ", ".join(dups))
                return 2
            used = set(names) | {e[4] for e in p.examples}
            orphans = sorted(set(p.outputs) - used)
            if orphans:
                print("check_examples: output blocks with no example: %s" % ", ".join(orphans))
                failures += len(orphans)
            for kind, name, rc, src, expect in p.examples:
                why = check_one(tools, kind, name, rc, src, p.outputs.get(expect), work)
                print("  %-6s %-6s %s%s" % ("PASS" if why is None else "FAIL", kind, name,
                                            "" if why is None else "  -- " + why))
                failures += why is not None
        if total < MIN_TOTAL:
            print("check_examples: %d examples across %d pages, under the floor of %d -- "
                  "refusing (a broken parse looks like this)" % (total, len(pages), MIN_TOTAL))
            return 2
        print("check_examples: %d examples on %d pages, %d failed" % (total, len(pages), failures))
        return 1 if failures else 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())

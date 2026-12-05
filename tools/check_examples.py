"""Compile every Zebra example on the site and compare it with what the page shows.

Usage:  python -I tools/check_examples.py [--zebra PATH] [page.html ...]

Each example is a <pre ... data-check="KIND" data-file="NAME.zbr"><code>...</code></pre>.
KIND is one of:
  ok      `zebra --check-full` must succeed (front end and Zig analysis; nothing runs)
  run     the program is built and run; its exit code must be data-rc (default 0) and
          what it prints must equal the <pre data-out="NAME.zbr"> block on the page
  reject  `zebra -c` must FAIL, and its output must contain every line of the page's
          data-out block (the diagnostic the page claims the compiler prints)

The file is written under its data-file name so the diagnostics' file:line:col match.
For `run`, the compared text is the program's stdout plus any `panic:` line from stderr,
with the thread id removed ("thread 6892 panic: x" -> "panic: x"), since that varies.

Before checking the page, the script checks itself: one planted example of each kind
that must FAIL. If a control passes, the checker cannot see failures, and it exits 2
without judging the page. It also refuses (exit 2) if the page has fewer examples than
MIN_BLOCKS, which is what a broken HTML parse looks like.

Exit: 0 all examples match, 1 a mismatch (each named), 2 the checker itself is unsound.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from html.parser import HTMLParser

MIN_BLOCKS = 8
TIMEOUT = 300


class Blocks(HTMLParser):
    """Collect checkable code blocks and their expected-output blocks."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.examples = []   # (kind, file, rc, source)
        self.outputs = {}    # file -> text
        self._cur = None     # ("code", attrs) or ("out", file)
        self._buf = []

    def handle_starttag(self, tag, attrs):
        if tag != "pre":
            return
        a = dict(attrs)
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
            self.examples.append((val["data-check"], val.get("data-file", ""),
                                  int(val.get("data-rc", "0")), text))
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


def check_one(zebra, kind, name, want_rc, source, expected, work):
    """Return None if the example matches the page, else a one-line reason."""
    if not name.endswith(".zbr"):
        return "data-file must name a .zbr file"
    if kind in ("run", "reject") and expected is None:
        return "no data-out block for %s" % name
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
                return "diagnostic not printed: %r" % line
        return None

    if kind == "run":
        rc, out, err = run([zebra, name], d)
        panics = [re.sub(r"^thread \d+ ", "", ln.strip())
                  for ln in err.splitlines() if " panic: " in ln or ln.startswith("panic: ")]
        got = norm_lines(out.rstrip("\n") + ("\n" + "\n".join(panics) if panics else ""))
        want = norm_lines(expected)
        if rc != want_rc:
            tail = (err.strip().splitlines() or ["(no stderr)"])[-1]
            return "exit code %d, page says %d; last stderr line: %s" % (rc, want_rc, tail)
        if got != want:
            for i in range(max(len(got), len(want))):
                g = got[i] if i < len(got) else "<missing>"
                w = want[i] if i < len(want) else "<missing>"
                if g != w:
                    return "output line %d: printed %r, page shows %r" % (i + 1, g, w)
        return None

    return "unknown data-check kind %r" % kind


CONTROLS = [
    # (kind, file, rc, source, expected) -- each MUST be reported as a mismatch.
    ("ok", "ctl_ok.zbr", 0, "def main()\n    print(undefined_name)\n", None),
    ("run", "ctl_run.zbr", 0, "def main()\n    print(41)\n", "42"),
    ("reject", "ctl_reject.zbr", 0, "def main()\n    print(1)\n", "error: anything"),
    ("reject", "ctl_reject_msg.zbr", 0, "def main()\n    print(nope)\n",
     "ctl_reject_msg.zbr:2:11: error: a message the compiler does not print"),
]


def main():
    args = sys.argv[1:]
    zebra = os.environ.get("ZEBRA") or shutil.which("zebra")
    if "--zebra" in args:
        i = args.index("--zebra")
        zebra = args[i + 1]
        del args[i:i + 2]
    pages = args or [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")]
    if not zebra or not os.path.exists(zebra):
        print("check_examples: no zebra compiler (pass --zebra PATH or set ZEBRA)")
        return 2
    ver = subprocess.run([zebra, "--version"], capture_output=True, text=True).stdout.strip()
    print("check_examples: compiler %s (%s)" % (zebra, ver or "version unknown"))

    work = tempfile.mkdtemp(prefix="zbrsite-")
    try:
        # Controls first: a checker that cannot fail must not judge the page.
        for kind, name, rc, src, exp in CONTROLS:
            if check_one(zebra, kind, name, rc, src, exp, work) is None:
                print("check_examples: CONTROL %s (%s) was not caught -- the checker "
                      "cannot see this failure; refusing to judge the page" % (name, kind))
                return 2
        print("check_examples: %d controls caught" % len(CONTROLS))

        failures, total = 0, 0
        for page in pages:
            p = Blocks()
            with open(page, encoding="utf-8") as f:
                p.feed(f.read())
            n = len(p.examples)
            total += n
            if n < MIN_BLOCKS:
                print("check_examples: %s has %d examples, under the floor of %d -- "
                      "refusing (a broken parse looks like this)" % (page, n, MIN_BLOCKS))
                return 2
            names = [e[1] for e in p.examples]
            dups = sorted({x for x in names if names.count(x) > 1})
            if dups:
                print("check_examples: duplicate data-file names: %s" % ", ".join(dups))
                return 2
            orphans = sorted(set(p.outputs) - set(names))
            if orphans:
                print("check_examples: output blocks with no example: %s" % ", ".join(orphans))
                failures += len(orphans)
            for kind, name, rc, src in p.examples:
                why = check_one(zebra, kind, name, rc, src, p.outputs.get(name), work)
                print("  %-6s %-6s %s%s" % ("PASS" if why is None else "FAIL", kind, name,
                                            "" if why is None else "  -- " + why))
                failures += why is not None
        print("check_examples: %d examples, %d failed" % (total, failures))
        return 1 if failures else 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())

// zebralang.org: syntax colouring, install tabs, copy buttons. No dependencies.
(function () {
  "use strict";

  // docs/SURFACE.md's 69 keywords as of 0.9.0, plus `old` (contract-only) and `str`
  // (a builtin type name, coloured with int/float/bool, which are keywords).
  var KEYWORDS = new Set((
    "adds allocate and as assert bool branch break capture catch char class const continue cue " +
    "def else ensure enum except export exposing extend extern false filter float for if " +
    "implements implies in int interface invariant is mixin namespace nil not on or orelse pass " +
    "print private public raise require return sig static struct test this throws to true try " +
    "type uint union use using var where while with yield old str"
  ).split(" "));

  function esc(s) {
    return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function span(cls, text) {
    return '<span class="tok-' + cls + '">' + esc(text) + "</span>";
  }

  // Code outside strings and comments: keywords, types, numbers.
  function plain(text) {
    return text.replace(/[A-Za-z_][A-Za-z0-9_]*|\d+(?:\.\d+)?|[^A-Za-z_\d]+/g, function (t) {
      if (/^\d/.test(t)) return span("num", t);
      if (KEYWORDS.has(t)) return span("kw", t);
      if (/^[A-Z]/.test(t)) return span("type", t);
      return esc(t);
    });
  }

  // A string literal; ${...} interpolations are coloured as code.
  function str(text) {
    var out = "", i = 0;
    while (i < text.length) {
      var j = text.indexOf("${", i);
      if (j < 0) { out += span("str", text.slice(i)); break; }
      var k = text.indexOf("}", j);
      if (k < 0) { out += span("str", text.slice(i)); break; }
      out += span("str", text.slice(i, j + 2)) + plain(text.slice(j + 2, k)) + span("str", "}");
      i = k + 1;
    }
    return out;
  }

  function highlight(src) {
    var out = "", i = 0, n = src.length, start = 0;
    function flush(to) { if (to > start) out += plain(src.slice(start, to)); }
    while (i < n) {
      var c = src[i];
      if (c === "#") {
        flush(i);
        var e = src.indexOf("\n", i);
        if (e < 0) e = n;
        out += span("com", src.slice(i, e));
        i = start = e;
      } else if (c === '"') {
        flush(i);
        var j = i + 1;
        while (j < n && src[j] !== '"' && src[j] !== "\n") j += (src[j] === "\\") ? 2 : 1;
        j = Math.min(j + 1, n);
        out += str(src.slice(i, j));
        i = start = j;
      } else {
        i++;
      }
    }
    flush(n);
    return out;
  }

  document.querySelectorAll("pre.zbr > code").forEach(function (el) {
    el.innerHTML = highlight(el.textContent);
  });

  // ---- Python, for the side-by-side pairs on the From Python page, in the same colours.
  // `self` and the common builtins are coloured as keywords, as Zebra's `this` and `print` are.
  var PY_KEYWORDS = new Set((
    "False None True and as assert async await break class continue def del elif else except " +
    "finally for from global if import in is lambda nonlocal not or pass raise return try while " +
    "with yield self print len range int str float bool list dict set tuple sorted sum min max " +
    "abs enumerate zip isinstance super"
  ).split(" "));

  function pyPlain(text) {
    return text.replace(/[A-Za-z_][A-Za-z0-9_]*|\d+(?:\.\d+)?|[^A-Za-z_\d]+/g, function (t) {
      if (/^\d/.test(t)) return span("num", t);
      if (PY_KEYWORDS.has(t)) return span("kw", t);
      if (/^[A-Z]/.test(t)) return span("type", t);
      return esc(t);
    });
  }

  // Where a string literal that opens at `i` (after its prefix) closes: past its last quote.
  function pyStringEnd(src, i, q) {
    var n = src.length, j = i + q.length;
    while (j < n) {
      if (src[j] === "\\") { j += 2; continue; }
      if (q.length === 1 && src[j] === "\n") return j;
      if (src.substr(j, q.length) === q) return j + q.length;
      j++;
    }
    return n;
  }

  // An f-string: {expr} is code (it may hold strings of its own), {{ and }} are text.
  function pyFString(text, bodyStart, bodyEnd) {
    var out = span("str", text.slice(0, bodyStart)), i = bodyStart, s = bodyStart;
    while (i < bodyEnd) {
      var c = text[i];
      if ((c === "{" || c === "}") && text[i + 1] === c) { i += 2; continue; }
      if (c !== "{") { i++; continue; }
      out += span("str", text.slice(s, i + 1));
      var depth = 1, j = i + 1;
      while (j < bodyEnd && depth > 0) {
        var d = text[j];
        if (d === "'" || d === '"') { j = pyStringEnd(text, j, d); continue; }
        if (d === "{" || d === "(" || d === "[") depth++;
        else if (d === "}" || d === ")" || d === "]") depth--;
        if (depth > 0) j++;
      }
      out += pyHighlight(text.slice(i + 1, j));
      if (j < bodyEnd) out += span("str", "}");
      i = s = j + 1;
    }
    return out + span("str", text.slice(Math.min(s, text.length)));
  }

  function pyHighlight(src) {
    var out = "", i = 0, n = src.length, start = 0;
    function flush(to) { if (to > start) out += pyPlain(src.slice(start, to)); }
    while (i < n) {
      var c = src[i];
      var lit = (i === 0 || !/[A-Za-z0-9_]/.test(src[i - 1])) &&
        /^([rRbBuUfF]{0,2})("""|'''|"|')/.exec(src.slice(i, i + 5));
      if (c === "#") {
        flush(i);
        var e = src.indexOf("\n", i);
        if (e < 0) e = n;
        out += span("com", src.slice(i, e));
        i = start = e;
      } else if (lit) {
        flush(i);
        var q = lit[2], body = i + lit[1].length, end = pyStringEnd(src, body, q);
        var text = src.slice(i, end);
        if (/[fF]/.test(lit[1])) {
          var closeLen = (end > body + q.length && src.substr(end - q.length, q.length) === q) ? q.length : 0;
          out += pyFString(text, lit[1].length + q.length, text.length - closeLen);
        } else {
          out += span("str", text);
        }
        i = start = end;
      } else {
        i++;
      }
    }
    flush(n);
    return out;
  }

  document.querySelectorAll("pre.py > code").forEach(function (el) {
    el.innerHTML = pyHighlight(el.textContent);
  });

  // Install tabs.
  var tabs = document.querySelectorAll(".tabs [role=tab]");
  tabs.forEach(function (tab) {
    tab.addEventListener("click", function () {
      tabs.forEach(function (t) { t.setAttribute("aria-selected", t === tab ? "true" : "false"); });
      document.querySelectorAll(".tab-panel").forEach(function (p) {
        p.hidden = p.getAttribute("data-panel") !== tab.getAttribute("data-tab");
      });
    });
  });
  // Start on the visitor's platform when it is one we can tell.
  var ua = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || "";
  if (!/win/i.test(ua) && /mac|linux|x11|iphone|android/i.test(ua)) {
    var unix = document.querySelector('.tabs [data-tab="unix"]');
    if (unix) unix.click();
  }

  // Copy buttons on shell commands.
  document.querySelectorAll("pre.cmd").forEach(function (pre) {
    if (!navigator.clipboard) return;
    var btn = document.createElement("button");
    btn.className = "copy";
    btn.type = "button";
    btn.textContent = "Copy";
    btn.addEventListener("click", function () {
      navigator.clipboard.writeText(pre.querySelector("code").textContent).then(function () {
        btn.textContent = "Copied";
        setTimeout(function () { btn.textContent = "Copy"; }, 1500);
      }, function () {
        btn.textContent = "Select and copy";
      });
    });
    pre.appendChild(btn);
  });

  // The narrow-screen menu: the button opens and closes the site links; choosing one, or
  // pressing Escape, closes it again.
  var top = document.querySelector(".top");
  var menuBtn = document.querySelector(".menu-btn");
  if (top && menuBtn) {
    var setOpen = function (open) {
      top.classList.toggle("open", open);
      menuBtn.setAttribute("aria-expanded", open ? "true" : "false");
    };
    menuBtn.addEventListener("click", function () { setOpen(!top.classList.contains("open")); });
    top.querySelectorAll("nav a").forEach(function (a) {
      a.addEventListener("click", function () { setOpen(false); });
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && top.classList.contains("open")) { setOpen(false); menuBtn.focus(); }
    });
  }
})();

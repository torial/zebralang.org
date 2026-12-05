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
})();

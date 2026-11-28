"""Add the "play build-up" button to model pages: it runs the layer slider from the first
to the last layer, so the model builds itself up. Idempotent (pages that have #tBuild are skipped).

    python3 -I add_buildup_play.py [--apply] PROJECT_DIR ...

Per project it patches pipeline/site_template.html, output/<Slug>/index.html, and every model page inside every zip
under output/ (also zips inside zips, e.g. the offline package in downloads/). Without --apply it only reports.
"""
import io
import os
import re
import sys
import zipfile

BUTTON = ('\n        <button class="chip" id="tBuild" type="button" aria-pressed="false" data-i18n="t_build">'
          '▶ Aufbau abspielen</button>')
SCRIPT = """<script>
/* play build-up: run the layer slider from the first to the last layer.
   Time-based: each frame shows the layer that belongs to the elapsed time, so the build takes about 9 s on any
   device; slow devices skip layers instead of taking minutes (a layer of a 100k-part model can take a while). */
(function () {
  var btn = document.getElementById("tBuild"), slider = document.getElementById("layer");
  if (!btn || !slider) return;
  var raf = 0;
  function stop() { cancelAnimationFrame(raf); raf = 0; btn.setAttribute("aria-pressed", "false"); }
  btn.addEventListener("click", function () {
    if (raf) { stop(); return; }
    var lo = +slider.min || 1, hi = +slider.max, dur = 9000, t0 = performance.now(), last = -1;
    if (!hi) return;
    btn.setAttribute("aria-pressed", "true");
    (function frame(now) {
      var n = Math.min(hi, lo + Math.floor((now - t0) / dur * (hi - lo + 1)));
      if (n !== last) { last = n; slider.value = n; slider.dispatchEvent(new Event("input", { bubbles: true })); }
      if (n < hi) raf = requestAnimationFrame(frame); else stop();
    })(t0);
  });
  slider.addEventListener("pointerdown", stop);              /* the visitor takes over */
})();
</script>
"""
ANCHOR = '<output id="layerOut" for="layer"></output>'
EN_RE = re.compile(r'(buildto:\s*"[^"]*",)')
OLD_SCRIPT_RE = re.compile(r'<script>\n/\* play build-up:.*?</script>\n', re.S)


def patch(text):
    """The patched page, or None when it already has the current button; raises if an anchor is missing.
    A page with an older version of the play script gets the current one."""
    if 'id="tBuild"' in text:
        m = OLD_SCRIPT_RE.search(text)
        if m and m.group(0) != SCRIPT:
            return text[:m.start()] + SCRIPT + text[m.end():]
        return None
    if text.count(ANCHOR) != 1:
        raise ValueError(f"slider output anchor found {text.count(ANCHOR)}x")
    if not EN_RE.search(text):
        raise ValueError("English text table (buildto) not found")
    i = text.rfind("</body>")
    if i < 0:
        raise ValueError("</body> not found")
    text = text[:i] + SCRIPT + text[i:]
    text = text.replace(ANCHOR, ANCHOR + BUTTON, 1)
    return EN_RE.sub(r'\1 t_build: "▶ Play build-up",', text, count=1)


def patch_zip(data):
    """Zip bytes with every page (*.html with the slider) given the current button, recursing into inner zips
    (e.g. the offline package downloads/*_paket.zip, whose page differs from the online one); (bytes, count)."""
    src = zipfile.ZipFile(io.BytesIO(data))
    out = io.BytesIO(); n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            b = src.read(info.filename)
            name = info.filename.lower()
            if name.endswith(".html"):
                try:
                    t = patch(b.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    t = None                     # not a model page (no slider) or not text: keep it
                if t is not None:
                    b = t.encode("utf-8"); n += 1
            elif name.endswith(".zip"):
                b2, k = patch_zip(b)
                if k:
                    b, n = b2, n + k
            zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            zi.compress_type = zipfile.ZIP_DEFLATED; zi.external_attr = info.external_attr
            dst.writestr(zi, b)
    return out.getvalue(), n


def main(argv):
    apply = "--apply" in argv
    for proj in [a for a in argv if a != "--apply"]:
        slug = os.path.basename(os.path.normpath(proj))
        print(f"== {slug}")
        tpl = os.path.join(proj, "pipeline", "site_template.html")
        page = os.path.join(proj, "output", slug, "index.html")
        for path in (tpl, page):
            if not os.path.exists(path):
                print(f"   missing: {os.path.relpath(path, proj)}"); continue
            old = open(path, encoding="utf-8").read()
            try:
                new = patch(old)
            except ValueError as e:
                print(f"   SKIP {os.path.relpath(path, proj)}: {e}"); continue
            if new is None:
                print(f"   already has it: {os.path.relpath(path, proj)}"); continue
            print(f"   patch: {os.path.relpath(path, proj)}")
            if apply:
                open(path, "w", encoding="utf-8").write(new)
        # every zip under output/ (website zip, offline package, nested copies), also when the page was done before
        for dp, _, fs in os.walk(os.path.join(proj, "output")):
            for f in fs:
                if f.lower().endswith(".zip"):
                    zp = os.path.join(dp, f)
                    data, k = patch_zip(open(zp, "rb").read())
                    if k:
                        print(f"   patch {k} page(s) in zip: {os.path.relpath(zp, proj)}")
                        if apply:
                            open(zp, "wb").write(data)
    if not apply:
        print("(dry run: add --apply to write)")


if __name__ == "__main__":
    main(sys.argv[1:])

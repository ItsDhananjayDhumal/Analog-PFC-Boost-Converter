"""
REPORT_V2.md -> ../share/REPORT_V2.pdf  (local only: Python-Markdown + latex2mathml -> HTML -> headless Chrome).
Two passes: the first PDF gives the page number of every heading, the second carries them in the contents list.
Usage: python make_report_pdf.py
"""
import html as H
import pathlib
import re
import subprocess
import tempfile

import markdown
import pymupdf
from latex2mathml.converter import convert

HERE = pathlib.Path(__file__).resolve().parent
SRC, OUT = HERE / "REPORT_V2.md", HERE.parent / "share" / "REPORT_V2.pdf"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
# Chrome gets its own profile folder (a running Chrome would otherwise swallow the job), and the SAME folder every run:
# in a brand-new profile Chrome tests whether the Windows password is blank, which Windows counts as one wrong password.
# Enough new profiles in a short time can lock the Windows account, so do not use mkdtemp() here.
# Don't run two copies of this script at the same time: they would share the folder.
PROFILE = pathlib.Path(tempfile.gettempdir()) / "pfc_chrome_report"

CSS = """
@page { size: A4; margin: 20mm 20mm 18mm 20mm; @bottom-center { content: counter(page); font: 9pt Cambria, serif; } }
@page cover { @bottom-center { content: ""; } }
@page land { size: A4 landscape; margin: 10mm 12mm 12mm 12mm; }
body { font: 11pt/1.42 Cambria, Georgia, serif; color: #111; margin: 0; }
.cover { page: cover; height: 245mm; display: flex; flex-direction: column; justify-content: center; text-align: center; }
.cover h1 { font-size: 25pt; line-height: 1.2; margin: 0 0 6mm; }
.cover .sub { font-size: 14pt; margin: 0 0 22mm; }
.cover p { margin: 2mm 0; }
.cover .status { margin: 24mm auto 0; width: 130mm; border: 1px solid #555; padding: 4mm; font-size: 10pt; }
h2 { font-size: 17pt; margin: 11mm 0 4mm; break-after: avoid; } h2.brk { margin-top: 0; break-before: page; }
h3 { font-size: 12.5pt; margin: 6mm 0 2mm; break-after: avoid; }
p { margin: 0 0 2.6mm; orphans: 3; widows: 3; }
ul, ol { margin: 0 0 3mm; padding-left: 7mm; } li { margin-bottom: 1mm; }
table { border-collapse: collapse; width: 100%; margin: 1mm 0 5mm; break-inside: avoid; font: 8.8pt/1.35 "Segoe UI", Arial, sans-serif; }
th, td { border-bottom: 1px solid #bbb; padding: 1.2mm 1.8mm; vertical-align: top; text-align: left; }
thead th { border-top: 1.5px solid #222; border-bottom: 1.5px solid #222; } tr { break-inside: avoid; }
p.tcap { margin: 4mm 0 1mm; font-size: 9.6pt; break-after: avoid; }
figure { margin: 4mm 0 5mm; text-align: center; break-inside: avoid; } figure img { max-width: 100%; max-height: 205mm; }
figcaption { font-size: 9.6pt; margin-top: 1.5mm; text-align: left; }
figure.land { page: land; break-before: page; break-after: page; margin: 0; }
figure.land img { max-height: 172mm; max-width: 270mm; width: auto; } figure.land figcaption { text-align: center; }
section.land { page: land; break-before: page; break-after: page; } section.land h2 { margin: 0 0 2mm; } section.land p { margin: 0 0 2mm; }
section.land figure { margin: 0; } section.land img { max-height: 150mm; max-width: 270mm; }
section.land figcaption { text-align: center; }
.eq { display: flex; align-items: center; margin: 3mm 0 4mm; break-inside: avoid; } .eq > span:first-child { flex: 1; text-align: center; }
math { font-size: 1.06em; } code { font: 9pt Consolas, monospace; } a { color: #0b4a8f; text-decoration: none; overflow-wrap: anywhere; }
.toc { font-size: 10pt; line-height: 1.25; } .toc div { display: flex; margin: .3mm 0; } .toc .l3 { padding-left: 7mm; font-size: 9.6pt; } .toc .l2 { font-weight: bold; margin-top: .9mm; }
.toc .d { flex: 1; border-bottom: 1px dotted #888; margin: 0 2mm 1.2mm; } .toc a { color: inherit; }
"""


def body():
    """-> (title, html, [(level, id, text)])"""
    text = SRC.read_text(encoding="utf-8")
    store = []

    def keep(s):
        store.append(s)
        return f"zqm{len(store) - 1}zq"             # plain letters: Python-Markdown uses \x02 / \x03 itself

    def display(m):
        tex = m.group(1)
        tag = re.search(r"\\tag\{(.*?)\}", tex)
        ml = convert(re.sub(r"\\tag\{.*?\}", "", tex).strip(), display="block")
        return keep(f'<div class="eq"><span>{ml}</span><span>{"(" + tag.group(1) + ")" if tag else ""}</span></div>')

    text = re.sub(r"\$\$(.+?)\$\$", display, text, flags=re.S)
    text = re.sub(r"\$([^$\n]+?)\$", lambda m: keep(convert(m.group(1))), text)
    title = re.search(r"^# (.+)$", text, re.M).group(1)
    text = re.sub(r"^# .+$", "", text, count=1, flags=re.M)
    h = markdown.markdown(text, extensions=["tables", "sane_lists"])

    def fig(m):
        alt, src = re.search(r'alt="(.*?)"', m.group(1)).group(1), re.search(r'src="(.*?)"', m.group(1)).group(1)
        land = "SCH_" in src or "_layout_" in src
        if "SCH_" in src:
            src = src.replace(".png", ".svg")             # vector drawings stay sharp in the PDF
        assert (HERE / src).exists(), src
        cap = re.sub(r"^(Figure [\w.]+:)", r"<b>\1</b>", alt)
        return f'<figure class="{"land" if land else ""}"><img src="{src}"><figcaption>{cap}</figcaption></figure>'

    h = re.sub(r"<p>(<img [^>]*>)</p>", fig, h)
    h = h.replace("<p><strong>Table", '<p class="tcap"><strong>Table')
    heads = []

    def head(m):
        hid = f"h{len(heads)}"
        heads.append((int(m.group(1)), hid, re.sub(r"<.*?>", "", m.group(2))))
        brk = ' class="brk"' if re.match(r"Abstract|Terms|1 |References|Appendix C", m.group(2)) else ""
        return f'<h{m.group(1)} id="{hid}"{brk}>{m.group(2)}</h{m.group(1)}>'

    h = re.sub(r"<h([23])>(.*?)</h\1>", head, h)
    for app in "AB":                                      # appendix heading + note share the first drawing's landscape page
        h = re.sub(rf'(<h2 id="h\d+">Appendix {app}:.*?</h2>\s*<p>.*?</p>\s*)<figure class="land">(.*?)</figure>',
                   r'<section class="land first">\1<figure>\2</figure></section>', h, count=1, flags=re.S)
    parts = re.split(r"(<[^>]+>)", h)                     # text only, not tags: keep "360 V" and "61000-3-2" on one line
    unit = r"(?:V|A|W|J|Hz|kHz|kΩ|MΩ|Ω|mΩ|µF|nF|pF|µH|mH|mA|mV|mm|cm|ms|ns|µs|s|%|°C|A²s)"
    for i in range(0, len(parts), 2):
        parts[i] = re.sub(rf"(\d) ({unit})(?![\w²])", "\\1\u00a0\\2", parts[i]).replace("61000-3-2", "61000\u20113\u20112")
    h = "".join(parts)
    n = h.count("zqm")
    h = re.sub(r"<p>zqm(\d+)zq</p>", lambda m: store[int(m.group(1))], h)
    h = re.sub(r"zqm(\d+)zq", lambda m: store[int(m.group(1))], h)
    assert n == len(store) and "zqm" not in h and "$" not in re.sub(r"<math.*?</math>", "", h, flags=re.S), (n, len(store))
    return title, h, heads


def cover(title):
    main, _, rest = title.partition(": ")
    line = "_" * 34
    return (f'<section class="cover"><h1>{main}</h1><p class="sub">{rest}</p>'
            f'<p>Prepared by: {line}</p><p>Supervisor: {line}</p><p style="margin-top:10mm">Department of Electrical Engineering<br>Indian Institute of Technology Indore</p>'
            '<p>December 2026</p><p class="status"><b>Status: designed and simulated, not built.</b><br>'
            "All V2 performance figures are simulated or calculated.<br>Figures quoted for the previous prototype are measured values from its report.</p></section>")


def toc(heads, pages):
    rows = "".join(f'<div class="l{lv}"><a href="#{i}">{t}</a><span class="d"></span><span>{pages.get(i, "00")}</span></div>' for lv, i, t in heads)
    return f'<section class="toc"><h2 class="brk">Contents</h2>{rows}</section>'


def render(page_html, pdf):
    tmp = HERE / "_report_tmp.html"                       # next to the .md so that relative image paths work
    tmp.write_text(page_html, encoding="utf-8")
    try:
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--no-first-run", "--no-default-browser-check",
                        "--allow-file-access-from-files", "--generate-pdf-document-outline",
                        f"--user-data-dir={PROFILE}", f"--print-to-pdf={pdf}", tmp.as_uri()],
                       check=True, capture_output=True, timeout=180)
    finally:
        tmp.unlink()


def find_pages(pdf, heads):
    """heading -> page, in document order, after the contents pages (matched on large type only)"""
    norm = lambda s: re.sub(r"\s+", "", H.unescape(s))
    big = []
    with pymupdf.open(pdf) as d:
        for n, pg in enumerate(d, 1):
            txt = ""
            for b in pg.get_text("dict")["blocks"]:
                for ln in b.get("lines", []):
                    txt += "".join(s["text"] for s in ln["spans"] if s["size"] > 11.8)
            big.append((n, norm(txt)))
    out, at, pos = {}, 0, 0
    at = next(k for k, (_, t) in enumerate(big) if t.startswith("Contents")) + 1
    for _, hid, text in heads:
        want = norm(text)
        while at < len(big) and big[at][1].find(want, pos) < 0:
            at, pos = at + 1, 0
        assert at < len(big), f"heading not found: {text}"
        pos = big[at][1].find(want, pos) + len(want)
        out[hid] = big[at][0]
    return out


def main():
    title, h, heads = body()
    wrap = lambda pages: (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>{title}</title><style>{CSS}</style></head>"
                          f"<body>{cover(title)}{toc(heads, pages)}{h}</body></html>")
    first = pathlib.Path(tempfile.mkdtemp()) / "pass1.pdf"
    render(wrap({}), first)
    pages = find_pages(first, heads)
    render(wrap(pages), OUT)
    assert find_pages(OUT, heads) == pages, "page numbers moved between passes"
    with pymupdf.open(OUT) as d:
        print("wrote", OUT.name, len(d), "pages,", OUT.stat().st_size // 1024, "kB")


if __name__ == "__main__":
    main()

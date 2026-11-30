#!/usr/bin/env python3
"""REPORT.md -> REPORT.pdf (python-markdown + headless Chromium). Wide tables go on landscape pages."""
import os, re, glob, markdown
import subprocess, json
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
md = open(os.path.join(R, "REPORT.md")).read()
# appendix: all state maps
maps = sorted(glob.glob(os.path.join(R, "outputs/maps/state_*.png")))
maps = [m for m in maps if "share_change" not in m]
md += "\n\n## Appendix: State maps (illustrative)\n\n" + "\n\n".join(
    f"![{os.path.basename(m)[6:-4].replace('_', ' ')}](outputs/maps/{os.path.basename(m)})" for m in maps)
html = markdown.markdown(md, extensions=["tables", "sane_lists"])
html = html.replace("<p><img", '<p class="fig"><img')
# tag wide tables
def tag(m):
    t = m.group(0)
    ncol = t.split("</tr>")[0].count("<th")
    cls = "wide" if ncol >= 9 else ("mid" if ncol >= 6 else "")
    return t.replace("<table>", f'<table class="{cls}">', 1)
html = re.sub(r"<table>.*?</table>", tag, html, flags=re.S)
css = """
@page { size: A4; margin: 16mm 13mm 16mm 13mm; }
@page wide { size: A4 landscape; margin: 12mm 10mm; }
body { font-family: 'DejaVu Serif', Georgia, serif; font-size: 10pt; line-height: 1.42; color: #1a1a1a; }
h1 { font-size: 20pt; color: #7a2e0e; border-bottom: 3px solid #7a2e0e; padding-bottom: 6px; }
h2 { font-size: 14pt; color: #7a2e0e; margin-top: 22px; border-bottom: 1px solid #ddd; page-break-after: avoid; }
h3 { font-size: 11.5pt; color: #333; page-break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 8px 0 14px; font-family: 'DejaVu Sans', Arial, sans-serif; font-size: 7.6pt; }
table.mid { font-size: 6.8pt; }
table.wide { page: wide; font-size: 6.3pt; }
th { background: #7a2e0e; color: #fff; padding: 3px 4px; text-align: left; }
td { padding: 2px 4px; border-bottom: 1px solid #e3e3e3; vertical-align: top; }
tr:nth-child(even) td { background: #faf6f3; }
tr { page-break-inside: avoid; }
thead { display: table-header-group; }
code { font-size: 8.5pt; background: #f3f3f3; padding: 0 2px; word-break: break-all; }
p.fig { text-align: center; page-break-inside: avoid; }
p.fig img { max-width: 100%; max-height: 165mm; }
blockquote { border-left: 3px solid #c97b4a; margin-left: 0; padding-left: 10px; color: #444; }
a { color: #1f4e8c; word-break: break-all; }
hr { border: none; border-top: 1px solid #ccc; }
"""
doc = f"<!doctype html><html><head><meta charset='utf-8'><title>India 850-seat delimitation</title><style>{css}</style></head><body>{html}</body></html>"
hp = os.path.join(R, "REPORT_print.html")
open(hp, "w").write(doc)
js = r"""
const { chromium } = require('playwright');
(async () => {
  const [hp, out] = process.argv.slice(2);
  const b = await chromium.launch(); const pg = await b.newPage();
  await pg.goto('file://' + hp, { waitUntil: 'networkidle' });
  await pg.pdf({ path: out, printBackground: true, preferCSSPageSize: true, displayHeaderFooter: true,
    headerTemplate: '<span></span>',
    footerTemplate: "<div style='font-size:7pt;width:100%;text-align:center;color:#888'>India 850-seat delimitation model - illustrative, not official - page <span class='pageNumber'></span>/<span class='totalPages'></span></div>",
    margin: { top: '14mm', bottom: '16mm', left: '12mm', right: '12mm' } });
  await b.close();
})();
"""
jp = os.path.join(R, "_pdf.js"); open(jp, "w").write(js)
subprocess.run(["node", jp, hp, os.path.join(R, "REPORT.pdf")], check=True, cwd="/tmp")
os.remove(jp)
os.remove(hp)
print("REPORT.pdf written")

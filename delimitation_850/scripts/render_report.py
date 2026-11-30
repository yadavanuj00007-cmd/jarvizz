#!/usr/bin/env python3
"""Fill {{T:name}} placeholders in REPORT_TEMPLATE.md with outputs/report_tables/name.md -> REPORT.md"""
import os, re
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
t = open(os.path.join(R, "REPORT_TEMPLATE.md")).read()
def sub(m):
    f = os.path.join(R, "outputs", "report_tables", m.group(1) + ".md")
    return open(f).read() if os.path.exists(f) else f"*(table {m.group(1)} missing)*"
open(os.path.join(R, "REPORT.md"), "w").write(re.sub(r"\{\{T:([A-Za-z0-9_]+)\}\}", sub, t))
print("REPORT.md written")

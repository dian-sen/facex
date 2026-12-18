#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 facex-core.js 内联进模板，产出单文件 facex-web.html。"""
import pathlib

root = pathlib.Path(__file__).resolve().parent
core = (root / "facex-core.js").read_text(encoding="utf-8")
core = core.replace("export function", "function").replace("export async function", "async function")
tpl = (root / "_web_template.html").read_text(encoding="utf-8")
out = tpl.replace("/*__CORE__*/", core)
(root / "facex-web.html").write_text(out, encoding="utf-8")
print("facex-web.html", len(out), "bytes")

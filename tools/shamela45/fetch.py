#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""معين 6.101 — جلبُ صفحاتٍ محدّدةٍ من الشاملة وتجميدُها حرفياً (JSON + sha256). لا توليد ولا تعديل.
الطلب: ops/shamela45/request.json
  {"name":"..",
   "toc":[{"book":4268,"grep":["الحديث الثاني"]}],            فهرس الكتاب (روابط /book/ID/PAGE وعناوينها)
   "pages":[{"book":1969,"page":132},{"book":4268,"from":88,"to":92}],   صفحاتٌ مفردة أو مدى
   "scan":[{"book":1727,"start":1,"end":900,"step":40,"kw":["كلمة"]}],  مسحٌ خفيف لإيجاد الموضع
   "cat":[{"id":24,"pages":3,"grep":[".."]}]}                    فهرس قسم
المخرج: ops/shamela45/out/<name>.json — الصفحات بنصّها كما في الموقع بعد إزالة الوسوم فقط (متن الصفحة دون الحواشي)."""
import hashlib, html, json, re, time, urllib.request
from html.parser import HTMLParser
from pathlib import Path

UA = "Mozilla/5.0 (QuranRafiq tools; freeze-public-domain-excerpts)"
OUT = Path("ops/shamela45/out"); OUT.mkdir(parents=True, exist_ok=True)

def get(url):
    err = ""
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ar"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except Exception as e:
            err = repr(e); time.sleep(3 * (i + 1))
    return 0, err

class Links(HTMLParser):
    def __init__(self): super().__init__(); self.cur = None; self.rows = []; self.buf = []
    def handle_starttag(self, tag, attrs):
        if tag == "a": self.cur = dict(attrs).get("href") or ""; self.buf = []
    def handle_data(self, d):
        if self.cur is not None: self.buf.append(d)
    def handle_endtag(self, tag):
        if tag == "a" and self.cur is not None:
            self.rows.append((self.cur, re.sub(r"\s+", " ", "".join(self.buf)).strip())); self.cur = None

def page_text(h):
    m = re.search(r'<div class="nass[^"]*"[^>]*>(.*?)</div>\s*(?:<div class="(?:betaka|hamesh)|<footer|<div class="nav)', h, re.S) or re.search(r'<div class="nass[^"]*"[^>]*>(.*)', h, re.S)
    if not m: return None
    t = re.sub(r"<br\s*/?>", "\n", m.group(1)); t = re.sub(r"</p>", "\n", t); t = html.unescape(re.sub(r"<[^>]+>", "", t))
    # تذييلُ الصفحة (أزرار التنقّل والبحث) ليس من المتن: يُقطع عند أوّل علامةٍ منه
    for cut in ("تحميل الصفحة التالية", "تحميل الصفحة السابقة"):
        t = t.split(cut)[0]
    return "\n".join(x.strip() for x in t.splitlines() if x.strip())

def title(h):
    m = re.search(r"<title>(.*?)</title>", h, re.S)
    return html.unescape(m.group(1)).strip() if m else ""

def fetch_page(book, page):
    st, h = get(f"https://shamela.ws/book/{book}/{page}")
    tx = page_text(h) if st == 200 else None
    print("page", book, page, st, len(tx or ""), title(h)[:70], flush=True)
    return {"status": st, "title": title(h), "text": tx, "sha256": hashlib.sha256((tx or "").encode()).hexdigest(),
            "url": f"https://shamela.ws/book/{book}/{page}", "fetched": time.strftime("%Y-%m-%d", time.gmtime())}

req = json.loads(Path("ops/shamela45/request.json").read_text("utf-8"))
res = {"toc": {}, "pages": {}, "scan": {}, "cat": {}}
for t in req.get("toc", []):
    st, h = get(f"https://shamela.ws/book/{t['book']}")
    lk = Links(); lk.feed(h if st == 200 else "")
    rows = [(a, b) for a, b in lk.rows if re.search(rf"/book/{t['book']}/\d+", a)]
    keep = [(a, b) for a, b in rows if any(g in b for g in t["grep"])] if t.get("grep") else rows
    res["toc"][str(t["book"])] = {"status": st, "title": title(h), "total": len(rows), "hits": keep[: t.get("limit", 1500)]}
    print("toc", t["book"], st, title(h), len(rows), len(keep), flush=True); time.sleep(1.2)
for p in req.get("pages", []):
    if "from" in p:
        for pg in range(p["from"], p["to"] + 1):
            res["pages"][f"{p['book']}/{pg}"] = fetch_page(p["book"], pg); time.sleep(1.0)
    else:
        res["pages"][f"{p['book']}/{p['page']}"] = fetch_page(p["book"], p["page"]); time.sleep(1.0)
for c in req.get("cat", []):
    found = {}
    for pg in range(1, c.get("pages", 1) + 1):
        st, h = get(f"https://shamela.ws/category/{c['id']}" + (f"?page={pg}" if pg > 1 else ""))
        lk = Links(); lk.feed(h if st == 200 else "")
        for a, b in lk.rows:
            m = re.search(r"/book/(\d+)$", a)
            if m and b and (not c.get("grep") or any(g in b for g in c["grep"])): found[m.group(1)] = b
        time.sleep(0.8)
    res["cat"][str(c["id"])] = found
    print("cat", c["id"], len(found), flush=True)
for sc in req.get("scan", []):
    rows = []
    for pg in range(sc["start"], sc["end"] + 1, sc.get("step", 1)):
        st, h = get(f"https://shamela.ws/book/{sc['book']}/{pg}")
        tx = page_text(h) if st == 200 else ""
        rows.append([pg, st, title(h), [k for k in sc.get("kw", []) if k in (tx or "")]])
        time.sleep(0.5)
    res["scan"][f"{sc['book']}:{sc['start']}-{sc['end']}"] = rows
    print("scan", sc["book"], len(rows), flush=True)
(OUT / f"{req.get('name', 'result')}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf-8")

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""معين 6.61 — جلبُ صفحاتٍ محدّدةٍ من الشاملة وتجميدُها حرفياً (JSON + sha256). لا توليد ولا تعديل.
الطلب: ops/shamela41/request.json  {"name":"..","toc":[{"book":2186,"grep":["الجنب"]}],"pages":[{"book":1969,"page":132}],"probe":["url"]}
المخرج: ops/shamela41/out/<name>.json — الصفحات بنصّها كما في الموقع بعد إزالة الوسوم فقط."""
import hashlib, html, json, re, time, urllib.error, urllib.request
T0 = time.time(); BUDGET = 780  # ثانية؛ بعدها يُحفظ ما جُمع ويُكمل الطلب التالي
from html.parser import HTMLParser
from pathlib import Path

UA = "Mozilla/5.0 (QuranRafiq tools; freeze-public-domain-excerpts)"
OUT = Path("ops/shamela41/out"); OUT.mkdir(parents=True, exist_ok=True)

def get(url):
    err = ""
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ar"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if 400 <= e.code < 500: return e.code, ""
            err = repr(e); time.sleep(3 * (i + 1))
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
    return "\n".join(x.strip() for x in t.splitlines() if x.strip())

def fold(t):
    """تطبيع بلا تشكيل: يزيل التشكيل والتطويل وعلامات المصحف، ويوحّد الألف والياء والتاء المربوطة (للمطابقة فقط، لا للتخزين)."""
    t = re.sub(r"[\u064B-\u065F\u0670\u0640\u06D6-\u06ED]", "", t or "")
    t = re.sub("[أإآٱ]", "ا", t).replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t)

def title(h):
    m = re.search(r"<title>(.*?)</title>", h, re.S)
    return html.unescape(m.group(1)).strip() if m else ""

def run(req, outname):
    res = {"toc": {}, "pages": {}, "probe": {}, "scan": {}, "cat": {}}
    for t in req.get("toc", []):
        st, h = get(f"https://shamela.ws/book/{t['book']}")
        lk = Links(); lk.feed(h if st == 200 else "")
        rows = [(a, b) for a, b in lk.rows if re.search(rf"/book/{t['book']}/\d+", a)]
        keep = [(a, b) for a, b in rows if any(g in b for g in t["grep"])] if t.get("grep") else rows
        res["toc"][str(t["book"])] = {"status": st, "title": title(h), "total": len(rows), "hits": keep[:400]}
        print("toc", t["book"], st, title(h), len(rows), len(keep)); time.sleep(1.5)
    plist = []
    for p in req.get("pages", []):
        if "from" in p: plist += [{"book": p["book"], "page": n} for n in range(p["from"], p["to"] + 1)]
        else: plist.append(p)
    for p in plist:
        if time.time() - T0 > BUDGET: res.setdefault("truncated", []).append(f"page{p['book']}:{p['page']}"); break
        st, h = get(f"https://shamela.ws/book/{p['book']}/{p['page']}")
        tx = page_text(h) if st == 200 else None
        res["pages"][f"{p['book']}/{p['page']}"] = {"status": st, "title": title(h), "text": tx, "sha256": hashlib.sha256((tx or "").encode()).hexdigest(),
            "url": f"https://shamela.ws/book/{p['book']}/{p['page']}", "fetched": time.strftime("%Y-%m-%d", time.gmtime())}
        print("page", p, st, len(tx or ""), title(h)[:60]); time.sleep(1.5)
    for c in req.get("cat", []):
        found = {}
        for pg in range(1, c.get("pages", 1) + 1):
            if time.time() - T0 > BUDGET: res.setdefault("truncated", []).append(f"cat{c['id']}:{pg}"); break
            st, h = get(f"https://shamela.ws/category/{c['id']}" + (f"?page={pg}" if pg > 1 else ""))
            lk = Links(); lk.feed(h if st == 200 else "")
            for a, b in lk.rows:
                m = re.search(r"/book/(\d+)$", a)
                if m and b and (not c.get("grep") or any(g in b for g in c["grep"])): found[m.group(1)] = b
            time.sleep(0.8)
        res["cat"][str(c["id"])] = found
        print("cat", c["id"], len(found))
    for sc in req.get("scan", []):
        rows = []
        for pg in range(sc["start"], sc["end"] + 1, sc.get("step", 1)):
            if time.time() - T0 > BUDGET: res.setdefault("truncated", []).append(f"scan{sc['book']}:{pg}"); break
            st, h = get(f"https://shamela.ws/book/{sc['book']}/{pg}")
            tx = page_text(h) if st == 200 else ""
            nt = fold(tx)
            kws = {k: fold(k) for k in sc.get("kw", [])}  # الكلمات المفتاحية تُطبَّع كالنص فتُطابق المشكول
            hits = [k for k, fk in kws.items() if fk in nt]
            snip = {k: nt[max(0, nt.index(kws[k]) - 80): nt.index(kws[k]) + 260] for k in hits[:2]} if sc.get("snip") else {}
            rows.append([pg, st, title(h), hits, snip])
            time.sleep(0.6)
        res["scan"][f"{sc['book']}:{sc['start']}-{sc['end']}"] = rows
        print("scan", sc["book"], len(rows))
    for u in req.get("probe", []):
        st, h = get(u)
        res["probe"][u] = {"status": st, "title": title(h), "head": h[:req.get("headlen", 1500)]}
        print("probe", u, st, title(h)[:60]); time.sleep(1.5)
    (OUT / f"{outname}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf-8")


if __name__ == "__main__":
    import os, sys
    files = [f for f in os.environ.get("REQ_FILES", "").split() if f.endswith(".json")] or ["ops/shamela41/request.json"]
    for f in files:
        pth = Path(f)
        if not pth.is_file():
            print("غائب", f); continue
        run(json.loads(pth.read_text("utf-8")), pth.stem)

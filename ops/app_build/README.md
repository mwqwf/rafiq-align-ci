# 🔐 app-build-enc — التجربة المجانية الدائمة لـ«مصحفي»

قاعدة المالك (2026-12-19): تُبنى شيفرة «مصحفي» الخاصّة وتُختبر هنا على خوادم GitHub المجانية من مصدرٍ **مشفّر**،
ثم يجرّب سيرُ `ux-crawl` الحزمةَ على المحاكي. يرفع المصدرَ `tools/ci/public_enc_build.sh` في المستودع الخاصّ (`docs/ops/FREE_TEST.md` هناك).

- المدخل: `ops/app_build/src.tgz.enc` و`ops/ux_crawl/key.bin.enc` و`ops/app_build/tests.txt` (مهامّ Gradle)، والزناد `ops/app_build/request.txt` على فرع `claude/**`.
- المخرج: `ops/app_build/out/logs.tgz.enc` (يفكّه صاحبُ المفتاح وحده) و`ops/ux_crawl/app.apk.enc`.
- ⛔ لا شيفرة خادم ولا أسرار ولا خطّ مصحف في المصدر المرفوع (خطّ المصحف يُستبدل بأميري قبل التشفير).

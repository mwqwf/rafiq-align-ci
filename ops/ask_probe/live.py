import json,sys,urllib.request,urllib.error,time
B="https://mushafak-api.mushafak.workers.dev"; UA="Mushafak-QA/1.0"
def rq(path,body,tok=None,extra=None):
    h={"Content-Type":"application/json","User-Agent":UA}
    if tok:h["Authorization"]="Bearer "+tok
    h.update(extra or {})
    return urllib.request.urlopen(urllib.request.Request(B+path,json.dumps(body,ensure_ascii=False).encode(),h),timeout=120)
tok=json.loads(rq("/v1/device",{"app_version":"qa-2.0","platform":"qa"}).read())["token"]
LONG="الإدغام في التجويد إدخال حرف ساكن في حرف متحرك بحيث يصيران حرفاً واحداً مشدداً. وينقسم إلى إدغام بغنة وإدغام بلا غنة، وحروف الإدغام بغنة مجموعة في كلمة ينمو. وأما بلا غنة فحرفا اللام والراء. وللإدغام شروط منها أن يكون الحرفان في كلمتين، وأن يكون الأول ساكناً والثاني متحركاً. وهناك إدغام المثلين والمتقاربين والمتجانسين، ولكل منها أحكامه وأمثلته في القرآن الكريم، كقوله تعالى في سورة البقرة ما يدل على ذلك، ويختلف القراء في بعضها كأبي عمرو البصري وحمزة وغيرهما من أصحاب القراءات العشر المتواترة التي"
cases=[("متابعة بجواب مقطوع",[{"q":"ما هو الإدغام","a":LONG[:600]}],"وما الفرق بين الإدغام بغنة وبلا غنة؟"),
("متابعة إشارية",[{"q":"ما فضل سورة الملك","a":"سورة الملك تسمى المانعة والمنجية، وورد في فضلها حديث حسّنه الألباني وهو أنها شفعت لصاحبها حتى غُفر له."}],"وما نص الحديث؟"),
("إعادة السؤال",[{"q":"ما معنى الصمد","a":"الصمد هو السيد الذي يُصمد إليه في الحوائج."}],"ما معنى الصمد"),
("عدم رضا",[{"q":"ما حكم الجمع بين الصلاتين","a":"يجوز الجمع للمسافر والمريض."}],"الجواب ناقص، أريد التفصيل بأدلته")]
res=[]
for name,h,q in cases:
    t=time.time()
    try:
        r=json.loads(rq("/v1/ai/ask",{"q":q,"lang":"ar","hist":h},tok).read())
        txt="\n".join(p["text"] for p in r.get("parts",[])) if isinstance(r,dict) else str(r)
        res.append({"case":name,"status":r.get("status"),"sec":round(time.time()-t,1),"text":txt[:1500]})
    except urllib.error.HTTPError as e: res.append({"case":name,"http":e.code,"body":e.read()[:150].decode("utf8","replace")})
    except Exception as e: res.append({"case":name,"err":type(e).__name__})
import os
os.makedirs("ops/out",exist_ok=True)
open("ops/out/ask_probe_"+(sys.argv[1] if len(sys.argv)>1 else "run")+".json","w",encoding="utf8").write(json.dumps(res,ensure_ascii=False,indent=1))

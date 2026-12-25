# يقيس موضعَ عنوان السورة في الصفحتين الأوليين: أعلى سطرٍ فيه حبر داكن في عمود الوسط
import io,json,urllib.request
from PIL import Image
o={}
for r in("hafs","warsh","qalun"):
    for p in("001","002"):
        b=urllib.request.urlopen(urllib.request.Request(f"https://pub-2c2e1dcd92e84a2898820dd38d3e09e6.r2.dev/mushaf/{r}/{p}.webp",headers={"User-Agent":"curl/8"}),timeout=60).read()
        im=Image.open(io.BytesIO(b)).convert("L");w,h=im.size;px=im.load();rows=[]
        for y in range(h): rows.append(sum(px[x,y]<90 for x in range(int(w*.3),int(w*.7))))
        seg=[];s=None
        for y,c in enumerate(rows+[0]):
            if c>2 and s is None: s=y
            elif c<=2 and s is not None:
                if y-s>5: seg.append([round(s/h*10000),round(y/h*10000),max(rows[s:y])])
                s=None
        o[r+p]={"size":[w,h],"seg":seg}
print(json.dumps(o))

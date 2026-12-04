# تشخيص قابل للإعادة من الصوت العلني فقط؛ لا يكتب فهرسًا أو يُطلق إجراءات.
# Python 3.12.16 / NumPy 2.3.5 / SciPy 1.17.0 / FFmpeg 7.1.5.
import subprocess,hashlib,numpy as np
from scipy import signal
url='https://server13.mp3quran.net/husr/Rewayat-Qalon-A-n-Nafi/020.mp3'
b=subprocess.check_output(['curl','-LfSs','--max-time','60',url]); h=hashlib.sha256(b).hexdigest(); print(len(b),h,flush=True);assert h=='fb039705a16970138fe630e0ca01fddbe10d3637e41fa8afa7f6af6a93443a26'
y=np.frombuffer(subprocess.check_output(['ffmpeg','-hide_banner','-loglevel','error','-i','pipe:0','-ac','1','-ar','8000','-acodec','pcm_f32le','-f','f32le','pipe:1'],input=b),dtype='<f4')
y=signal.sosfilt(signal.butter(4,[150,3400],btype='bandpass',fs=8000,output='sos'),y)
def match(a,b):
    src=y[int((a+0.30)*8000):int((a+3.3)*8000)]
    lo=int((b-4)*8000); tgt=y[lo:int((b+7)*8000)]
    x=src-src.mean(); n=x.size
    num=signal.correlate(tgt,x,'valid',method='fft')
    cs=np.concatenate(([0.],np.cumsum(tgt))); css=np.concatenate(([0.],np.cumsum(tgt*tgt)))
    ss=css[n:]-css[:-n]-(cs[n:]-cs[:-n])**2/n
    corr=num/np.sqrt(np.clip(ss,1e-10,None)*np.dot(x,x))
    i=int(np.argmax(abs(corr)));return {"corr":round(float(corr[i]),4),"later_start":round((lo+i)/8000,4),"delta_s":round((lo+i)/8000-a-0.30,4)}
# Replicate five sample windows and a self-correlation control.
for n,a,b in [(1,9.106,235.540),(8,80.453,306.780),(9,95.623,321.040),(10,102.008,327.720),(12,148.218,373.890),(0,90.5,90.5)]:
    print(n,match(a,b),flush=True)
# Compare aligned 2-s windows, with expected delay already estimated above.
lag=round(226.496875*8000)
print("repeat-track:",flush=True)
for n in range(0,226,2):
    left=y[n*8000:(n+2)*8000]; right=y[n*8000+lag:(n+2)*8000+lag]
    rms=20*np.log10(np.sqrt(np.mean(left*left))+1e-12)
    r=np.corrcoef(left,right)[0,1]
    if n%10==0 or r < .80:print(f"{n}:{r:.3f}/{rms:.0f}",end=" ",flush=True)
print()
for n,a,b in [(14,279.466,398.530),(14,398.530,279.466)]:
    print("14 cross",a,b,match(a,b),flush=True)
for a,b in [(172.033125,398.530),(52.969125,279.466)]:
    print("repeat14",a,b,match(a,b),flush=True)
for n in (0,1,2,3,218,219,220,221,222,223,224,225):
    a=y[n*8000:(n+1)*8000]
    b=y[n*8000+lag:(n+1)*8000+lag]
    print("boundary",n,round(float(np.corrcoef(a,b)[0,1]),4))
# no matching inference: only compare energy before proposed onset to after it.
for n,l,c in [(47,749960,751761),(53,835620,837158),(77,1264380,1265983),(88,1466870,1468578),(89,1485250,1486791),(106,1772330,1772921),(125,2098380,2100320)]:
    def rms(a,b):
        z=y[round(a*8):round(b*8)];return round(20*np.log10(np.sqrt(np.mean(z*z))+1e-12),2)
    cand=[]
    for db in [-30,-35,-40]:
        en=[(i,rms(i,i+20)) for i in range(c-400,c+400,20)]
        onset=next((en[i][0] for i in range(len(en)-2) if all(k>=db for _,k in en[i:i+3]) and all(k<db for _,k in en[max(0,i-3):i])),None)
        cand.append(onset)
    print(n,"rms",l,c,rms(l,c),rms(c,c+400),"onset",cand,flush=True)

"""The panel with pretend devices, feeds and photos (made for tests; no Zigbee, no internet).
Files it reacts to: /tmp/amps (pump current), /tmp/evil (broken message, offline
devices), /tmp/down and /tmp/up (connection), /tmp/more (one new story). OFF=1: no internet."""
import glob, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
PANEL = os.environ.get("PANEL") or max(
    glob.glob(os.path.join(HERE, "..", "zigbee-panel-v*.py")),
    key=lambda p: int(re.search(r"-v(\d+)", p).group(1)))
import importlib.util,sys,json,time,os,threading
sp=importlib.util.spec_from_file_location("zp",PANEL);zp=importlib.util.module_from_spec(sp);sp.loader.exec_module(zp)
os.makedirs(zp.CONF_DIR,exist_ok=True)
open(zp.CONF,"w").write("{}");open(zp.KEY,"w").write("x")
def sw(ep=None): 
    p="state"+("_"+ep if ep else ""); f=dict(type="binary",name="state",property=p,access=7,value_on="ON",value_off="OFF")
    if ep:f["endpoint"]=ep
    return dict(type="switch",features=[f])
def num(n,u):return dict(type="numeric",name=n,property=n,access=1,unit=u)
class B(threading.Thread):
    def __init__(s,c,o):super().__init__(daemon=True);s.o=o
    def m(s,t,v,r=False):s.o.put(("msg",("zigbee2mqtt/"+t,json.dumps(v).encode(),r)))
    def run(s):
        s.o.put(("up",None));D=[]
        st={"Bedroom":2,"Living Room":2,"Kitchen":1,"Bathroom":2,"Pump Socket":0,"Desk Socket":0}
        for n,g in st.items():
            ex=[sw("left"),sw("right")] if g==2 else [sw()]+([] if g else [num("power","W"),num("current","A"),num("voltage","V"),num("energy","kWh")])
            D.append(dict(friendly_name=n,type="Router",definition=dict(vendor="Tuya",model="T",description="x",exposes=ex+[num("linkquality","lqi")])))
        s.m("bridge/devices",D,True)
        s.m("Living Room",dict(state_left="OFF",state_right="OFF",linkquality=98),True)
        s.m("Bedroom",dict(state_left="OFF",state_right="OFF",linkquality=40))
        s.m("Kitchen",dict(state="ON",linkquality=185),True)
        s.m("Bathroom",dict(state_left="OFF",state_right="OFF",linkquality=29))
        s.m("Desk Socket",dict(state="ON",power=0,current=.03,voltage=221,energy=7.25,linkquality=25))
        s.m("Pump Socket",dict(state="ON",power=0,current=.01,voltage=221,energy=412.80,linkquality=87))
        while 1:
            time.sleep(.2)
            if os.path.exists("/tmp/amps"):
                a=float(open("/tmp/amps").read()); os.remove("/tmp/amps"); s.m("Pump Socket",dict(state="ON",power=int(a*180),current=a))
            if os.path.exists("/tmp/evil"):
                os.remove("/tmp/evil"); s.o.put(("msg",("zigbee2mqtt/bridge/devices",b'["not a device"]',False))); s.m("Bathroom/availability",{"state":"offline"}); s.m("Pump Socket/availability",{"state":"offline"})
            if os.path.exists("/tmp/down"):os.remove("/tmp/down");s.o.put(("down","192.168.1.10 is not answering. Is that Pi switched on?"))
            if os.path.exists("/tmp/up"):os.remove("/tmp/up");s.o.put(("up",None))
    def publish(s,t,v):s.m(t.split("/")[1],v)
    def subscribe(s,t):pass
    def close(s):pass
import tkinter.font as F;F.families=lambda *a:("DejaVu Sans",);zp.TIMERS=[("Bathroom","right")];
if os.environ.get("QUICK"): zp.PUMP_LIMITS=(0,.05,30,60,120)      # pump warning after 3 seconds

import email.utils as U

from PIL import Image,ImageDraw
import io
def pic(w,hh,c,n):
    im=Image.new("RGB",(w,hh),c); d=ImageDraw.Draw(im)
    d.rectangle([0,hh*.62,w,hh],fill=tuple(x//2 for x in c)); d.ellipse([w*.65,hh*.1,w*.65+w*.18,hh*.1+w*.18],fill=(255,225,120))
    d.polygon([(w*.1,hh*.62),(w*.35,hh*.25),(w*.6,hh*.62)],fill=(70,90,110)); d.text((20,20),"CONTOH FOTO "+n,fill="white",font_size=w//14)
    b=io.BytesIO(); im.save(b,"JPEG"); return b.getvalue()
def feed(name,n,style):
    now=time.time(); out=[]
    T=["Contoh judul berita %d dari "+name+" untuk uji coba tampilan foto","Judul pendek %d dari "+name]
    for i in range(1,n+1):
        p="https://img.test/%s/%d.jpg?a=1&amp;b=2"%(name,i)
        x={"enc":'<enclosure url="%s" type="image/jpeg" length="1"/><description><![CDATA[<img src="x"/>Ini ringkasan buatan untuk melihat apakah teks tambahan mengisi sisa ruang di bawah foto dengan rapi dan tidak terpotong di tengah baris.]]></description>'%p,
           "img":'<description><![CDATA[<img src="%s"/> 12 points, 3 comments.]]></description>'%p.replace("&amp;","&"),
           "txt":'<description>Ini contoh isi berita untuk melihat tampilan teks tanpa foto. Teks diambil dari situs berita, lalu dipotong rapi pada baris terakhir. Judul tetap tebal dan mudah dibaca, sedangkan isi berita memakai huruf yang lebih kecil. Kalau isinya panjang, hanya bagian awal yang terlihat di sini, dan sisanya bisa dibaca di situs aslinya.</description>',
           "g":'<source url="https://www.kompas.com">KOMPAS.com</source><description>sama</description>'}[style]
        out.append("<item><title>%s</title><link>https://example.com/%s/%d</link><pubDate>%s</pubDate>%s</item>"%(("Video: contoh cerita video dari "+name if name=="Detik" and i in (4,7) else T[i%2]%i),name,i,U.formatdate(now-(n-i)*900),x))
    if style=="img": out=out*5
    return ("<rss><channel>"+"".join(out)+"</channel></rss>").encode()

def fetch(u,limit=0):
    d=zp.urllib.parse.unquote(u); time.sleep(.15); open("/tmp/fetchlog","a").write(d+"\n")
    if "img.test" in d:
        nm,k=d.split("/")[3],int(d.split("/")[4].split(".")[0])
        if nm=="Detik" and k==5: return u,b"broken"
        cols=[(60,110,180),(150,70,60),(40,130,110),(130,80,150)]
        return u,pic(*{"Detik":(900,600),"9GAG":(700,900),"Memes":(600,2600) if k==6 else (700,700),"Pics":(320,240) if k==7 else (1800,1200)}[nm],cols[k%4],nm+" %d"%k)
    if os.environ.get("OFF"): raise OSError("offline")
    more=1 if os.path.exists("/tmp/more") else 0
    if "site:kompas.com" in d: return u,feed("Kompas",3,"g")
    if "news.detik" in d: return u,feed("Detik",8+more,"enc")
    if "antara" in d: return u,feed("Antara",4,"txt")
    if "9gagrss" in d: return u,feed("9GAG",2,"img")
    if "c/memes" in d: return u,feed("Memes",6,"img")
    if "c/pics" in d or "c/cats" in d: return u,feed("Pics",7,"img")
    raise OSError("offline")
zp.fetch=fetch
if os.environ.get("NOPIL"): sys.modules["PIL"]=None      # like a Pi without python3-pil.imagetk
zp.Broker=B;zp.start_ui()

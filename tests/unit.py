"""Tests of the news, video, saving and timer logic. No window needed: python3 unit.py"""
import glob, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
PANEL = os.environ.get("PANEL") or max(
    glob.glob(os.path.join(HERE, "..", "zigbee-panel-v*.py")),
    key=lambda p: int(re.search(r"-v(\d+)", p).group(1)))
import importlib.util as u,time,os,json,threading
s=u.spec_from_file_location("z",PANEL);z=u.module_from_spec(s);s.loader.exec_module(z)
os.makedirs("/tmp/ut",exist_ok=True); z.NEWS="/tmp/ut/news.json"; z.READ="/tmp/ut/read.json"
if os.path.exists(z.READ): os.remove(z.READ)
if os.path.exists(z.NEWS): os.remove(z.NEWS)
P=z.plain
assert P("3 &lt; 5 <b>x</b> I <3 you <img src='abc")=="3 < 5 x I <3 you", P("3 &lt; 5 <b>x</b> I <3 you <img src='abc")
q=z.Mail(); n=z.News(q); n.store=None; calls=[]
data={"A":2}
def heads(url):
    calls.append(url)
    if "bad" in url: raise RuntimeError("odd")
    if "off" in url: raise OSError()
    k="A" if "a.x" in url else "B"
    return [{"title":k+str(i),"link":k+str(i),"time":i,"source":"","site":"","photo":"p","text":"","video":False} for i in range(data.get(k,3))]
z.headlines=heads
n.sources=[{"name":"A","site":"a","on":True,"urls":["a.x"]},{"name":"B","site":"b","on":False,"urls":["b.x"]},{"name":"C","site":"c","on":True,"urls":["bad","off"]}]
n.check(); r=q.get()[1]; assert [h["link"] for h in r]==["A1","A0"] and not any(h["new"] for h in r); assert n.status=={"A":None,"C":"not reachable"}
calls.clear(); n.sources[1]["on"]=True; n.check(); assert calls==["b.x"],calls; r=q.get()[1]; assert not any(h["new"] for h in r) and len(r)==5
data["A"]=4; n.asked["A"]=0; n.check(); r=q.get()[1]; assert sorted(h["link"] for h in r if h["new"])==["A2","A3"]
data["A"]=300; n.asked["A"]=0; n.check(); r=q.get()[1]; assert len(n.cache["A"])==100 and n.cache["A"][0]["link"]=="A299"; assert len(n.known)==103
n.save(); d=json.load(open(z.NEWS)); assert d["on"]==["A","B","C"] and not os.path.exists(z.NEWS+".new")
open(z.NEWS,"w").write('{"on":'); z.News(q)      # damaged file: starts with the defaults
z.TIMERS=[("Bathroom","right")]
D=z.Device({"friendly_name":"bathroom","definition":{"exposes":[{"type":"switch","features":[{"name":"state","property":"state_right","type":"binary","endpoint":"right","access":7}]}]}}); assert D.timed()=={"state_right"}
V=z.marked_video
for t in ["Video: Banjir di Jakarta","VIDEO: Gempa","Video Viral: Kucing","[VIDEO] Gol","Cat jumps (video)","Gol cepat | Video","VIDEO Detik-detik Gempa","Live video: x","Tonton: laga","Watch: rocket launch"]: assert V(t,"https://a.id/1"),t
for t in ["Polisi periksa penyebar video viral","Video game sales rise 5%","New video rules for schools","Watch prices fall","Video games: best of 2026","The best videos of 2026 explained","Videografer Indonesia menang: juri kagum","Foto: Banjir Jakarta"]: assert not V(t,"https://a.id/1"),t
for u in ["https://20.detik.com/x","https://www.cnnindonesia.com/tv/2026/a","https://a.com/video/1","https://www.youtube.com/watch?v=1","https://youtu.be/1","https://i.x.com/a.mp4?x=1","https://video.kompas.com/x"]: assert V("Judul",u),u
for u in ["https://thechive.com/tv/best-shows","https://a.com/news/video-viral-kucing","https://detik.com/news/1","https://a.com/?next=/video/1"]: assert not V("Judul",u),u
def F(x): return z.parse_feed(('<rss xmlns:media="http://search.yahoo.com/mrss/"><channel><item><title>T</title><link>https://a.id/1</link>%s</item></channel></rss>'%x).encode())[0]
assert F('<enclosure url="https://a/x.jpg" type="image/jpeg"/>')["video"] is False
assert F('<enclosure url="https://a/x.mp4" type="video/mp4"/>')["video"]
g=F('<media:group><media:content url="https://a/x" medium="video"/></media:group><media:thumbnail url="https://a/t.jpg"/>'); assert g["video"] and g["photo"]=="https://a/t.jpg"
assert not F('<media:content url="https://a/x.jpg" medium="image"/><media:content url="https://a/x.mp4" medium="video"/>')["video"]
assert F('<description><![CDATA[<video poster="p"><source src="x.mp4"></video><img src="a">]]></description>')["video"]
assert not F('<description><![CDATA[<img src="a"><iframe src="https://www.youtube.com/embed/1"></iframe>]]></description>')["video"]
assert F('<description><![CDATA[<iframe src="https://www.youtube.com/embed/1"></iframe>]]></description>')["video"]
assert not F('<description><![CDATA[<iframe src="https://ads.x/1"></iframe>text]]></description>')["video"]
assert F('<description><![CDATA[submitted by <a href="https://lemmy.world/u/a">a</a> <br> <a href="https://youtu.be/1">https://youtu.be/1</a>]]></description>')["video"]
assert not F('<description><![CDATA[submitted by <a href="https://lemmy.world/u/a">a</a> <a href="https://a/x.jpg">u</a>]]></description>')["video"]
# setting is remembered; old kept stories get a mark
n.no_video=True; n.save(); assert z.News(q).no_video is True
os.makedirs("/tmp/ut/s",exist_ok=True); n.store="/tmp/ut/s"
json.dump({"A":[{"title":"Video: x","link":"https://a/1","photo":"","time":1},{"title":"x","link":"https://a/2","photo":"","time":1}]},open("/tmp/ut/s/stories.json","w"))
n.recall(); assert [h["video"] for h in n.cache["A"]]==[True,False]
# read stories: Keep, Hide, Delete
c=z.code; r=z.News(q); r.store=None; assert (r.read_do,r.read_when,r.read,r.gone)==("keep","opened",{},{})
a,b=c("https://a/1"),c("https://a/2"); assert a!=b and len(a)==16 and "/" not in a
r.mark(a,True); r.mark(b,False); assert r.was_read(a) and not r.was_read(b)
r.read_when="shown"; assert r.was_read(a) and r.was_read(b)
r.mark(a,False); assert r.read[a] is True                                                   # opened stays opened
r.unmark(a); r.unmark(b); assert r.was_read(a) and not r.was_read(b)                        # going back a page
r.read_do="hide"; r.drop(b); r.save(look=False); r.save_read(); t=z.News(q)
assert (t.read_do,t.read_when)==("hide","shown") and t.read=={a:True} and list(t.gone)==[b] and not r.unsaved
for i in range(z.READ_KEEP+10): r.mark(str(i),False)
assert len(r.read)==z.READ_KEEP and a not in r.read and str(z.READ_KEEP+9) in r.read
for i in range(z.GONE_KEEP+10): r.drop("g%d"%i)
assert len(r.gone)==z.GONE_KEEP and b not in r.gone
for bad in ('{"x":','[1]','null','','{"read":{"x":true},"gone":5}'):
    open(z.READ,"w").write(bad); assert z.News(q).gone=={},bad
# the files of build 15 are understood
open(z.READ,"w").write('{"abc":true,"def":false}'); json.dump({"hide_read":"shown","on":[]},open(z.NEWS,"w"))
t=z.News(q); assert t.read=={"abc":True,"def":False} and (t.read_do,t.read_when)==("hide","shown")
json.dump({"hide_read":"off","read_do":"odd","on":[]},open(z.NEWS,"w")); assert z.News(q).read_do=="keep"
# purge: gone now, gone when the site sends them again, only newer ones come
os.remove(z.READ); os.remove(z.NEWS); data.clear(); data.update(A=3,B=3)
while not q.empty(): q.get()
g=z.News(q); g.store=None; g.sources=[{"name":"A","site":"a","on":True,"urls":["a.x"]},{"name":"B","site":"b","on":True,"urls":["b.x"]}]
g.check(); assert len(q.get()[1])==6 and len(g.stored())==6
g.purge(["A"]); assert len(g.stored())==3 and not g.stored(["A"])
g.asked.clear(); g.check(); assert sorted(h["link"] for h in q.get()[1])==["B0","B1","B2"] and g.status["A"] is None
data["A"]=4; g.asked.clear(); g.check(); assert [h["link"] for h in q.get()[1] if h["by"]=="A"]==["A3"]
g.purge(None); g.check(); assert q.get()[1]==[] and not g.stored()
t=z.News(q); assert len(t.gone)==7                                                         # also after a restart
# last sync: only a good answer counts; kept after a restart; damaged files do no harm
import time as T
data.clear(); data.update(A=2,B=0); g.synced.clear(); g.asked.clear(); g.check()
assert abs(g.synced["A"]-T.time())<5 and "B" not in g.synced
g.synced["A"]=5; g.asked.clear(); data["A"]=0; g.check(); assert g.synced["A"]==5 and g.status["A"]
g.save_sync(); assert z.News(q).synced=={"A":5}
g.synced["A"]=6; g.save_sync(3600); assert z.News(q).synced=={"A":5}; g.save_sync(); assert z.News(q).synced=={"A":6}
g.forget("A"); assert "A" not in g.synced
for bad in ('{"x":','[1]','null','','{"a":"b","c":true,"d":-1,"e":1e99}'):
    open(z.SYNC,"w").write(bad); assert z.News(q).synced=={},bad
d=T.mktime((2026,12,31,9,5,0,0,0,-1)); real=T.time; z.time.time=lambda: d+60
assert z.sync_time(d)=="31 Dec 09:05" and z.sync_time(None)=="never" and z.sync_time(d-400*86400).endswith(" 2025"); z.time.time=real
# paused: the stories in the box stay next to each other, whatever comes in
L=lambda s: [{"link":x} for x in s]; J=lambda d: "".join(h["link"] for h in d)
assert J(z.around(L("nabxcyd"),["a","b","c","d"]))=="nabcdxy" and J(z.around(L("xyz"),["a"]))=="xyz" and J(z.around(L("ba"),["a","b","q"]))=="ab"
# night hours
N=z.is_night
assert not N("off",23) and N("always",12) and N("21",21) and N("21",2) and not N("21",6) and not N("21",20) and N("20",20)
day=z.BG; z.use_colours(True); assert z.BG!=day and z.NIGHT and z.lit("#ffffff")!="#ffffff"
z.use_colours(False); assert z.BG==day and z.lit("#ffffff")=="#ffffff" and z.Black.ink=="#f2f6f4" and z.White.card=="#ffffff"
# own names: taken over once from an older program, then read from home.json
z.HOME="/tmp/ut/home.json"
if os.path.exists(z.HOME): os.remove(z.HOME)
open("/tmp/ut/old.py","w").write('TIMERS = [("Hall_Lamp", "left")]\nMOTORS = [("Well", 1.5)]\nORDER = ["Hall Lamp",\n  "Well"]\nx(text="ABC build %d, %s" % (VERSION, BUILT))\n')
assert not z.keep_home("/tmp/ut/none.py") and not z.keep_home(PANEL) and not os.path.exists(z.HOME)
assert z.keep_home("/tmp/ut/old.py") and not z.keep_home("/tmp/ut/old.py")
z.load_home(); assert (z.TIMERS,z.MOTORS,z.ORDER,z.LABEL)==([("Hall_Lamp","left")],[("Well",1.5)],["Hall Lamp","Well"],"ABC")
H=z.read_home
assert H(None)=={} and H({"timers":5,"motors":[["a","x"]],"order":"a","label":3})=={} and H({"timers":[["a","up"]]})=={} and H({"motors":[["a",2]]})=={"MOTORS":[("a",2.0)]}
print(os.path.basename(PANEL), "unit tests: all passed")

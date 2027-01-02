"""Keyless online catalog. External-only sources never fetch media."""
import hashlib,html,json,re,os,tempfile
from urllib.parse import quote,urlencode,urlsplit
from urllib.request import build_opener,Request,HTTPRedirectHandler
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtWidgets import QApplication,QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QListWidget,QComboBox,QLineEdit
from PySide6.QtCore import QTimer,Qt,QUrl
from PySide6.QtGui import QPixmap,QDesktopServices
N="https://images-api.nasa.gov";W="https://commons.wikimedia.org"
PROVIDERS=["NASA","Wikimedia Commons","MotionBGs","WallsFlow","Steam Workshop","Wallhaven"]
MAX=128*1024*1024
HOSTS={"images-api.nasa.gov","images-assets.nasa.gov","commons.wikimedia.org","upload.wikimedia.org","thumb.wikimedia.org","wallhaven.cc","th.wallhaven.cc","science.nasa.gov","assets.science.nasa.gov"}
def safe(url):
    u=urlsplit(url)
    return u.scheme=="https" and u.hostname in HOSTS and not u.username and not u.password and u.port in (None,443)
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def fetch(url,cap=6*1024*1024):
    url=url.replace(" ","%20")
    if not safe(url):raise ValueError("Untrusted provider URL")
    with build_opener(NoRedirect()).open(Request(url,headers={"User-Agent":"AllWallpaper/2.3.0 (desktop wallpaper catalog)"}),timeout=25) as r:
        if r.status!=200:raise ValueError("Unexpected provider response")
        if r.headers.get("Content-Length","").isdigit() and int(r.headers["Content-Length"])>cap:raise ValueError("Provider response too large")
        data=r.read(cap+1)
    if len(data)>cap:raise ValueError("Provider response too large")
    return data
def api(base,params):
    d=json.loads(fetch(base+"?"+urlencode(params)))
    if "error" in d:raise ValueError("Provider API busy or unavailable")
    return d
def plain(s):return html.unescape(re.sub(r"<[^>]*>","",str(s)))[:500]
def external_url(provider,q):
    q2=quote(q,safe="")
    return {2:"https://motionbgs.com/search?q="+q2,3:"https://wallsflow.com/live-wallpapers/",4:"https://steamcommunity.com/workshop/browse/?appid=431960&searchtext="+q2,5:"https://wallhaven.cc/search?q="+q2+"&purity=100"}.get(provider,"")
def search(provider,q,page):
    out=[]
    if provider==5:
        d=api("https://wallhaven.cc/api/v1/search",dict(q=q,purity="100",categories="100",page=page))
        for i in d["data"]:
            if i.get("purity")=="sfw":out.append(dict(title="Wallpaper "+i["id"],author="Wallhaven community",license="Static image; review source rights",source=i["url"],thumb=i["thumbs"]["small"],allowed=False))
        return out,page<d["meta"]["last_page"],"Wallhaven · static images"
    if provider==0 and q.lower().startswith("svs:"):
        query=q[4:].strip() or "moon"
        rows=api("https://science.nasa.gov/wp-json/wp/v2/search",dict(search=query,per_page=24,page=page))
        for row in rows:
            u=row.get("url","")
            if not u.startswith("https://science.nasa.gov/svs/"):continue
            known=u=="https://science.nasa.gov/svs/moon-phases-loop/"
            prefix="https://assets.science.nasa.gov/content/dam/science/cds/svs/a000000/a004300/a004310/"
            out.append(dict(title=plain(row["title"]),author="NASA GSFC / Ernie Wright" if known else "NASA SVS",license="NASA media guidelines; review source",license_url="https://www.nasa.gov/nasa-brand-center/images-and-media/",source=u,thumb=prefix+"moon-0060_thm.png" if known else "",asset=prefix+"moon_1080p30.mp4" if known else "",allowed=known,ext="mp4",size=3531801,sha256="e93f39b62e5d306a87b2a3ce3a6760d3246c52d875c17ffdbee68da6510acdf1",sha1=""))
        return out,len(rows)==24,"NASA SVS · live search (reviewed media only)"
    if provider==0:
        d=api(N+"/search",dict(q=q,media_type="video",page=page,page_size=12))["collection"]
        for i in d["items"]:
            m=i["data"][0];uid=m["nasa_id"];desc=(m.get("description","")+" "+uid).lower()
            eligible=any(t in desc for t in ("silent animation","silent video","without audio","no audio","notextnoaudio")) and not any(t in desc for t in ("music","soundtrack","courtesy","provided by","third-party","national anthem","copyright","spacex","roscosmos"))
            thumb=next((t["href"] for t in i.get("links",[]) if t.get("rel") in ("preview","alternate") and safe(t["href"])),"")
            out.append(dict(title=plain(m.get("title",uid)),author="NASA / "+plain(m.get("center","")),license="NASA media guidelines; review source",license_url="https://www.nasa.gov/nasa-brand-center/images-and-media/",source="https://images.nasa.gov/details/"+quote(uid,safe=""),thumb=thumb,asset=N+"/asset/"+quote(uid,safe=""),allowed=eligible,ext="mp4",size=MAX,sha1="",description=plain(m.get("description",""))))
        return out,page*12<d["metadata"]["total_hits"],"NASA · live search"
    base=W+"/w/api.php"
    params=dict(action="query",prop="videoinfo",viprop="url|size|mime|extmetadata|metadata|sha1",viurlwidth=400,format="json")
    try:
        d=api(base,params|dict(generator="search",gsrnamespace=6,gsrsearch="filetype:video "+q,gsrlimit=12,gsroffset=(page-1)*12));more="continue" in d;mode="Commons · live search"
    except Exception:
        r=api(W+"/w/rest.php/v1/search/page",dict(q=q+" filetype:video",limit=100))
        ids=[p["id"] for p in r["pages"] if p["key"].startswith("File:")]
        current=ids[(page-1)*12:page*12];more=page*12<len(ids)
        d=api(base,params|dict(pageids="|".join(map(str,current)))) if current else {};mode="Commons · REST fallback (up to 100 results)"
    for p in d.get("query",{}).get("pages",{}).values():
        if not p.get("videoinfo"):continue
        i=p["videoinfo"][0];m=i.get("extmetadata",{});get=lambda k:m.get(k,{}).get("value","")
        lic=plain(get("LicenseShortName"));meta={j["name"]:j["value"] for j in i.get("metadata",[])};ext=p["title"].rsplit(".",1)[-1].lower()
        if ext not in ("mp4","webm","ogv"):continue
        ok=bool(re.fullmatch(r"Public Domain|CC0(?: 1.0)?|CC BY(?:-SA)? [1-4]\.\d",lic,re.I)) and "video" in meta and "audio" not in meta and not get("Restrictions").strip() and 0<i["size"]<=MAX and bool(i.get("sha1")) and ext!="ogv"
        out.append(dict(title=plain(p["title"][5:]),author=plain(get("Artist")),license=lic,license_url=get("LicenseUrl"),source=i["descriptionurl"],thumb=i.get("thumburl",""),asset=i["url"],allowed=ok,ext=ext,size=i["size"],sha1=i.get("sha1",""),description=plain(get("ImageDescription"))))
    return out,more,mode
def silent_mp4(data):
    # ISO BMFF handler boxes identify tracks, without decoding.
    tracks=[]
    def walk(start,end,depth):
        if depth>8:return
        while start+8<=end:
            size=int.from_bytes(data[start:start+4],"big");kind=data[start+4:start+8];head=8
            if size==1 and start+16<=end:size=int.from_bytes(data[start+8:start+16],"big");head=16
            if size==0:size=end-start
            if size<head or start+size>end:return
            if kind in (b"moov",b"trak",b"mdia"):walk(start+head,start+size,depth+1)
            elif kind==b"hdlr" and size>=head+12:tracks.append(data[start+head+8:start+head+12])
            start+=size
    walk(0,len(data),0)
    return bool(tracks) and all(t==b"vide" for t in tracks)
def atomic(path,raw):
    if path.is_file() and not path.is_symlink() and path.read_bytes()==raw:return
    f=tempfile.NamedTemporaryFile(dir=path.parent,delete=False)
    try:
        with f:f.write(raw)
        os.link(f.name,path)
    finally:os.unlink(f.name)
def download(i,folder):
    if not i["allowed"]:raise ValueError("Rights or silent track not confirmed")
    url=i["asset"]
    if url.startswith(N+"/asset/"):
        entries=api(url,{})["collection"]["items"]
        urls=[v["href"].replace("http://images-assets.nasa.gov/","https://images-assets.nasa.gov/",1) for v in entries]
        data=None
        for suffix in ("~orig.mp4","~medium.mp4","~small.mp4"):
            u=next((v for v in urls if v.endswith(suffix) and safe(v)),"")
            if not u:continue
            try:
                b=fetch(u,MAX)
                if silent_mp4(b):data=b;url=u;break
            except Exception:continue
        if data is None:raise ValueError("No verified silent MP4 within 128 MiB")
    else:
        data=fetch(url,i["size"])
        if len(data)!=i["size"] or (hashlib.sha256(data).hexdigest()!=i["sha256"] if i.get("sha256") else hashlib.sha1(data).hexdigest()!=i["sha1"]):raise ValueError("Provider digest mismatch")
    if i["ext"]=="mp4" and not silent_mp4(data) or i["ext"]=="webm" and not data.startswith(b"\x1a\x45\xdf\xa3"):raise ValueError("Unexpected media format or audio track")
    h=hashlib.sha256(data).hexdigest();folder.mkdir(parents=True,exist_ok=True)
    p=folder/(h[:24]+"."+i["ext"]);atomic(p.with_suffix(p.suffix+".json"),json.dumps({**i,"download_url":url,"sha256":h},ensure_ascii=False,indent=2).encode());atomic(p,data);return p,h
class Online(QDialog):
    def __init__(self,owner):
        super().__init__(owner);self.owner=owner;self.setWindowTitle("Online live wallpaper search");self.pool=ThreadPoolExecutor(max_workers=1);self.future=None;self.page=1;self.more=False;self.item=None;self.saved=None
        self.timer=QTimer(self);self.timer.timeout.connect(self.poll);self.timer.start(100)
        root=QVBoxLayout(self);row=QHBoxLayout();root.addLayout(row)
        self.provider=QComboBox();self.provider.addItems(PROVIDERS);row.addWidget(self.provider);self.term=QLineEdit("animation");self.term.setToolTip("NASA: use svs:Moon Phases Loop for the SVS archive");self.term.setMaxLength(100);row.addWidget(self.term)
        def btn(label,fn,container):
            b=QPushButton(label);b.clicked.connect(fn);container.addWidget(b);return b
        self.find=btn("Search",lambda:self.start(1),row);self.browser=btn("Open on website",self.external,row);self.browser.setEnabled(False);self.provider.currentIndexChanged.connect(self.provider_changed)
        self.prev=btn("Previous",lambda:self.start(self.page-1,False),row);self.next=btn("Next",lambda:self.start(self.page+1,False),row);self.prev.setEnabled(False);self.next.setEnabled(False)
        body=QHBoxLayout();root.addLayout(body);self.list=QListWidget();self.list.setFixedWidth(265);body.addWidget(self.list);self.preview=QLabel("Select a result for a still preview");self.preview.setFixedSize(420,240);self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter);body.addWidget(self.preview)
        self.meta=QLabel();self.status=QLabel("Search NASA, Commons, or Wallhaven. Other sources open in your browser.")
        for label in (self.meta,self.status):label.setTextFormat(Qt.TextFormat.PlainText);label.setWordWrap(True);label.setMaximumWidth(700);root.addWidget(label)
        row=QHBoxLayout();root.addLayout(row)
        self.copy=btn("Copy query",lambda: QApplication.clipboard().setText(self.term.text()),row);self.copy.setVisible(False);self.source=btn("Open source / rights",self.open_source,row);self.get=btn("Download video",self.save,row);self.apply=btn("Apply saved video",self.play,row)
        for b in (self.source,self.get,self.apply):b.setEnabled(False)
        self.list.currentRowChanged.connect(self.select);self.term.returnPressed.connect(lambda:self.start(1))
    def provider_changed(self,n):
        self.browser.setEnabled(n>=2)
        self.copy.setVisible(n==3)
        if n==3:self.status.setText("WallsFlow native search not confirmed. Open its catalog and Copy query.")
    def external(self):
        u=external_url(self.provider.currentIndex(),self.term.text())
        if u:QDesktopServices.openUrl(QUrl(u))
    def open_source(self):
        u=self.item["source"]
        if urlsplit(u).scheme=="https" and urlsplit(u).hostname in ("commons.wikimedia.org","images.nasa.gov","science.nasa.gov","wallhaven.cc"):QDesktopServices.openUrl(QUrl(u))
    def work(self,fn,done):
        if self.future:return
        self.future=self.pool.submit(fn);self.on_result=done
        for b in (self.list,self.find,self.prev,self.next,self.get,self.apply):b.setEnabled(False)
    def poll(self):
        if not self.future or not self.future.done():return
        f=self.future;self.future=None;self.list.setEnabled(True);self.find.setEnabled(True)
        try:self.on_result(f.result())
        except Exception as e:self.status.setText(str(e)[:300])
        self.prev.setEnabled(self.page>1);self.next.setEnabled(self.more);self.get.setEnabled(bool(self.item and self.item["allowed"]));self.apply.setEnabled(bool(self.saved and self.owner.live.tool))
    def start(self,page,new=True):
        if self.future:return
        if new:
            self.query=(self.provider.currentIndex(),self.term.text().strip() or "animation")
            if self.query[0] in (2,3,4):
                self.status.setText("WallsFlow native search not confirmed. Copy query, then search on its site." if self.query[0]==3 else "Browser search. Download on provider site only where permitted.");self.external();return
        self.item=None;self.saved=None;self.source.setEnabled(False);self.preview.clear();self.meta.clear();self.list.clear();self.more=False;self.page=page;self.status.setText("Searching…")
        def done(r):
            self.items,self.more,mode=r;self.status.setText(f"{mode} · Page {page} · {len(self.items)} results");self.list.addItems([i["title"] for i in self.items])
        self.work(lambda:search(*self.query,page),done)
    def select(self,n):
        if n<0 or self.future:return
        self.item=self.items[n];self.saved=None;self.apply.setEnabled(False);i=self.item
        self.meta.setText(i["title"]+"\n"+i["author"]+" · "+i["license"]+"\n"+("Eligible; review rights. Silent format checked on download." if i["allowed"] else "Direct video download unavailable."))
        self.source.setEnabled(True);self.preview.setText("Loading preview…")
        def done(data):
            pix=QPixmap()
            if not pix.loadFromData(data):raise ValueError("Preview unavailable")
            self.preview.setPixmap(pix.scaled(self.preview.size(),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        if i["thumb"]:self.work(lambda:fetch(i["thumb"],2*1024*1024),done)
        else:self.preview.setText("No preview");self.get.setEnabled(i["allowed"])
    def save(self):
        self.status.setText("Downloading and verifying…")
        def done(r):self.saved=r;self.status.setText("Saved video and attribution JSON. Apply requires Frame.")
        self.work(lambda:download(self.item,self.owner.directory/"Motion"/"Online"),done)
    def play(self):
        try:
            p,h=self.saved
            if p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=h:raise ValueError("Saved file changed")
            self.owner.live.start(p,"fill",False);self.status.setText("Playback started.")
        except Exception as e:self.status.setText(str(e)[:300])

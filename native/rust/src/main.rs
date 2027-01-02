#![cfg_attr(windows,windows_subsystem="windows")]

mod catalog;
mod install;
mod frame_live;
mod motion;
mod online_motion;
mod theme;
mod view;

use catalog::{Catalog,Decoded,Folder,Photo,State,THUMB_LIMIT};
use eframe::egui::{self,*};
use std::{
    collections::{HashMap,HashSet,VecDeque},
    path::PathBuf,
    sync::{mpsc::{channel,Sender,Receiver},Arc},
    thread,
    time::{Duration,Instant},
};

const ICON:&[u8]=include_bytes!("../../desktop/icon.png");
const BUNDLED:&[u8]=include_bytes!("../../catalog.json");
const TITLE:&str="All Wallpaper • Rust Edition";
const TABS:[&str;4]=["Library","Browse","Favorites","Playlists"];
const SORT:[&str;4]=["Default order","Name","Smallest first","Largest first"];
const TYPES:[&str;6]=["All formats","JPEG","PNG","WebP","Under 1 MiB","Local files"];
const PLACEMENTS:[&str;3]=["Fill","Fit","Original"];
const PAGE_CACHE:usize=64;
#[derive(PartialEq,Eq,Clone,Copy)]
enum Dialog { Online,Discover,Albums,Settings,Live,Filter,Sort,Placement,Confirm,Lists,Add,Delete }
enum Message {
    Catalog(Result<Catalog,String>),
    Album(Folder,Result<Vec<Photo>,String>),
    Image(Photo,bool,Result<Decoded,String>),
    Applied(Result<(),String>),
    Imported(Vec<PathBuf>),
    Saved(Result<(),String>),
}
struct Original { path:String,raw:Arc<Vec<u8>>,texture:TextureHandle,size:(u32,u32) }
struct Gallery {
    online:online_motion::Online,motion:motion::Library,live:frame_live::Session,
    ctx:Context, agent:ureq::Agent, tx:Sender<Message>,rx:Receiver<Message>,
    cat:Catalog, state:State,tab:usize,album:Option<Folder>,album_photos:Vec<Photo>,
    filter:usize,sort:usize,query:String,album_query:String,page:usize,filtered:Vec<Photo>,
    explicit:bool,new_list:String,
    selected:Option<Photo>,original:Option<Original>,thumbs:HashMap<String,TextureHandle>,
    queue:VecDeque<String>,errors:HashMap<String,String>,pending:HashSet<String>,
    refreshing:bool,loading_album:bool,applying:bool,dialog:Option<Dialog>,
    note:Option<(Instant,String)>,test:bool,started:Instant,snapshot:bool,
    preview:Option<Instant>,was_fullscreen:bool,cycle:bool,cycle_start:Instant,
}
fn contains(list:&[Photo],p:&Photo)->bool{list.iter().any(|q|q.0==p.0)}
fn toggle(list:&mut Vec<Photo>,p:&Photo){
    if contains(list,p){list.retain(|q|q.0!=p.0);}else{list.push(p.clone());}
}
fn texture(ctx:&Context,key:&str,img:&image::RgbaImage)->TextureHandle{
    let color=ColorImage::from_rgba_unmultiplied([img.width() as usize,img.height() as usize],img.as_raw());
    ctx.load_texture(key,color,TextureOptions::LINEAR)
}
impl Gallery {
    fn new(ctx:&Context,test:bool,offline:bool)->Self{
        theme::init(ctx);
        let (tx,rx)=channel();
        let mut ui=Self{
            online:online_motion::Online::default(),motion:motion::Library::default(),live:frame_live::Session::new(),
            ctx:ctx.clone(),agent:catalog::network(),tx,rx,
            cat:catalog::parse(BUNDLED).expect("bundled catalog"),
            state:if test {State{scale:1,..Default::default()}} else {State::read()},
            tab:0,album:None,album_photos:vec![],filter:0,sort:0,
            query:String::new(),album_query:String::new(),page:0,filtered:vec![],
            explicit:false,new_list:String::new(),selected:None,original:None,thumbs:HashMap::new(),queue:VecDeque::new(),
            errors:HashMap::new(),pending:HashSet::new(),
            refreshing:false,loading_album:false,applying:false,dialog:None,
            note:None,test,started:Instant::now(),snapshot:false,preview:None,
            was_fullscreen:false,cycle:false,cycle_start:Instant::now(),
        };
        ui.update_list();
        if offline {ui.pending.extend(ui.filtered.iter().map(|p|p.0.clone()));}
        else {ui.refresh();}
        ui
    }
    fn spawn(&self,job:impl FnOnce()->Message+Send+'static){
        let (ctx,tx)=(self.ctx.clone(),self.tx.clone());
        thread::spawn(move || {let _=tx.send(job()); ctx.request_repaint();});
    }
    fn notify(&mut self,msg:impl Into<String>){self.note=Some((Instant::now(),msg.into()));}
    fn save_state(&mut self){
        if !self.test && self.state.save().is_err(){self.notify("Could not save your library.");}
    }
    fn refresh(&mut self){
        if self.refreshing{return;}
        self.refreshing=true;
        self.errors.clear();
        let agent=self.agent.clone();
        self.spawn(move ||Message::Catalog(catalog::load_catalog(&agent)));
    }
    fn open(&mut self,f:Folder){
        if self.loading_album{return;}
        self.dialog=None;
        self.loading_album=true;
        let agent=self.agent.clone();
        self.spawn(move ||{let result=catalog::load_album(&agent,&f);Message::Album(f,result)});
    }
    fn import(&self){
        if self.test{return;}
        self.spawn(||Message::Imported(rfd::FileDialog::new().add_filter("Wallpapers",
            &["png","jpeg","jpg","webp"]).pick_files().unwrap_or_default()));
    }
    fn add(&mut self,files:Vec<PathBuf>){
        if self.test || files.is_empty(){return;}
        let mut added=0;
        for f in files {
            if let Some(p)=Photo::import(&f){
                if !contains(&self.state.imports,&p){
                    self.state.imports.insert(0,p); added+=1;
                }
            }
        }
        if added>0{self.save_state();self.switch(0);self.notify(format!("Added {added} local images"));}
        else{self.notify("Choose new JPEG, PNG or WebP files up to 40 MiB.");}
    }
    fn select(&mut self,item:Option<Photo>){
        if self.selected!=item{
            self.original=None;
            self.explicit=false;
            if self.dialog==Some(Dialog::Confirm){self.dialog=None;}
            self.selected=item;
        }
    }
    fn update_list(&mut self){
        let mut items=match self.tab {
            1=>self.album_photos.clone(),
            2=>self.state.favorites.clone(),
            3=>self.state.playlist().to_vec(),
            _=>self.state.imports.iter().chain(&self.cat.chosen).cloned().collect(),
        };
        let q=self.query.trim().to_lowercase();
        items.retain(|item|{
            let kind=item.kind();
            let matched=match self.filter{1=>kind=="JPEG"||kind=="JPG",2=>kind=="PNG",3=>kind=="WEBP",4=>item.1<1048576,5=>item.local(),_=>true};
            matched && (q.is_empty()||item.title().to_lowercase().contains(&q)||item.0.to_lowercase().contains(&q))
        });
        match self.sort {
            1=>items.sort_by_cached_key(|item|item.title().to_lowercase()),
            2=>items.sort_by_key(|item|item.1),
            3=>items.sort_by_key(|item|std::cmp::Reverse(item.1)),
            _=>{}
        }
        self.page=0;
        self.select(items.first().cloned());
        self.filtered=items;
    }
    fn switch(&mut self,tab:usize){
        self.tab=tab;self.query.clear();self.filter=0;self.sort=0;self.dialog=None;
        self.update_list();
    }
    fn deferred(&self,p:&Photo)->bool{
        p.1>THUMB_LIMIT && !p.local() && !self.explicit && !self.cycle
    }
    fn request(&mut self,p:&Photo,full:bool){
        if full && self.deferred(p){return;}
        if self.pending.contains(&p.0) || self.errors.contains_key(&p.0) || self.pending.len()>=4{return;}
        if !full && (self.thumbs.contains_key(&p.0)||p.1>THUMB_LIMIT && !p.local()){return;}
        if full && self.original.as_ref().is_some_and(|v|v.path==p.0){return;}
        self.pending.insert(p.0.clone());
        let (agent,item)=(self.agent.clone(),p.clone());
        self.spawn(move || {
            let data=catalog::load_image(&agent,&item,full);
            Message::Image(item,full,data)
        });
    }
    fn process(&mut self){
        while let Ok(msg)=self.rx.try_recv(){
            match msg{
                Message::Catalog(result)=>{
                    self.refreshing=false;
                    match result{
                        Ok(new)=>{
                            self.cat=new;
                            if self.tab==0 {self.update_list();}
                            if self.tab==1 {
                                if let Some(f)=&self.album{
                                    if let Some(new)=self.cat.folders.iter().find(|v|v.path==f.path).cloned(){
                                        self.open(new);
                                    }else{self.switch(0);}
                                }
                            }
                        },
                        Err(e)=>self.notify(format!("Using saved catalog. {e}")),
                    }
                },
                Message::Album(f,result)=>{
                    self.loading_album=false;
                    match result{
                        Ok(items)=>{self.album=Some(f);self.album_photos=items;self.switch(1);}
                        Err(e)=>self.notify(e),
                    }
                },
                Message::Image(item,full,result)=>{
                    let path=item.0;
                    self.pending.remove(&path);
                    match result{
                        Ok(data)=>{
                            let original=full && self.selected.as_ref().is_some_and(|p|p.0==path);
                            if !self.thumbs.contains_key(&path){
                                if self.queue.len()>=PAGE_CACHE{
                                    if let Some(old)=self.queue.pop_front(){self.thumbs.remove(&old);}
                                }
                                let handle=if full{
                                    texture(&self.ctx,&path,&image::imageops::thumbnail(&data.pixels,360,
                                        (360.0*data.pixels.height() as f64/data.pixels.width() as f64).clamp(1.,540.) as u32))
                                } else {texture(&self.ctx,&path,&data.pixels)};
                                self.queue.push_back(path.clone());
                                self.thumbs.insert(path.clone(),handle);
                            }
                            if original {
                                self.original=Some(Original{texture:texture(&self.ctx,"preview",&data.pixels),
                                    size:data.dimensions,raw:Arc::new(data.original),path});
                            }
                        }
                        Err(e)=>{self.errors.insert(path,e);}
                    }
                }
                Message::Applied(r)=>{
                    self.applying=false;
                    if r.is_ok() && self.live.stop().is_err(){
                        self.notify("Wallpaper set, but could not stop Frame.");
                        continue;
                    }
                    self.notify(r.err().unwrap_or_else(||"Wallpaper set".into()));
                }
                Message::Imported(v)=>self.add(v),
                Message::Saved(r)=>self.notify(r.err().unwrap_or_else(||"Saved original".into())),
            }
        }
    }
    fn apply(&mut self){
        if self.test || self.applying{return;}
        if let Some(orig)=&self.original{
            let data=orig.raw.clone();
            let scale=self.ctx.pixels_per_point();
            let screen=self.ctx.input(|i|i.viewport().monitor_size.unwrap_or(i.screen_rect().size()))*scale;
            let mode=self.state.placement;
            self.applying=true;
            self.spawn(move ||Message::Applied(install::apply(&data,(screen.x as u32,screen.y as u32),mode)));
        }
    }
    fn save_original(&self){
        if self.test{return;}
        if let (Some(item),Some(orig))=(&self.selected,&self.original){
            let data=orig.raw.clone();
            let ext=match image::guess_format(&data){
                Ok(image::ImageFormat::Png)=>"png", Ok(image::ImageFormat::WebP)=>"webp", _=>"jpg",
            };
            let title:String=item.title().chars().filter(|c|c.is_alphanumeric()||" -_".contains(*c)).take(72).collect();
            self.spawn(move ||{
                let path=rfd::FileDialog::new().set_file_name(format!("{title}.{ext}")).save_file();
                match path{
                    Some(path)=>Message::Saved(std::fs::write(path,&*data).map_err(|_|"Could not save the image.".into())),
                    None=>Message::Imported(vec![]),
                }
            });
        }
    }
}

impl eframe::App for Gallery {
    fn update(&mut self,ctx:&Context,_frame:&mut eframe::Frame){
        self.process();
        if self.live.poll(){ctx.request_repaint_after(Duration::from_secs(1));}
        self.render(ctx);
        if self.test{
            if let Some(image)=ctx.input(|i|i.events.iter().find_map(|e|match e{
                Event::Screenshot{image,..}=>Some(image.clone()),_=>None
            })){
                let pixels:Vec<u8>=image.pixels.iter().flat_map(|c|c.to_array()).collect();
                let output=std::env::var_os("GALLERY_SCREENSHOT_DIR").map(PathBuf::from).unwrap_or_else(||".".into());
                std::fs::create_dir_all(&output).expect("screenshot directory");
                image::save_buffer(output.join("gallery.png"),&pixels,image.size[0] as u32,image.size[1] as u32,
                    image::ColorType::Rgba8).expect("save gallery");
                ctx.send_viewport_cmd(ViewportCommand::Close);
            }
            if !self.snapshot && ((self.original.is_some() && self.pending.is_empty() && !self.refreshing)
                    || self.started.elapsed().as_secs()>=25){
                self.snapshot=true;ctx.send_viewport_cmd(ViewportCommand::Screenshot(Default::default()));
            }
            if self.started.elapsed().as_secs()>=35{panic!("No screenshot event received");}
            ctx.request_repaint_after(Duration::from_millis(150));
        }
    }
}
fn smoke_test(){
    let ctx=Context::default();
    let mut gallery=Gallery::new(&ctx,true,true);
    assert!(!gallery.filtered.is_empty()||!gallery.cat.folders.is_empty());
    assert!(catalog::decode(ICON).is_ok());
    gallery.dialog=Some(Dialog::Online);
    assert!(!ctx.run(RawInput::default(),|ctx|gallery.render(ctx)).shapes.is_empty());
    gallery.dialog=None;
    for (w,h) in [(1280.,720.),(960.,620.)]{
        let input=RawInput{screen_rect:Some(theme::rect(0.,0.,w,h)),..Default::default()};
        let output=ctx.run(input,|ctx|gallery.render(ctx));
        assert!(!output.shapes.is_empty());
    }
}
fn main()->eframe::Result{
    if cfg!(windows) {
        let mode=catalog::portable_root().and_then(|p|{if let Some(folder)=&p{catalog::check_portable(folder)?;}Ok(p)});
        match mode{
            Ok(p)=>{
                if std::env::args_os().any(|v|v=="--portable-check"){assert!(p.is_some());return Ok(())}
                if std::env::args_os().any(|v|v=="--installed-check"){assert!(p.is_none());return Ok(())}
            },
            Err(e)=>{
                rfd::MessageDialog::new().set_title("Portable storage unavailable")
                    .set_description(format!("The data folder beside this EXE is not writable. Move the portable app to a writable folder. No AppData fallback.
{e}"))
                    .set_level(rfd::MessageLevel::Error).show();
                std::process::exit(1);
            }
        }
    }

    if std::env::args_os().any(|v|v=="--smoke-test"){smoke_test();return Ok(());}
    let test=std::env::args_os().any(|v|v=="--window-test");
    let logo=image::load_from_memory(ICON).expect("icon").into_rgba8();
    let icon=IconData{width:logo.width(),height:logo.height(),rgba:logo.into_raw()};
    let options=eframe::NativeOptions{
        viewport:ViewportBuilder::default().with_inner_size([1380.,730.])
            .with_min_inner_size([960.,620.]).with_icon(icon),
        ..Default::default()
    };
    eframe::run_native(TITLE,options,Box::new(move |cc|Ok(Box::new(Gallery::new(&cc.egui_ctx,test,false)))))
}
#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn gallery_frames(){smoke_test();}
    #[test]
    fn live_panel_renders_offline(){
        let ctx=Context::default();
        let mut app=Gallery::new(&ctx,true,true);
        app.dialog=Some(Dialog::Live);
        let out=ctx.run(RawInput::default(),|ctx|app.render(ctx));
        assert!(!out.shapes.is_empty());
        assert!(!app.live.poll());
    }
    #[test]
    fn large_originals_and_lists(){
        let mut ui=Gallery::new(&Context::default(),true,true);
        let item=Photo("nested/New photo.webp".to_string(),8*1024*1024,String::new());
        assert!(ui.deferred(&item));
        ui.explicit=true;
        assert!(!ui.deferred(&item));
        ui.state.playlist_name="Day".into();
        ui.state.playlists.insert("Day".into(),vec![item.clone()]);
        ui.state.playlists.insert("Night".into(),vec![]);
        ui.switch(3);
        assert_eq!(ui.filtered,vec![item]);
        ui.state.playlist_name="Night".into();
        ui.switch(3);
        assert!(ui.filtered.is_empty());
    }
    #[test]
    fn persistent_identity(){
        let mut list=vec![];
        let a=Photo("test.webp".into(),123,"First".into());
        let b=Photo("test.webp".into(),456,"Updated".into());
        toggle(&mut list,&a);
        assert!(contains(&list,&b));toggle(&mut list,&b);assert!(list.is_empty());
    }
}

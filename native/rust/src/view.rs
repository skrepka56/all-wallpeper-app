use super::*;
use crate::theme::*;

impl Gallery{
    pub fn render(&mut self,ctx:&Context){
        if ctx.input(|i|i.key_pressed(Key::Escape)){
            if self.preview.is_some(){self.finish_preview(false);}else{self.dialog=None;}
        }
        if self.preview.is_none() && self.dialog.is_none(){
            if ctx.input(|i|i.modifiers.command && i.key_pressed(Key::R)){self.refresh();}
            if ctx.input(|i|i.key_pressed(Key::F11)) && self.original.is_some() && !self.applying{
                self.start_preview(false);
            }
            let files=ctx.input(|i|i.raw.dropped_files.iter().filter_map(|d|d.path.clone()).collect());
            self.add(files);
        }
        CentralPanel::default().frame(egui::Frame::default().fill(BG)).show(ctx,|ui|{
            let area=ui.max_rect();
            if self.preview.is_some(){
                self.show_preview(ui,area);
                return;
            }
            let side=(area.width()*0.264).clamp(286.,388.);
            let left=rect(16.,64.,area.width()-side-43.,area.height()-74.);
            let right=rect(area.width()-side-10.,59.,side,area.height()-69.);
            if self.dialog.is_some(){ui.disable();}
            self.nav(ui,area);
            self.toolbar(ui,left);
            if let Some(item)=self.selected.clone(){
                self.request(&item,true);
            }
            self.grid(ui,rect(left.left(),left.top()+47.,left.width(),left.height()-47.));
            self.details(ui,right);
            if let Some((time,msg))=&self.note{
                if time.elapsed().as_secs()<5{
                    let toast=rect(area.center().x-258.,area.bottom()-70.,516.,44.);
                    ui.painter().rect_filled(toast,12,Color32::from_rgb(15,36,49));
                    outline(ui.painter(),toast,12,SKY,1.);
                    center(ui.painter(),toast.shrink(6.),msg,14.,BRIGHT);
                    ctx.request_repaint_after(Duration::from_millis(300));
                }
            }
        });
        if let Some(dialog)=self.dialog{self.popup(ctx,dialog);}
    }
    fn nav(&mut self,ui:&mut Ui,a:Rect){
        let p=ui.painter();
        p.rect_filled(rect(a.left(),a.top(),a.width(),51.),0,SURFACE);
        p.hline(a.x_range(),50.,Stroke::new(1.,EDGE));
        let mut x=14.;
        for (i,name) in TABS.iter().enumerate(){
            let w=[108.,109.,124.,111.][i];
            if control(ui,rect(x,7.,w,36.),name,name,name,if self.tab==i{1}else{3}){
                match i{
                    1=>self.dialog=Some(Dialog::Albums),
                    3=>self.dialog=Some(Dialog::Lists),
                    _=>self.switch(i),
                }
            }
            x+=w+5.;
        }
        if control(ui,rect(x,7.,86.,36.),"motion","Live","Playlists",3){self.dialog=Some(Dialog::Discover);}
        x+=91.;
        if a.width()>1030. && (self.refreshing||self.loading_album||self.applying){
            let message=if self.applying{"Applying…"}else if self.loading_album{"Opening folder…"}else{"Refreshing…"};
            text(p,rect(x+12.,8.,160.,34.),message,14.,MUTED);
        }
        if control(ui,rect(a.right()-241.,7.,105.,36.),"import","Import","Import",3){self.import();}
        if control(ui,rect(a.right()-129.,7.,116.,36.),"prefs","Settings","Settings",3){
            self.dialog=Some(Dialog::Settings);
        }
    }
    fn toolbar(&mut self,ui:&mut Ui,r:Rect){
        let y=r.top();
        let end=r.right();
        let w=(r.width()-451.).clamp(139.,330.);
        let search=rect(r.left(),y,w,35.);
        ui.painter().rect_filled(search,7,Color32::from_rgb(14,19,25));
        outline(ui.painter(),search,7,EDGE,1.);
        icon(ui.painter(),search.left_center()+vec2(18.,0.),"Search",MUTED);
        let response=ui.put(rect(r.left()+34.,y+1.,w-41.,33.),TextEdit::singleline(&mut self.query)
            .font(FontId::proportional(15.)).hint_text("Search wallpapers").frame(false));
        if response.changed(){self.update_list();}
        if self.dialog.is_none() && ui.input(|i|i.modifiers.command && i.key_pressed(Key::F)){response.request_focus();}
        if control(ui,rect(search.right()+10.,y,100.,35.),"filter",
            if self.filter==0{"Filters"}else if self.filter>3{"Active"}else{TYPES[self.filter]},"Filter",if self.filter==0{0}else{4}){
            self.dialog=Some(Dialog::Filter);
        }
        let sort=rect(end-322.,y,135.,35.);
        if control(ui,sort,"sort",SORT[self.sort],"Chevron",0){self.dialog=Some(Dialog::Sort);}
        ui.painter().rect_filled(rect(end-177.,y,132.,35.),7,Color32::from_rgb(12,17,22));
        for (i,name) in ["S","M","L","XL"].iter().enumerate(){
            if button(ui,rect(end-175.+i as f32*32.,y+2.,32.,31.),name,if i==self.state.scale{1}else{3}){
                self.state.scale=i;self.page=0;self.save_state();
            }
        }
        if control(ui,rect(end-35.,y,35.,35.),"sync","","Refresh",0){
            self.thumbs.clear();self.queue.clear();self.original=None;self.refresh();
        }
    }
    fn grid(&mut self,ui:&mut Ui,r:Rect){
        let gap=11.;
        let cols=([5,4,3,2][self.state.scale] as usize).min((r.width()/146.) as usize).max(1);
        let tw=(r.width()+gap)/cols as f32-gap;
        let rows=(((r.height()-28.)/(tw*0.59+gap)).round() as usize).clamp(1,5).min(self.filtered.len().div_ceil(cols).max(1));
        let th=((r.height()-31.+gap)/rows as f32-gap).min(tw*0.76);
        let per=rows*cols;
        let pages=self.filtered.len().div_ceil(per).max(1);
        self.page=self.page.min(pages-1);
        let start=self.page*per;
        let tiles=self.filtered[start..self.filtered.len().min(start+per)].to_vec();
        if tiles.is_empty(){
            center(ui.painter(),r,&(if self.query.trim().is_empty() && self.filter==0{
                match self.tab{2=>"Star a wallpaper to find it here.",3=>"Add a wallpaper to your playlist.",_=>"Open Browse to choose a collection."}
            }else{"No matches. Try a different search or filter."}).to_string(),16.,MUTED);
        }
        for (i,item) in tiles.iter().enumerate(){
            let tile=rect(r.left()+(i%cols) as f32*(tw+gap),r.top()+(i/cols) as f32*(th+gap),tw,th);
            let p=ui.painter();
            p.rect_filled(tile,9,SURFACE);
            let selected=self.selected.as_ref().is_some_and(|s|s.0==item.0);
            let resp=click(ui,tile,("photo",&item.0));
            let star=rect(tile.right()-34.,tile.top()+5.,29.,29.);
            let star_resp=click(ui,star,("favorite",&item.0));
            let favorite=contains(&self.state.favorites,item);
            if resp.clicked() && !star_resp.clicked(){
                self.errors.remove(&item.0);self.select(Some(item.clone()));self.explicit=true;self.request(item,true);
            }
            if !selected{self.request(item,false);}
            if let Some(t)=self.thumbs.get(&item.0){
                image_at(ui,tile,t,true,9);
            }else{
                let placeholder=if self.errors.contains_key(&item.0){"Retry"}
                    else if item.1>THUMB_LIMIT && !self.pending.contains(&item.0){"Click to load"}else{"Loading…"};
                center(p,tile,placeholder,14.,MUTED);
            }
            shade(p,tile);
            text(p,rect(tile.left()+12.,tile.bottom()-33.,tw-24.,30.),&item.title(),15.,BRIGHT);
            if favorite||resp.hovered()||star_resp.hovered(){
                p.circle_filled(star.center(),14.,Color32::from_black_alpha(160));
                icon(p,star.center(),"Favorites",if favorite{SKY}else{BRIGHT});
            }
            if star_resp.clicked(){
                toggle(&mut self.state.favorites,item);self.save_state();
                if self.tab==2{self.update_list();}
            }
            if selected{outline(p,tile.expand(1.),10,SKY,3.2);}
            else {outline(p,tile,9,if resp.hovered(){MUTED}else{EDGE},1.);}
        }
        let y=r.bottom()-25.;
        let label=if self.tab==1{self.album.as_ref().map_or_else(||"Browse".into(),Folder::title)}
            else if self.tab==3 {self.state.playlist_name.clone()}else{TABS[self.tab].to_string()};
        text(ui.painter(),rect(r.left(),y,r.width()-185.,26.),&format!("{} wallpapers   •   {label}",self.filtered.len()),13.5,MUTED);
        if pages>1{
            let mut next=self.page;
            if control(ui,rect(r.right()-151.,y,35.,26.),"prev","‹","",if next==0{5}else{0}){next-=1;}
            center(ui.painter(),rect(r.right()-116.,y,81.,26.),&format!("{} / {pages}",self.page+1),13.,BRIGHT);
            if control(ui,rect(r.right()-35.,y,35.,26.),"next","›","",if next>=pages-1{5}else{0}){next+=1;}
            if ui.rect_contains_pointer(r) && self.dialog.is_none(){
                let wheel=ui.input(|i|i.raw_scroll_delta.y);
                if wheel>10.{next=next.saturating_sub(1);}else if wheel< -10.{next=(next+1).min(pages-1);}
            }
            if self.dialog.is_none(){
                if ui.input(|i|i.key_pressed(Key::PageDown)){next=(next+1).min(pages-1);}
                if ui.input(|i|i.key_pressed(Key::PageUp)){next=next.saturating_sub(1);}
            }
            if next!=self.page{
                self.page=next;
                self.select(self.filtered.get(next*per).cloned());
                ui.ctx().request_repaint();
            }
        }
    }
    fn details(&mut self,ui:&mut Ui,r:Rect){
        let p=ui.painter();
        p.rect_filled(r,10,SURFACE);outline(p,r,10,EDGE,1.);
        let Some(item)=self.selected.clone() else {
            center(p,r,"Select a wallpaper",16.,MUTED);
            return;
        };
        let x=r.left()+13.;
        let w=r.width()-26.;
        let preview=rect(x,r.top()+13.,w,(w*0.55).min(r.height()-364.));
        p.rect_filled(preview,9,BG);
        let loaded=self.original.is_some();
        if let Some(tex)=self.original.as_ref().map(|o|&o.texture).or_else(||self.thumbs.get(&item.0)){
            image_at(ui,preview,tex,true,9);
        } else if let Some(error)=self.errors.get(&item.0){
            text(p,preview.shrink(12.),error,14.,MUTED);
        } else if self.deferred(&item) {center(p,preview,"Select to load the original",14.,MUTED);}
        else{center(p,preview,"Loading preview…",14.,MUTED);}
        outline(p,preview,9,EDGE,1.);
        let star=rect(preview.right()-40.,preview.top()+8.,32.,32.);
        p.circle_filled(star.center(),16.,Color32::from_black_alpha(163));
        icon(p,star.center(),"Favorites",if contains(&self.state.favorites,&item){SKY}else{BRIGHT});
        if click(ui,star,"item-star").clicked(){
            toggle(&mut self.state.favorites,&item);self.save_state();if self.tab==2{self.update_list();return;}
        }
        let y=preview.bottom()+5.;
        text(p,rect(x,y,w,33.),&item.title(),22.,BRIGHT);
        let dim=self.original.as_ref().map_or(String::new(),|o|format!("{} × {}",o.size.0,o.size.1));
        let kind=item.kind();
        let row=rect(x,y+38.,53.,24.);
        p.rect_filled(row,6,CONTROL);center(p,row,&kind,13.,BRIGHT);
        text(p,rect(x+64.,y+38.,w-64.,24.),&format!("{:.2} MiB     {dim}",item.1 as f32/1048576.),13.5,MUTED);
        text(p,rect(x,y+76.,90.,35.),"Placement",15.,BRIGHT);
        if control(ui,rect(x+90.,y+76.,w-90.,35.),"size",
            PLACEMENTS[self.state.placement],"Chevron",0){self.dialog=Some(Dialog::Placement);}
        let failed=self.errors.contains_key(&item.0);
        let deferred=self.deferred(&item);
        let enabled=loaded&&!self.applying;
        if button(ui,rect(x,y+122.,w,39.),if failed{"Retry download"}else if deferred{"Load original"}else if self.applying{"Applying…"}else{"Set wallpaper"},
            if enabled||failed||deferred{2}else{5}){
            if failed||deferred{self.explicit=true;self.errors.remove(&item.0);self.request(&item,true);}else{self.dialog=Some(Dialog::Confirm);}
        }
        if button(ui,rect(x,y+170.,w,36.),"Try for 1 minute",if enabled{0}else{5}){self.start_preview(false);}
        p.hline(x..=x+w,y+221.,Stroke::new(1.,EDGE));
        if button(ui,rect(x,y+234.,w,34.),if contains(self.state.playlist(),&item){"Edit playlists"}else{"+   Add to playlist"},0){
            self.dialog=Some(Dialog::Add);
        }
        if button(ui,rect(x,y+276.,w,34.),"Save original",if loaded{0}else{5}){self.save_original();}
        if self.tab==3 && self.filtered.len()>1{
            if button(ui,rect(x,y+318.,w,32.),"Preview slideshow",if enabled{4}else{5}){self.start_preview(true);}
        }else if item.local(){
            if button(ui,rect(x,y+318.,w,32.),"Remove from library",3){
                self.state.imports.retain(|p|p.0!=item.0);
                self.state.favorites.retain(|p|p.0!=item.0);
                for list in self.state.playlists.values_mut(){list.retain(|p|p.0!=item.0);}
                self.save_state();self.update_list();
            }
        }else{
            let src=item.0.split_once('/').map_or("All Wallpaper",|v|v.0);
            let location=rect(x,y+320.,w,29.);
            text(p,location,&src.replace("--"," / "),13.,MUTED);
            ui.interact(location,ui.make_persistent_id("file"),Sense::hover()).on_hover_text(item.0);
        }
    }
    fn lists(&mut self,ui:&mut Ui,adding:bool){
        let mut picked=None;
        let mut create=false;
        let names:Vec<String>=self.state.playlists.keys().cloned().collect();
        ScrollArea::vertical().max_height(260.).show(ui,|ui|{
            for name in names{
                let photos=&self.state.playlists[&name];
                let active=if adding{self.selected.as_ref().is_some_and(|p|contains(photos,p))}
                    else {name==self.state.playlist_name};
                if ui.selectable_label(active,format!("{name}   ·   {}",photos.len())).clicked(){
                    picked=Some(name);
                }
            }
        });
        ui.separator();
        ui.horizontal(|ui|{
            ui.add_sized([227.,34.],TextEdit::singleline(&mut self.new_list).char_limit(40).hint_text("New playlist name"));
            let title=self.new_list.trim().to_owned();
            let ok=!title.is_empty()&&!self.state.playlists.contains_key(&title);
            if ui.add_enabled(ok,Button::new("Create")).clicked(){
                self.new_list.clear();picked=Some(title);create=true;
            }
        });
        if !adding && self.state.playlists.len()>1 && ui.button("Delete active playlist…").clicked(){
            self.dialog=Some(Dialog::Delete);
        }
        if let Some(name)=picked{
            let photos=self.state.playlists.entry(name.clone()).or_default();
            if adding{
                if let Some(item)=&self.selected{toggle(photos,item);}
            }
            if !adding||create{self.state.playlist_name=name;}
            self.save_state();
            if !adding||self.tab==3{self.switch(3);}
            self.dialog=None;
        }
    }
    fn frame_panel(&mut self,ui:&mut Ui) {
        if ui.button("Browse live wallpapers…").clicked(){ self.dialog=Some(Dialog::Discover); }
        ui.label("Use frame-rust 3.9.1. Only select a trusted installation. Playback stops when All Wallpaper closes.");
        ui.add_space(6.);
        let live=&mut self.live;
        ui.label(live.path.as_ref().map(|p|p.display().to_string()).unwrap_or_else(||"Worker not found.".into()));
        if ui.button(format!("Locate {}…",frame_live::WORKER)).clicked(){
            if let Some(path)=rfd::FileDialog::new().set_title("Select trusted frame-tools").pick_file(){
                if let Err(e)=live.locate(path){live.status=e;}
            }
        }
        ui.separator();
        ui.horizontal(|ui|{
            for (i,name) in ["Fill","Fit","Stretch","Center"].iter().enumerate(){
                ui.selectable_value(&mut live.scale,i,*name);
            }
            ui.checkbox(&mut live.sound,"Play audio");
        });
        ui.add_space(6.);
        ui.add_enabled_ui(!self.test && !self.applying,|ui|{
            if ui.button("Play local video or image…").clicked(){
                if let Some(file)=rfd::FileDialog::new().add_filter("Media",frame_live::MEDIA).pick_file(){
                    if let Err(e)=live.start(&file){live.status=e;}
                }
            }
            if ui.add_enabled(self.original.is_some(),egui::Button::new("Play selected wallpaper")).clicked(){
                if let Some(image)=self.original.as_ref(){
                    let ext=match image::guess_format(&image.raw){
                        Ok(image::ImageFormat::Png)=>"png",Ok(image::ImageFormat::WebP)=>"webp",_=>"jpg"
                    };
                    if let Err(e)=live.selected(&catalog::folder().join("Wallpapers"),&image.raw,ext){live.status=e;}
                }
            }
            if ui.button("Play trusted scene or Live2D model…").clicked(){
                if let Some(file)=rfd::FileDialog::new().add_filter("Scene or Live2D", &["pkg","json"]).pick_file(){
                    if let Err(e)=live.start(&file){live.status=e;}
                }
            }
            if ui.button("Stop playback").clicked(){
                if let Err(e)=live.stop(){live.status=e.to_string();}
            }
            ui.separator();
            if ui.button("Open Frame manager · scenes and more").clicked(){
                if let Err(e)=live.open_manager(){live.status=e;}
            }
        });
        ui.label(&live.status);
    }
    fn popup(&mut self,ctx:&Context,dialog:Dialog){
        let mut open=true;
        let (title,width)=match dialog{
            Dialog::Albums=>("Browse collections",435.),
            Dialog::Confirm=>("Set wallpaper?",365.),
            Dialog::Delete=>("Delete playlist?",365.),
            Dialog::Lists=>("Playlists",345.),
            Dialog::Add=>("Add to or remove from a playlist",345.),
            Dialog::Settings=>("Settings",427.),
            Dialog::Online=>("Online live wallpaper search",740.),
            Dialog::Discover=>("Live wallpapers",680.),
            Dialog::Live=>("Live wallpapers · frame-rust",435.),
            Dialog::Filter=>("Filter by format",240.),
            Dialog::Sort=>("Sort wallpapers",240.),
            Dialog::Placement=>("Wallpaper placement",260.),
        };
        Window::new(title).anchor(Align2::CENTER_CENTER,[0.,0.])
            .resizable(false).collapsible(false).open(&mut open).show(ctx,|ui|{
                ui.set_width(width);
                ui.add_space(8.);
                match dialog{
                    Dialog::Confirm=>{
                        if let Some(item)=&self.selected{ui.heading(item.title());}
                        ui.label("This can affect all displays and both light and dark themes.");
                        ui.horizontal(|ui|{
                            if ui.button("Cancel").clicked(){self.dialog=None;}
                            if ui.button("Set wallpaper").clicked(){self.dialog=None;self.apply();}
                        });
                    }
                    Dialog::Lists|Dialog::Add=>self.lists(ui,dialog==Dialog::Add),
                    Dialog::Delete=>{
                        ui.label(format!("Delete “{}”? The original images will be kept.",self.state.playlist_name));
                        ui.horizontal(|ui|{
                            if ui.button("Cancel").clicked(){self.dialog=None;}
                            if ui.button("Delete playlist").clicked() && self.state.playlists.len()>1 {
                                self.state.playlists.remove(&self.state.playlist_name);
                                self.state.playlist_name=self.state.playlists.keys().next().unwrap().clone();
                                self.save_state();self.switch(3);
                            }
                        });
                    }
                    Dialog::Albums=>{
                        ui.add_sized([width,35.],TextEdit::singleline(&mut self.album_query).hint_text("Search collections"));
                        let query=self.album_query.to_lowercase();
                        let mut picked=None;
                        ui.add_space(6.);
                        ScrollArea::vertical().max_height(360.).show(ui,|ui|{
                            for f in &self.cat.folders{
                                let title=f.title();
                                if title.to_lowercase().contains(&query) && ui.add_sized([width-18.,35.],
                                    Button::new(&title)).clicked(){picked=Some(f.clone());}
                            }
                        });
                        if let Some(folder)=picked{self.open(folder);}
                    }
                    Dialog::Online=>self.online_panel(ui),
                    Dialog::Discover=>self.motion_panel(ui),
                    Dialog::Live=>self.frame_panel(ui),
                    Dialog::Settings=>{
                        if ui.button("Live wallpapers…").clicked(){self.dialog=Some(Dialog::Live);}
                        ui.separator();
                        ui.heading(TITLE);
                        ui.label(format!("Version {}  •  MIT",env!("CARGO_PKG_VERSION")));
                        ui.separator();
                        ui.label("Tile size");
                        ui.horizontal(|ui|{
                            for (i,label) in ["S","M","L","XL"].iter().enumerate(){
                                if ui.selectable_value(&mut self.state.scale,i,*label).clicked(){
                                    self.page=0;self.save_state();
                                }
                            }
                        });
                        ui.label("Default placement");
                        ui.horizontal(|ui|{
                            for (i,label) in PLACEMENTS.iter().enumerate(){
                                if ui.selectable_value(&mut self.state.placement,i,*label).clicked(){self.save_state();}
                            }
                        });
                        ui.separator();
                        ui.label("Your library, favorites and playlist stay on this device. Opening a collection requests its file list from GitHub. Select large files to load them individually.");
                        ui.label("A timed preview only changes the desktop if you choose Keep.");
                        ui.collapsing("License",|ui|{
                            ScrollArea::vertical().max_height(134.).show(ui,|ui|{
                                ui.label(include_str!("../../../LICENSE"));
                            });
                        });
                    }
                    _=>{
                        let (labels,current):(&[&str],usize)=match dialog{
                            Dialog::Filter=>(&TYPES,self.filter),
                            Dialog::Placement=>(&PLACEMENTS,self.state.placement),
                            _=>(&SORT,self.sort),
                        };
                        for (i,label) in labels.iter().enumerate(){
                            if ui.add_sized([width,34.],Button::new(*label).fill(if i==current{EDGE}else{CONTROL})).clicked(){
                                match dialog{
                                    Dialog::Filter=>{self.filter=i;self.update_list();}
                                    Dialog::Placement=>{self.state.placement=i;self.save_state();}
                                    _=>{self.sort=i;self.update_list();}
                                }
                                self.dialog=None;
                            }
                        }
                        if dialog==Dialog::Placement{
                            ui.label("Fill crops to the monitor. Fit adds black borders. Original uses the desktop's scaling.");
                        }
                    }
                }
            });
        if !open{self.dialog=None;}
    }
    fn start_preview(&mut self,cycle:bool){
        self.cycle=cycle;self.cycle_start=Instant::now();self.preview=Some(Instant::now());
        self.was_fullscreen=self.ctx.input(|i|i.viewport().fullscreen.unwrap_or(false));
        self.ctx.send_viewport_cmd(ViewportCommand::Fullscreen(true));
    }
    fn finish_preview(&mut self,keep:bool){
        self.preview=None;self.cycle=false;
        self.ctx.send_viewport_cmd(ViewportCommand::Fullscreen(self.was_fullscreen));
        if keep{self.apply();}
    }
    fn show_preview(&mut self,ui:&mut Ui,r:Rect){
        let elapsed=self.preview.unwrap().elapsed().as_secs();
        if elapsed>=60{self.finish_preview(false);return;}
        self.ctx.request_repaint_after(Duration::from_millis(200));
        if self.cycle && self.cycle_start.elapsed().as_secs()>=10 && !self.filtered.is_empty(){
            let pos=self.filtered.iter().position(|p|Some(p)==self.selected.as_ref()).unwrap_or(0);
            self.select(Some(self.filtered[(pos+1)%self.filtered.len()].clone()));
            self.cycle_start=Instant::now();
        }
        let p=ui.painter();
        p.rect_filled(r,0,Color32::BLACK);
        if let Some(photo)=self.selected.clone(){
            self.request(&photo,true);
            if let Some(t)=self.original.as_ref().map(|o|&o.texture).or_else(||self.thumbs.get(&photo.0)){
                image_at(ui,r,t,self.state.placement==0,0);
            }
        }
        let card=Rect::from_center_size(r.center(),vec2(291.,147.));
        p.rect_filled(card,15,Color32::from_rgba_unmultiplied(17,25,34,240));
        outline(p,card,15,EDGE,1.);
        let x=card.left()+14.;
        let y=card.top()+12.;
        center(p,rect(x,y,263.,27.),"Keep wallpaper?",17.,BRIGHT);
        let left=60-elapsed;
        center(p,rect(x,y+31.,263.,38.),&format!("{:02}:{:02}",left/60,left%60),27.,SKY);
        if button(ui,rect(x,y+84.,126.,37.),"Restore",0){self.finish_preview(false);}
        if button(ui,rect(x+137.,y+84.,126.,37.),"Keep",if self.original.is_some(){2}else{5}){
            self.finish_preview(true);
        }
    }
}

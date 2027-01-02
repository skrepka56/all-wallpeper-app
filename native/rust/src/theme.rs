use eframe::egui::*;

pub const BG:Color32=Color32::from_rgb(18,23,30);
pub const SURFACE:Color32=Color32::from_rgb(26,33,42);
pub const CONTROL:Color32=Color32::from_rgb(41,49,61);
pub const EDGE:Color32=Color32::from_rgb(56,66,79);
pub const MUTED:Color32=Color32::from_rgb(164,178,195);
pub const BRIGHT:Color32=Color32::from_rgb(240,245,250);
pub const SKY:Color32=Color32::from_rgb(101,201,250);
pub fn init(ctx:&Context){
    let mut v=Visuals::dark();
    v.panel_fill=BG;
    v.window_fill=SURFACE;
    v.widgets.inactive.bg_fill=CONTROL;
    v.widgets.hovered.bg_fill=EDGE;
    v.selection.bg_fill=Color32::from_rgb(28,88,122);
    v.override_text_color=Some(BRIGHT);
    ctx.set_visuals(v);
    ctx.style_mut(|s|{
        s.text_styles.insert(TextStyle::Body,FontId::proportional(15.0));
        s.text_styles.insert(TextStyle::Button,FontId::proportional(15.0));
        s.spacing.interact_size.y=32.0;
    });
}
pub fn rect(x:f32,y:f32,w:f32,h:f32)->Rect {
    Rect::from_min_size(pos2(x,y),vec2(w,h))
}
pub fn outline(p:&Painter,r:Rect,radius:u8,c:Color32,w:f32){
    p.rect_stroke(r,radius,Stroke::new(w,c),StrokeKind::Inside);
}
pub fn text(p:&Painter,r:Rect,s:&str,size:f32,c:Color32){
    let mut content=s.to_owned();
    let font=FontId::proportional(size);
    let mut row=p.layout_no_wrap(content.clone(),font.clone(),c);
    if row.size().x>r.width(){
        let limit=(content.chars().count() as f32*r.width()/row.size().x) as usize;
        content=content.chars().take(limit.saturating_sub(1)).collect();
        loop {
            row=p.layout_no_wrap(format!("{content}…"),font.clone(),c);
            if row.size().x<=r.width() || content.pop().is_none(){break;}
        }
    }
    p.with_clip_rect(r).galley(pos2(r.left(),r.center().y-row.size().y*0.5),row,c);
}
pub fn center(p:&Painter,r:Rect,s:&str,size:f32,c:Color32){
    p.with_clip_rect(r).text(r.center(),Align2::CENTER_CENTER,s,FontId::proportional(size),c);
}
pub fn image_at(ui:&Ui,r:Rect,t:&TextureHandle,fill:bool,radius:u8){
    let a=t.size_vec2();
    let ratio=(r.width()/a.x)/(r.height()/a.y);
    let (uv,dst)=if fill{
        let visible=vec2(ratio.min(1.),(1./ratio).min(1.));
        (Rect::from_center_size(pos2(0.5,0.5),visible),r)
    }else{
        (Rect::from_min_max(Pos2::ZERO,pos2(1.,1.)),
            Rect::from_center_size(r.center(),a*(r.width()/a.x).min(r.height()/a.y)))
    };
    Image::new((t.id(),a)).uv(uv).corner_radius(radius).paint_at(ui,dst);
}
pub fn shade(p:&Painter,r:Rect){
    let height=44.0_f32.min(r.height()*0.62);
    let mut mesh=Mesh::default();
    let y=r.bottom()-height;
    let bottom=Color32::from_black_alpha(218);
    for (x,y,c) in [
        (r.left(),y,Color32::TRANSPARENT),(r.right(),y,Color32::TRANSPARENT),
        (r.left(),r.bottom()-5.,bottom),(r.right(),r.bottom()-5.,bottom),
        (r.left()+5.,r.bottom(),bottom),(r.right()-5.,r.bottom(),bottom)
    ]{mesh.colored_vertex(pos2(x,y),c);}
    mesh.indices.extend([0,1,2,1,2,3,2,3,4,3,4,5]);
    p.add(Shape::mesh(mesh));
}
pub fn icon(p:&Painter,at:Pos2,id:&str,c:Color32){
    let stroke=Stroke::new(1.6,c);
    let a=|x:f32,y:f32|at+vec2(x,y);
    let lines=|points:&[(f32,f32)]|{
        p.add(Shape::line(points.iter().map(|&(x,y)|a(x,y)).collect(),stroke));
    };
    match id {
        "Library"=>{
            outline(p,Rect::from_center_size(at,vec2(20.,16.)),3,c,1.6);
            p.circle_filled(a(-4.,-3.),1.5,c);
            lines(&[(-9.,5.),(-4.,0.),(0.,4.),(4.,-1.),(9.,4.)]);
        }
        "Browse"=>{
            p.circle_stroke(at,9.,stroke);
            lines(&[(-4.,4.),(-1.,-2.),(4.,-4.),(1.,2.),(-4.,4.)]);
        }
        "Favorites"=>{
            let points=(0..=10).map(|i|{
                let radius=if i%2==0{10.}else{4.6};
                let angle=i as f32*std::f32::consts::PI/5.;
                a(radius*angle.sin(),-radius*angle.cos())
            }).collect();
            p.add(Shape::line(points,stroke));
        }
        "Playlists"=>{
            for n in [-6.,0.,6.] {lines(&[(-9.,n),(if n<0.{9.}else{1.},n)]);}
            lines(&[(5.,-1.),(10.,3.),(5.,7.),(5.,-1.)]);
        }
        "Import"=>{
            lines(&[(0.,-9.),(0.,3.)]); lines(&[(-5.,-2.),(0.,3.),(5.,-2.)]);
            lines(&[(-9.,1.),(-9.,8.),(9.,8.),(9.,1.)]);
        }
        "Settings"=>{
            p.circle_stroke(at,6.8,stroke);p.circle_stroke(at,2.5,stroke);
            for i in 0..8{
                let d=Vec2::angled(i as f32*std::f32::consts::FRAC_PI_4);
                p.line_segment([at+d*7.,at+d*10.],Stroke::new(2.7,c));
            }
        }
        "Filter"=>lines(&[(-8.,-7.),(8.,-7.),(8.,-5.),(2.,1.),(2.,6.),(-2.,8.),(-2.,1.),(-8.,-5.),(-8.,-7.)]),
        "Search"=>{p.circle_stroke(a(-2.,-2.),6.,stroke);lines(&[(2.,2.),(8.,8.)]);}
        "Refresh"=>{
            let points=(0..=24).map(|i|at+Vec2::angled(0.2+i as f32*0.226)*7.5).collect();
            p.add(Shape::line(points,stroke));lines(&[(6.,-10.),(6.,-4.),(0.,-4.)]);
        }
        _=>()
    }
}
pub fn click(ui:&Ui,r:Rect,key:impl std::hash::Hash)->Response{
    ui.interact(r,ui.make_persistent_id(key),Sense::click()).on_hover_cursor(CursorIcon::PointingHand)
}
pub fn control(ui:&Ui,r:Rect,key:&str,label:&str,symbol:&str,style:u8)->bool{
    let resp=click(ui,r,key);
    let p=ui.painter();
    let (mut bg,fg)=match style{
        1=>(EDGE,BRIGHT),
        2=>(SKY,BG),
        3=>(Color32::TRANSPARENT,BRIGHT),
        4=>(Color32::from_rgb(33,60,78),SKY),
        5=>(SURFACE,MUTED),
        _=>(CONTROL,BRIGHT),
    };
    if resp.hovered() && style!=5 {
        bg=match style{2=>Color32::from_rgb(145,218,254),3=>CONTROL,_=>Color32::from_rgb(62,74,86)};
    }
    p.rect_filled(r,7,bg);
    if style==0{outline(p,r,7,EDGE,1.);}
    if symbol=="Chevron"{
        if key=="sort"{text(p,r.shrink2(vec2(9.,0.)),label,14.,fg);}
        else{center(p,r.translate(vec2(-6.,0.)),label,15.,fg);}
        let tip=r.right_center()-vec2(15.,0.);
        p.add(Shape::line(vec![tip-vec2(4.,2.),tip+vec2(0.,2.),tip+vec2(4.,-2.)],Stroke::new(1.6,fg)));
    }else if !symbol.is_empty(){
        if label.is_empty(){icon(p,r.center(),symbol,fg);}
        else {
            icon(p,r.left_center()+vec2(20.,0.),symbol,if style==1 { SKY }else{fg});
            text(p,r.shrink2(vec2(3.,0.)).translate(vec2(35.,0.)).intersect(r),label,15.,fg);
        }
    }else{center(p,r,label,15.,fg);}
    resp.clicked() && style!=5
}
pub fn button(ui:&Ui,r:Rect,label:&str,style:u8)->bool{control(ui,r,label,label,"",style)}

use image::{imageops, DynamicImage, GenericImageView, ImageDecoder, ImageFormat, ImageReader};
use serde::{Deserialize, Serialize};
use std::{fs, io::{Cursor, Read}, path::{Path, PathBuf}, time::Duration};
use url::Url;

pub const RAW: &str = "https://raw.githubusercontent.com/skrepka56/all-wallpaper/main/";
const TREES: &str = "https://api.github.com/repos/skrepka56/all-wallpaper/git/trees/";
const MIB: usize = 1 << 20;
pub const THUMB_LIMIT: usize = 4 * MIB;
const PHOTO_LIMIT: usize = 40 * MIB;

#[derive(Clone, PartialEq, Serialize, Deserialize, Debug)]
pub struct Photo(pub String, pub usize, pub String);

impl Photo {
    pub fn local(&self) -> bool { Path::new(&self.0).is_absolute() }
    pub fn title(&self) -> String {
        if !self.2.trim().is_empty() { return self.2.clone(); }
        Path::new(&self.0).file_stem().unwrap_or_default().to_string_lossy().replace('_', " ")
    }
    pub fn kind(&self) -> String {
        self.0.rsplit('.').next().unwrap_or("").to_ascii_uppercase()
    }
    pub fn import(path: &Path) -> Option<Self> {
        let abs = path.canonicalize().ok()?;
        let md = abs.metadata().ok()?;
        let v = Self(abs.to_str()?.to_owned(), md.len().try_into().ok()?, String::new());
        (md.is_file() && v.local() && v.valid()).then_some(v)
    }
    pub fn valid(&self) -> bool {
        self.1 > 0 && self.1 <= PHOTO_LIMIT && self.0.len() < 4096
            && matches!(self.kind().as_str(),"JPEG"|"JPG"|"WEBP"|"PNG")
            && (self.local() || good_path(&self.0))
    }
}
fn good_path(s: &str) -> bool {
    !s.contains(['\\', ':']) && !s.chars().any(char::is_control)
        && s.split('/').all(|part| !part.is_empty() && !part.starts_with('.'))
}
fn is_sha(s: &str) -> bool {
    matches!(s.len(),40|64) && s.bytes().all(|b| b.is_ascii_hexdigit())
}

#[derive(Clone, Deserialize)]
pub struct Folder { pub path: String, pub sha: String }
impl Folder {
    pub fn title(&self) -> String { self.path.replacen("--", " / ", 1) }
}

#[derive(Clone, Deserialize)]
pub struct Catalog { pub folders: Vec<Folder>, pub chosen: Vec<Photo> }
pub fn parse(bytes: &[u8]) -> Result<Catalog,String> {
    let mut cat: Catalog = serde_json::from_slice(bytes).map_err(|_| "Invalid collection index")?;
    cat.folders.retain(|f| good_path(&f.path) && !f.path.contains('/') && is_sha(&f.sha));
    cat.folders.sort_by_cached_key(|f| f.path.to_lowercase());
    cat.chosen.retain(|p| !p.local() && p.valid());
    if cat.folders.is_empty() && cat.chosen.is_empty() { return Err("Empty collection index".into()); }
    Ok(cat)
}
#[derive(Deserialize)]
struct Tree { tree: Vec<Entry>, #[serde(default)] truncated: bool }
#[derive(Deserialize)]
struct Entry { path: String, r#type: String, mode: String, size: Option<usize> }
fn parse_folder(folder: &Folder, bytes: &[u8]) -> Result<Vec<Photo>,String> {
    let tree: Tree = serde_json::from_slice(bytes).map_err(|_| "Invalid folder response")?;
    if tree.truncated { return Err("Collection exceeds the GitHub listing limit. Choose a smaller collection.".into()); }
    let photos: Vec<_> = tree.tree.into_iter()
        .filter(|e| e.r#type == "blob" && matches!(e.mode.as_str(), "100644"|"100755") && good_path(&e.path))
        .map(|e| Photo(format!("{}/{}",folder.path,e.path), e.size.unwrap_or(0), String::new()))
        .filter(|p| !p.local() && p.valid()).collect();
    if photos.is_empty() { return Err("No supported wallpapers in this collection.".into()); }
    Ok(photos)
}

pub fn network() -> ureq::Agent {
    ureq::AgentBuilder::new().timeout_connect(Duration::from_secs(10))
        .timeout(Duration::from_secs(40)).redirects(0)
        .user_agent("All-Wallpaper-Rust/2.3.0").build()
}
fn remote(agent: &ureq::Agent, url: &str, max: usize) -> Result<Vec<u8>,String> {
    let response = agent.get(url).call().map_err(|e| match e {
        ureq::Error::Status(403|429,_) => "GitHub request limit reached. Try again later.",
        ureq::Error::Status(404,_) => "Image or album unavailable. Refresh the catalog.",
        _ => "Cannot reach GitHub. Check your connection and retry."
    })?;
    if response.status()!=200 { return Err("Unexpected GitHub response".into()); }
    bounded(response.into_reader(),max)
}
fn bounded(input: impl Read, max: usize) -> Result<Vec<u8>,String> {
    let mut buffer = vec![];
    input.take(max as u64+1).read_to_end(&mut buffer).map_err(|_| "Incomplete download")?;
    if buffer.len()>max { return Err("File too large".into()); }
    Ok(buffer)
}
pub fn load_catalog(agent: &ureq::Agent) -> Result<Catalog,String> {
    parse(&remote(agent,&format!("{RAW}.wallpaper/catalog.json"),12*MIB)?)
}
pub fn load_album(agent: &ureq::Agent, f: &Folder) -> Result<Vec<Photo>,String> {
    if !is_sha(&f.sha) || !good_path(&f.path) { return Err("Invalid album".to_owned()); }
    parse_folder(f,&remote(agent,&format!("{TREES}{}?recursive=1",f.sha),24*MIB)?)
}
pub fn image_url(path: &str) -> Result<Url,String> {
    if !good_path(path) { return Err("Invalid image path".into()); }
    let mut url = Url::parse(RAW).unwrap();
    url.path_segments_mut().unwrap().pop_if_empty().extend(path.split('/'));
    Ok(url)
}

pub fn decode(raw: &[u8]) -> Result<DynamicImage,String> {
    let fmt = image::guess_format(raw).map_err(|_| "Image type not recognized")?;
    if !matches!(fmt,ImageFormat::Png|ImageFormat::Jpeg|ImageFormat::WebP) {
        return Err("Unsupported image type".into());
    }
    let reader = || ImageReader::with_format(Cursor::new(raw),fmt);
    let (w,h) = reader().into_dimensions().map_err(|_| "Cannot read dimensions")?;
    if w==0 || h==0 || w>16384 || h>16384 || w as u64 * h as u64 > 50_000_000 {
        return Err("Image exceeds the 50 MP limit".into());
    }
    let mut decoder=reader().into_decoder().map_err(|_|"Cannot read this image")?;
    if decoder.total_bytes()>256*1024*1024 {return Err("Image exceeds the decode limit".into());}
    let orientation=decoder.orientation().ok();
    let mut image=DynamicImage::from_decoder(decoder).map_err(|_|"Cannot decode this image")?;
    if let Some(value)=orientation{image.apply_orientation(value);}
    Ok(image)
}
pub struct Decoded {
    pub pixels: image::RgbaImage, pub dimensions: (u32,u32), pub original: Vec<u8>
}
pub fn load_image(agent: &ureq::Agent, item:&Photo, full:bool) -> Result<Decoded,String> {
    if !item.valid() { return Err("Unsupported wallpaper or size".into()); }
    let max = if full || item.local() { PHOTO_LIMIT } else { THUMB_LIMIT };
    let bytes = if item.local() {
        bounded(fs::File::open(&item.0).map_err(|_| "Imported file no longer exists")?,max)?
    } else {
        remote(agent,image_url(&item.0)?.as_str(),max)?
    };
    let original = decode(&bytes)?;
    let dimensions = original.dimensions();
    let (w,h) = if full {(2560,1600)} else {(540,380)};
    let pixels = if dimensions.0>w || dimensions.1>h { original.thumbnail(w,h).into_rgba8() }
        else { original.into_rgba8() };
    Ok(Decoded { pixels,dimensions,original: if full {bytes} else {vec![]} })
}

pub fn mode_for(exe:&Path, windows:bool)->std::io::Result<Option<PathBuf>>{
    if !windows{return Ok(None)}
    let root=exe.parent().ok_or_else(||std::io::Error::other("Executable folder missing"))?;
    let marker=root.join("All-Wallpaper-Rust.installed");
    if marker.is_file()&&fs::read_to_string(&marker)?.trim()=="All Wallpaper installed edition v1"{return Ok(None)}
    Ok(Some(root.join("All-Wallpaper-Rust-Data")))
}
pub fn portable_root()->std::io::Result<Option<PathBuf>>{
    if cfg!(windows){mode_for(&std::env::current_exe()?,true)}else{Ok(None)}
}
pub fn check_portable(folder:&Path)->std::io::Result<()>{
    fs::create_dir_all(folder)?;
    let probe=folder.join(format!(".write-check-{}",std::process::id()));
    let file=fs::OpenOptions::new().write(true).create_new(true).open(&probe)?;
    drop(file);fs::remove_file(probe)
}
pub fn folder() -> PathBuf {
    if let Some(p)=portable_root().expect("storage mode validated at launch"){return p}
    dirs::data_local_dir().unwrap_or_else(std::env::temp_dir).join("AllWallpeperRust")
}
#[derive(Default,Deserialize,Serialize)]
#[serde(default)]
pub struct State {
    pub favorites: Vec<Photo>, pub playlists: std::collections::BTreeMap<String,Vec<Photo>>,
    pub playlist_name:String, pub imports: Vec<Photo>,
    pub scale: usize, pub placement: usize
}
impl State {
    pub fn read() -> Self {
        let mut state: Self = fs::read(folder().join("library.json")).ok()
            .and_then(|v|serde_json::from_slice(&v).ok()).unwrap_or(Self {scale:1,..Default::default()});
        state.scale=state.scale.min(3); state.placement=state.placement.min(2);
        if state.playlist_name.is_empty(){state.playlist_name="My playlist".to_string();}
        state.playlists.entry(state.playlist_name.clone()).or_default();
        for list in [&mut state.imports,&mut state.favorites].into_iter().chain(state.playlists.values_mut()) {
            list.retain(|item| item.valid());
        }
        state
    }
    pub fn playlist(&self)->&[Photo]{
        self.playlists.get(&self.playlist_name).map(Vec::as_slice).unwrap_or_default()
    }
    pub fn save(&self) -> std::io::Result<()> {
        let dir=folder();
        fs::create_dir_all(&dir)?;
        let tmp=dir.join("library.tmp");
        fs::write(&tmp,serde_json::to_vec(self)?)?;
        fs::rename(tmp,dir.join("library.json"))
    }
}
pub fn frame(source:DynamicImage, target:(u32,u32),placement:usize) -> DynamicImage {
    let (w,h)=(target.0.clamp(1,7680),target.1.clamp(1,4320));
    match placement {
        0 => {
            // Crop first. Expanding a tall panorama to fill a wide screen can exhaust memory.
            let (ow,oh)=source.dimensions();
            let cw=ow.min(((oh as f64*w as f64/h as f64).round() as u32).max(1));
            let ch=oh.min(((ow as f64*h as f64/w as f64).round() as u32).max(1));
            source.crop_imm((ow-cw)/2,(oh-ch)/2,cw,ch)
        }
        1 => {
            let fit=source.resize(w,h,imageops::FilterType::Triangle);
            let mut out=image::RgbImage::new(w,h);
            imageops::overlay(&mut out,&fit.to_rgb8(), ((w-fit.width())/2).into(),((h-fit.height())/2).into());
            DynamicImage::ImageRgb8(out)
        },
        _ => source,
    }
}
#[cfg(test)]
mod tests {
    #[test]
    fn portable_rename_and_marker(){
        use super::*;
        let folder=std::env::temp_dir().join(format!("aw-portable-test-{}",std::process::id()));
        fs::create_dir(&folder).unwrap();
        let exe=folder.join("Renamed app.exe");
        assert_eq!(mode_for(&exe,true).unwrap(),Some(folder.join("All-Wallpaper-Rust-Data")));
        assert_eq!(mode_for(&exe,false).unwrap(),None);
        fs::write(folder.join("All-Wallpaper-Rust.installed"),"All Wallpaper installed edition v1").unwrap();
        assert_eq!(mode_for(&exe,true).unwrap(),None);
        fs::remove_dir_all(folder).unwrap();
    }
    use super::*;
    #[test]
    fn prevents_escape() {
        for path in ["/abs.jpg","../private.jpg","a/../../b.png","a\\b.jpg","http://other/x.png"] {
            assert!(image_url(path).is_err());
        }
        let url=image_url("New album/dawn #1?.jpg").unwrap();
        assert!(url.as_str().ends_with("/New%20album/dawn%20%231%3F.jpg"));
    }
    #[test]
    fn new_album_and_root() {
        let source=br#"{"folders":[{"path":"New album","sha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}],"chosen":[["dawn.png",143,"Dawn"],["/etc/secret.png",22,"hidden"]]}"#;
        let cat=parse(source).unwrap();
        assert_eq!(cat.chosen.len(),1);
        let list=parse_folder(&cat.folders[0],br#"{"tree":[{"type":"blob","mode":"100644","path":"nested/image.webp","size":23},{"type":"blob","mode":"120000","path":"link.jpg","size":4}]}"#).unwrap();
        assert_eq!(list[0].0,"New album/nested/image.webp");
    }
    #[test]
    fn sizing_and_safety() {
        for p in 0..3 {
            let dims=frame(DynamicImage::new_rgb8(10,20),(20,10),p).dimensions();
            assert_eq!(dims,[(10,5),(20,10),(10,20)][p]);
        }
        assert_eq!(frame(DynamicImage::new_rgb8(1,16384),(3840,2160),0).dimensions(),(1,1));
        assert!(bounded(&[1u8,2,3][..],2).is_err());
        assert!(decode(b"no").is_err());
    }
}

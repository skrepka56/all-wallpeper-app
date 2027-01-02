//! Keyless public catalog. Other providers open verified browser search URLs.
use super::*;
use ring::digest::{digest, SHA1_FOR_LEGACY_USE_ONLY, SHA256};
use serde_json::{json, Value};
use std::{
    fs,
    io::{Read, Write},
    path::Path,
};
use url::Url;
const N: &str = "https://images-api.nasa.gov";
const W: &str = "https://commons.wikimedia.org";
const MAX: usize = 128 * 1024 * 1024;
const NAMES: [&str; 6] = [
    "NASA",
    "Wikimedia Commons",
    "MotionBGs",
    "WallsFlow",
    "Steam Workshop",
    "Wallhaven",
];
fn safe(s: &str) -> bool {
    Url::parse(s).is_ok_and(|u| {
        u.scheme() == "https"
            && u.username().is_empty()
            && u.password().is_none()
            && u.port_or_known_default() == Some(443)
            && matches!(
                u.host_str(),
                Some(
                    "images-api.nasa.gov"
                        | "images-assets.nasa.gov"
                        | "commons.wikimedia.org"
                        | "upload.wikimedia.org"
                        | "thumb.wikimedia.org"
                        | "wallhaven.cc"
                        | "th.wallhaven.cc"
                        | "science.nasa.gov"
                        | "assets.science.nasa.gov"
                )
            )
    })
}
fn fetch(a: &ureq::Agent, u: &str, max: usize) -> Result<Vec<u8>, String> {
    if !safe(u) {
        return Err("Untrusted provider URL".into());
    }
    let r = a
        .get(&u.replace(" ", "%20"))
        .set(
            "User-Agent",
            "AllWallpaper/2.3.0 (desktop wallpaper catalog)",
        )
        .call()
        .map_err(|e| format!("Provider unavailable: {e}"))?;
    if r.status() != 200 {
        return Err("Unexpected response".into());
    }
    let mut v = vec![];
    r.into_reader()
        .take(max as u64 + 1)
        .read_to_end(&mut v)
        .map_err(|_| "Incomplete response")?;
    if v.len() > max {
        return Err("Provider response too large".into());
    }
    Ok(v)
}
fn api(a: &ureq::Agent, base: &str, params: &[(&str, &str)]) -> Result<Value, String> {
    let mut u = Url::parse(base).unwrap();
    u.query_pairs_mut().extend_pairs(params.iter().copied());
    let d: Value = serde_json::from_slice(&fetch(a, u.as_str(), 6 * 1024 * 1024)?)
        .map_err(|_| "Invalid provider response")?;
    if d.get("error").is_some() {
        return Err("Provider API busy or unavailable".into());
    }
    Ok(d)
}
fn s<'a>(v: &'a Value, k: &str) -> &'a str {
    v[k].as_str().unwrap_or("")
}
fn plain(v: &str) -> String {
    let mut tag = false;
    v.chars()
        .filter(|&c| {
            if c == '<' {
                tag = true;
                return false;
            }
            if c == '>' {
                tag = false;
                return false;
            }
            !tag
        })
        .take(500)
        .collect()
}
fn enc(s: &str) -> String {
    url::form_urlencoded::byte_serialize(s.as_bytes())
        .collect::<String>()
        .replace("+", "%20")
}
fn external_url(p: usize, q: &str) -> Option<String> {
    let e = enc(q);
    Some(match p {
        2 => format!("https://motionbgs.com/search?q={e}"),
        3 => "https://wallsflow.com/live-wallpapers/".into(),
        4 => format!("https://steamcommunity.com/workshop/browse/?appid=431960&searchtext={e}"),
        5 => format!("https://wallhaven.cc/search?q={e}&purity=100"),
        _ => return None,
    })
}
#[derive(Clone, serde::Serialize, Default)]
struct Item {
    title: String,
    author: String,
    license: String,
    license_url: String,
    source: String,
    thumb: String,
    asset: String,
    allowed: bool,
    description: String,
    ext: String,
    size: usize,
    sha1: String,
    sha256: String,
}
struct Page {
    items: Vec<Item>,
    more: bool,
    mode: String,
}
fn search(a: &ureq::Agent, p: usize, q: &str, page: usize) -> Result<Page, String> {
    let mut items = vec![];
    if p == 5 {
        let d = api(
            a,
            "https://wallhaven.cc/api/v1/search",
            &[
                ("q", q),
                ("page", &page.to_string()),
                ("purity", "100"),
                ("categories", "100"),
            ],
        )?;
        for i in d["data"]
            .as_array()
            .ok_or("Wallhaven response unavailable")?
        {
            if s(i, "purity") == "sfw" {
                items.push(Item {
                    title: format!("Wallpaper {}", s(i, "id")),
                    author: "Wallhaven community".into(),
                    license: "Static image; review source rights".into(),
                    source: s(i, "url").into(),
                    thumb: s(&i["thumbs"], "small").into(),
                    ..Default::default()
                })
            }
        }
        return Ok(Page {
            items,
            more: page < d["meta"]["last_page"].as_u64().unwrap_or(0) as usize,
            mode: "Wallhaven · static images".into(),
        });
    }
    if p == 0 && q.to_lowercase().starts_with("svs:") {
        let rows = api(
            a,
            "https://science.nasa.gov/wp-json/wp/v2/search",
            &[
                ("search", q[4..].trim()),
                ("per_page", "24"),
                ("page", &page.to_string()),
            ],
        )?;
        let rows = rows.as_array().ok_or("Invalid SVS results")?;
        let prefix =
            "https://assets.science.nasa.gov/content/dam/science/cds/svs/a000000/a004300/a004310/";
        for r in rows {
            let u = s(r, "url");
            if !u.starts_with("https://science.nasa.gov/svs/") {
                continue;
            }
            let known = u == "https://science.nasa.gov/svs/moon-phases-loop/";
            items.push(Item {
                title: plain(s(r, "title")),
                author: if known {
                    "NASA GSFC / Ernie Wright"
                } else {
                    "NASA SVS"
                }
                .into(),
                license: "NASA media guidelines; review source".into(),
                license_url: "https://www.nasa.gov/nasa-brand-center/images-and-media/".into(),
                source: u.into(),
                thumb: if known {
                    format!("{prefix}moon-0060_thm.png")
                } else {
                    String::new()
                },
                asset: if known {
                    format!("{prefix}moon_1080p30.mp4")
                } else {
                    String::new()
                },
                allowed: known,
                ext: "mp4".into(),
                size: 3531801,
                sha256: "e93f39b62e5d306a87b2a3ce3a6760d3246c52d875c17ffdbee68da6510acdf1".into(),
                ..Default::default()
            })
        }
        return Ok(Page {
            items,
            more: rows.len() == 24,
            mode: "NASA SVS · live search (reviewed media only)".into(),
        });
    }
    if p == 0 {
        let d = api(
            a,
            &format!("{N}/search"),
            &[
                ("q", q),
                ("media_type", "video"),
                ("page", &page.to_string()),
                ("page_size", "12"),
            ],
        )?;
        let c = &d["collection"];
        for i in c["items"].as_array().ok_or("NASA response missing items")? {
            let m = &i["data"][0];
            let id = s(m, "nasa_id");
            if id.is_empty() {
                continue;
            }
            let desc = format!("{} {}", s(m, "description"), id).to_lowercase();
            let allowed = [
                "silent animation",
                "silent video",
                "without audio",
                "no audio",
                "notextnoaudio",
            ]
            .iter()
            .any(|t| desc.contains(t))
                && ![
                    "music",
                    "soundtrack",
                    "courtesy",
                    "provided by",
                    "third-party",
                    "national anthem",
                    "copyright",
                    "spacex",
                    "roscosmos",
                ]
                .iter()
                .any(|t| desc.contains(t));
            let thumb = i["links"]
                .as_array()
                .and_then(|v| {
                    v.iter().find(|x| {
                        matches!(s(x, "rel"), "preview" | "alternate") && safe(s(x, "href"))
                    })
                })
                .map(|x| s(x, "href"))
                .unwrap_or("");
            items.push(Item {
                title: plain(s(m, "title")),
                author: format!("NASA / {}", plain(s(m, "center"))),
                license: "NASA media guidelines; review source".into(),
                license_url: "https://www.nasa.gov/nasa-brand-center/images-and-media/".into(),
                source: format!("https://images.nasa.gov/details/{}", enc(id)),
                thumb: thumb.into(),
                asset: format!("{N}/asset/{}", enc(id)),
                allowed,
                description: plain(s(m, "description")),
                ext: "mp4".into(),
                size: MAX,
                sha1: String::new(),
                sha256: String::new(),
            });
        }
        return Ok(Page {
            items,
            more: page * 12 < c["metadata"]["total_hits"].as_u64().unwrap_or(0) as usize,
            mode: "NASA · live search".into(),
        });
    }
    let base = format!("{W}/w/api.php");
    let common = [
        ("action", "query"),
        ("prop", "videoinfo"),
        ("viprop", "url|size|mime|extmetadata|metadata|sha1"),
        ("viurlwidth", "400"),
        ("format", "json"),
    ];
    let term = format!("filetype:video {q}");
    let offset = ((page - 1) * 12).to_string();
    let mut params = common.to_vec();
    params.extend([
        ("generator", "search"),
        ("gsrnamespace", "6"),
        ("gsrsearch", &term),
        ("gsrlimit", "12"),
        ("gsroffset", &offset),
    ]);
    let (d, more, mode) = match api(a, &base, &params) {
        Ok(d) => {
            let more = d.get("continue").is_some();
            (d, more, "Commons · live search")
        }
        Err(_) => {
            let r = api(
                a,
                &format!("{W}/w/rest.php/v1/search/page"),
                &[("q", &format!("{q} filetype:video")), ("limit", "100")],
            )?;
            let ids = r["pages"]
                .as_array()
                .ok_or("Commons REST missing pages")?
                .iter()
                .filter(|x| s(x, "key").starts_with("File:"))
                .filter_map(|x| x["id"].as_u64())
                .collect::<Vec<_>>();
            let more = page * 12 < ids.len();
            let ids = ids
                .iter()
                .skip((page - 1) * 12)
                .take(12)
                .map(|n| n.to_string())
                .collect::<Vec<_>>()
                .join("|");
            let mut params = common.to_vec();
            params.push(("pageids", &ids));
            (
                if ids.is_empty() {
                    json!({})
                } else {
                    api(a, &base, &params)?
                },
                more,
                "Commons · REST fallback (up to 100 results)",
            )
        }
    };
    if let Some(pages) = d["query"]["pages"].as_object() {
        for p in pages.values() {
            let i = &p["videoinfo"][0];
            if i.is_null() {
                continue;
            }
            let m = &i["extmetadata"];
            let get = |k: &str| s(&m[k], "value");
            let lic = plain(get("LicenseShortName"));
            let ext = s(p, "title")
                .rsplit('.')
                .next()
                .unwrap_or("")
                .to_lowercase();
            if !matches!(ext.as_str(), "webm" | "mp4" | "ogv") {
                continue;
            }
            let meta = i["metadata"].as_array();
            let video = meta.is_some_and(|x| x.iter().any(|v| s(v, "name") == "video"));
            let audio = meta.is_some_and(|x| x.iter().any(|v| s(v, "name") == "audio"));
            let size = i["size"].as_u64().unwrap_or(0) as usize;
            let sha = s(i, "sha1");
            let open = lic.eq_ignore_ascii_case("Public Domain")
                || lic == "CC0"
                || lic == "CC0 1.0"
                || (lic.starts_with("CC BY ") || lic.starts_with("CC BY-SA "))
                    && matches!(
                        lic.split_whitespace().last(),
                        Some("1.0" | "2.0" | "2.5" | "3.0" | "4.0")
                    );
            let allowed = open
                && video
                && !audio
                && get("Restrictions").trim().is_empty()
                && size > 0
                && size <= MAX
                && !sha.is_empty()
                && ext != "ogv";
            items.push(Item {
                title: plain(s(p, "title").trim_start_matches("File:")),
                author: plain(get("Artist")),
                license: lic,
                license_url: get("LicenseUrl").into(),
                source: s(i, "descriptionurl").into(),
                thumb: s(i, "thumburl").into(),
                asset: s(i, "url").into(),
                allowed,
                description: plain(get("ImageDescription")),
                ext,
                size,
                sha1: sha.into(),
                sha256: String::new(),
            })
        }
    }
    Ok(Page {
        items,
        more,
        mode: mode.into(),
    })
}
fn hex(v: &[u8]) -> String {
    v.iter().map(|b| format!("{b:02x}")).collect()
}
fn silent_mp4(data: &[u8]) -> bool {
    fn walk(data: &[u8], depth: usize, tracks: &mut Vec<[u8; 4]>) {
        if depth > 8 {
            return;
        }
        let mut at = 0;
        while at + 8 <= data.len() {
            let mut size = u32::from_be_bytes(data[at..at + 4].try_into().unwrap()) as usize;
            let kind = &data[at + 4..at + 8];
            let mut head = 8;
            if size == 1 && at + 16 <= data.len() {
                size = u64::from_be_bytes(data[at + 8..at + 16].try_into().unwrap())
                    .try_into()
                    .unwrap_or(usize::MAX);
                head = 16;
            }
            if size == 0 {
                size = data.len() - at
            }
            if size < head || size > data.len() - at {
                return;
            }
            let payload = &data[at + head..at + size];
            if matches!(kind, b"moov" | b"trak" | b"mdia") {
                walk(payload, depth + 1, tracks)
            } else if kind == b"hdlr" && payload.len() >= 12 {
                tracks.push(payload[8..12].try_into().unwrap())
            }
            at += size;
        }
    }
    let mut tracks = vec![];
    walk(data, 0, &mut tracks);
    !tracks.is_empty() && tracks.iter().all(|t| t == b"vide")
}
fn atomic(path: &Path, data: &[u8]) -> Result<(), String> {
    if path.is_file() && !path.is_symlink() && fs::read(path).is_ok_and(|v| v == data) {
        return Ok(());
    }
    let tmp = path.with_extension(format!("{}.part", std::process::id()));
    let mut f = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&tmp)
        .map_err(|e| e.to_string())?;
    let res = f.write_all(data);
    drop(f);
    let res = res.and_then(|_| fs::hard_link(&tmp, path));
    let _ = fs::remove_file(tmp);
    res.map_err(|e| e.to_string())
}
fn download(a: &ureq::Agent, i: &Item, folder: &Path) -> Result<(PathBuf, String), String> {
    if !i.allowed {
        return Err("Rights or silent track not confirmed".into());
    }
    let mut url = i.asset.clone();
    let raw = if url.starts_with(&format!("{N}/asset/")) {
        let d = api(a, &url, &[])?;
        let links = d["collection"]["items"]
            .as_array()
            .ok_or("NASA manifest unavailable")?;
        let mut raw = None;
        for suffix in ["~orig.mp4", "~medium.mp4", "~small.mp4"] {
            if let Some(u) = links
                .iter()
                .map(|v| {
                    s(v, "href").replace(
                        "http://images-assets.nasa.gov/",
                        "https://images-assets.nasa.gov/",
                    )
                })
                .find(|u| u.ends_with(suffix) && safe(u))
            {
                if let Ok(v) = fetch(a, &u, MAX) {
                    if silent_mp4(&v) {
                        url = u;
                        raw = Some(v);
                        break;
                    }
                }
            }
        }
        raw.ok_or("No verified silent MP4 within 128 MiB")?
    } else {
        let raw = fetch(a, &url, i.size.min(MAX))?;
        if raw.len() != i.size
            || if i.sha256.is_empty() {
                hex(digest(&SHA1_FOR_LEGACY_USE_ONLY, &raw).as_ref()) != i.sha1
            } else {
                hex(digest(&SHA256, &raw).as_ref()) != i.sha256
            }
        {
            return Err("Provider digest mismatch".into());
        }
        raw
    };
    if (i.ext == "mp4" && !silent_mp4(&raw))
        || (i.ext == "webm" && !raw.starts_with(b"\x1a\x45\xdf\xa3"))
    {
        return Err("Unexpected video format or audio track".into());
    }
    let h = hex(digest(&SHA256, &raw).as_ref());
    fs::create_dir_all(folder).map_err(|e| e.to_string())?;
    let p = folder.join(format!("{}.{}", &h[..24], i.ext));
    atomic(
        &p.with_extension(format!("{}.json", i.ext)),
        &serde_json::to_vec_pretty(&json!({"item":i,"download_url":url,"sha256":h})).unwrap(),
    )?;
    atomic(&p, &raw)?;
    Ok((p, h))
}
enum Done {
    Page(Page),
    Preview(Vec<u8>),
    Saved(PathBuf, String),
}
#[derive(Default)]
pub(super) struct Online {
    provider: usize,
    term: String,
    query: Option<(usize, String)>,
    page: usize,
    more: bool,
    items: Vec<Item>,
    selected: Option<usize>,
    preview: Option<TextureHandle>,
    status: String,
    rx: Option<Receiver<Result<Done, String>>>,
    saved: Option<(PathBuf, String)>,
}
impl Online {
    fn job(&mut self, ctx: &Context, task: impl FnOnce() -> Result<Done, String> + Send + 'static) {
        if self.rx.is_some() {
            return;
        }
        let (tx, rx) = channel();
        self.rx = Some(rx);
        let ctx = ctx.clone();
        thread::spawn(move || {
            let _ = tx.send(task());
            ctx.request_repaint()
        });
    }
}
impl Gallery {
    pub(super) fn online_panel(&mut self, ui: &mut Ui) {
        let o = &mut self.online;
        if o.query.is_none() && o.term.is_empty() {
            o.term = "animation".into()
        }
        if let Some(rx) = &o.rx {
            match rx.try_recv() {
                Ok(res) => {
                    o.rx = None;
                    match res {
                        Ok(Done::Page(p)) => {
                            o.more = p.more;
                            o.status =
                                format!("{} · Page {} · {} results", p.mode, o.page, p.items.len());
                            o.items = p.items;
                        }
                        Ok(Done::Preview(raw)) => match catalog::decode(&raw) {
                            Ok(im) => {
                                o.preview =
                                    Some(texture(ui.ctx(), "online-preview", &im.into_rgba8()))
                            }
                            Err(e) => o.status = e,
                        },
                        Ok(Done::Saved(p, h)) => {
                            o.saved = Some((p, h));
                            o.status =
                                "Saved video and attribution JSON. Apply requires Frame.".into();
                        }
                        Err(e) => o.status = e,
                    }
                }
                Err(std::sync::mpsc::TryRecvError::Disconnected) => {
                    o.rx = None;
                    o.status = "Request interrupted".into()
                }
                _ => ui.ctx().request_repaint_after(Duration::from_millis(150)),
            }
        }
        let busy = o.rx.is_some();
        let mut page = None;
        ui.add_enabled_ui(!busy, |ui| {
            ui.horizontal(|ui| {
                ComboBox::from_id_salt("provider")
                    .selected_text(NAMES[o.provider])
                    .show_ui(ui, |ui| {
                        for (i, n) in NAMES.iter().enumerate() {
                            ui.selectable_value(&mut o.provider, i, *n);
                        }
                    });
                let edit = ui.add(
                    TextEdit::singleline(&mut o.term)
                        .char_limit(100)
                        .desired_width(170.),
                );
                if ui.button("Search").clicked()
                    || edit.lost_focus() && ui.input(|i| i.key_pressed(Key::Enter))
                {
                    if (2..=4).contains(&o.provider) {
                        if let Some(u) = external_url(o.provider, &o.term) {
                            ui.ctx().open_url(OpenUrl::new_tab(u));
                        }
                        o.status = if o.provider==3{"WallsFlow native search not confirmed. Copy query, then search on its site."}else{"Browser search. Download only on provider site where permitted."}.into()
                    } else {
                        o.query = Some((o.provider, o.term.clone()));
                        page = Some(1)
                    }
                }
                if let Some(u) = external_url(o.provider, &o.term) {
                    ui.hyperlink_to("Open on website", u);
                }
                if o.provider == 3 && ui.button("Copy query").clicked() {
                    ui.ctx().copy_text(o.term.clone());
                }
                if ui
                    .add_enabled(o.page > 1, Button::new("Previous"))
                    .clicked()
                {
                    page = Some(o.page - 1)
                }
                if ui.add_enabled(o.more, Button::new("Next")).clicked() {
                    page = Some(o.page + 1)
                }
            });
        });
        if let Some(page) = page {
            let (p, q) = o.query.clone().unwrap();
            let a = self.agent.clone();
            o.page = page;
            o.items.clear();
            o.selected = None;
            o.saved = None;
            o.preview = None;
            o.more = false;
            o.status = "Searching…".into();
            o.job(ui.ctx(), move || search(&a, p, &q, page).map(Done::Page));
        }
        let mut picked = None;
        ui.horizontal_top(|ui| {
            ui.vertical(|ui| {
                ui.set_width(260.);
                ScrollArea::vertical().max_height(250.).show(ui, |ui| {
                    for (i, item) in o.items.iter().enumerate() {
                        if ui
                            .add_enabled(
                                !busy,
                                Button::new(&item.title)
                                    .selected(o.selected == Some(i))
                                    .wrap(),
                            )
                            .clicked()
                        {
                            picked = Some(i)
                        }
                    }
                });
            });
            if let Some(tex) = &o.preview {
                ui.add(
                    egui::Image::new((tex.id(), vec2(420., 240.)))
                        .fit_to_exact_size(vec2(420., 240.)),
                );
            } else {
                ui.allocate_ui(vec2(420., 240.), |ui| {
                    ui.label("Select a result for a still preview");
                });
            }
        });
        if let Some(i) = picked {
            o.selected = Some(i);
            o.saved = None;
            o.preview = None;
            let u = o.items[i].thumb.clone();
            let a = self.agent.clone();
            if !u.is_empty() {
                o.job(ui.ctx(), move || {
                    fetch(&a, &u, 2 * 1024 * 1024).map(Done::Preview)
                });
            }
        }
        if let Some(i) = o.selected {
            let item = o.items[i].clone();
            ui.label(format!(
                "{}\n{} · {}",
                item.title, item.author, item.license
            ));
            ui.label(if item.allowed {
                "Eligible; review rights. Silent format checked on download."
            } else {
                "Direct video download unavailable."
            });
            ui.horizontal(|ui| {
                if item.source.starts_with("https://commons.wikimedia.org/")
                    || item.source.starts_with("https://images.nasa.gov/")
                    || item.source.starts_with("https://wallhaven.cc/")
                    || item.source.starts_with("https://science.nasa.gov/svs/")
                {
                    ui.hyperlink_to("Open source / rights", &item.source);
                }
                if ui
                    .add_enabled(!busy && item.allowed, Button::new("Download video"))
                    .clicked()
                {
                    let a = self.agent.clone();
                    o.status = "Downloading and verifying…".into();
                    o.job(ui.ctx(), move || {
                        download(&a, &item, &catalog::folder().join("Motion").join("Online"))
                            .map(|(p, h)| Done::Saved(p, h))
                    });
                }
                if ui
                    .add_enabled(
                        !busy && o.saved.is_some() && self.live.path.is_some(),
                        Button::new("Apply saved video"),
                    )
                    .clicked()
                {
                    let (p, h) = o.saved.as_ref().unwrap();
                    o.status = if !p.is_symlink()
                        && fs::File::open(p).is_ok_and(|f| {
                            let mut raw = vec![];
                            f.take(MAX as u64 + 1).read_to_end(&mut raw).is_ok()
                                && hex(digest(&SHA256, &raw).as_ref()) == *h
                        }) {
                        self.live
                            .start(p)
                            .err()
                            .unwrap_or("Playback started.".into())
                    } else {
                        "Saved file changed".into()
                    };
                }
            });
        }
        ui.label(&o.status);
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn safety() {
        assert!(!safe("https://upload.wikimedia.org@evil.org"));
        assert!(external_url(2, "a&b").unwrap().ends_with("a%26b"));
        assert_eq!(
            external_url(3, "private query").unwrap(),
            "https://wallsflow.com/live-wallpapers/"
        );
        let file = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../motion/orbit.mp4");
        assert!(silent_mp4(&fs::read(file).unwrap()));
    }
    #[test]
    #[ignore = "live network"]
    fn live_search() {
        let a = catalog::network();
        let p1 = search(&a, 0, "silent", 1).unwrap();
        let p2 = search(&a, 0, "silent", 2).unwrap();
        assert!(
            !p1.items.is_empty() && !p2.items.is_empty() && p1.items[0].title != p2.items[0].title
        );
        assert!(!search(&a, 5, "ocean", 1).unwrap().items.is_empty());
        let folder = std::env::temp_dir().join(format!("aw-online-{}", std::process::id()));
        fs::create_dir(&folder).unwrap();
        for (provider, query, page) in [
            (1, "Crescent Moon Olympus", 1),
            (0, "svs:Moon Phases Loop", 2),
        ] {
            let found = search(&a, provider, query, page).unwrap();
            let item = found
                .items
                .iter()
                .find(|item| item.allowed)
                .expect("eligible result");
            let (p, h) = download(&a, item, &folder).unwrap();
            assert_eq!(hex(digest(&SHA256, &fs::read(&p).unwrap()).as_ref()), h);
            assert!(p.with_extension(format!("{}.json", item.ext)).exists());
            eprintln!("Verified live download from {}", item.source);
        }
        fs::remove_dir_all(folder).unwrap();
    }
}

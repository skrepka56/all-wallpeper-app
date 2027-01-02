//! Bundled, animated contact sheets. Fetch only selected, hash-pinned MP4s.
use super::*;
use ring::digest::{digest, SHA256};
use std::{
    fs,
    io::{Read, Write},
    path::Path,
};

const MOON:&str="https://assets.science.nasa.gov/content/dam/science/cds/svs/a000000/a004300/a004310/moon_1080p30.mp4";
const REVISION: &str = "aa70cb85595c84e0f68f00e07e47af9e29dc6122";

#[derive(Clone, serde::Deserialize)]
struct Clip {
    id: String,
    title: String,
    provider: String,
    seconds: f64,
    size: usize,
    sha256: String,
}
impl Clip {
    fn sheet(&self) -> &'static [u8] {
        match self.id.as_str() {
            "horizon" => include_bytes!("../../motion/horizon.jpg"),
            "borealis" => include_bytes!("../../motion/borealis.jpg"),
            "orbit" => include_bytes!("../../motion/orbit.jpg"),
            "swell" => include_bytes!("../../motion/swell.jpg"),
            "lanterns" => include_bytes!("../../motion/lanterns.jpg"),
            "ribbon" => include_bytes!("../../motion/ribbon.jpg"),
            "moon" => include_bytes!("../../motion/moon.jpg"),
            _ => unreachable!("invalid bundled item"),
        }
    }
    fn url(&self) -> String {
        if self.id == "moon" {
            return MOON.into();
        }
        let root = catalog::RAW.trim_end_matches("all-wallpaper/main/");
        format!("{root}all-wallpaper-app/{REVISION}/motion/{}.mp4", self.id)
    }
    fn verify(&self, input: impl Read) -> Result<Vec<u8>, String> {
        let mut raw = Vec::new();
        input
            .take(self.size as u64 + 1)
            .read_to_end(&mut raw)
            .map_err(|_| "Incomplete file.")?;
        let hash: String = digest(&SHA256, &raw)
            .as_ref()
            .iter()
            .map(|b| format!("{b:02x}"))
            .collect();
        if raw.len() != self.size || hash != self.sha256 {
            return Err("Video verification failed. Check the file and retry.".into());
        }
        Ok(raw)
    }
    fn download(&self, agent: &ureq::Agent, path: &Path) -> Result<(), String> {
        let response = agent
            .get(&self.url())
            .call()
            .map_err(|_| "Cannot download the video. Check the connection and retry.")?;
        if response.status() != 200 {
            return Err("Unexpected response from the video provider.".into());
        }
        self.save(response.into_reader(), path)
    }
    fn save(&self, input: impl Read, path: &Path) -> Result<(), String> {
        let bytes = self.verify(input)?;
        fs::create_dir_all(path.parent().unwrap()).map_err(|e| e.to_string())?;
        let tmp = path.with_extension(format!("{}.part", std::process::id()));
        let mut file = fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&tmp)
            .map_err(|e| e.to_string())?;
        let result = file.write_all(&bytes);
        drop(file);
        let result = result.and_then(|_| fs::hard_link(&tmp, path));
        let _ = fs::remove_file(tmp);
        result.map_err(|e| e.to_string())
    }
    fn apply(&self, path: &Path, live: &mut frame_live::Session) -> Result<(), String> {
        if !path.is_file() || path.is_symlink() {
            return Err("Not a regular file.".into());
        }
        self.verify(fs::File::open(path).map_err(|e| e.to_string())?)?;
        live.start(path)
    }
}

pub(super) struct Library {
    clips: Vec<Clip>,
    selected: usize,
    sheet: Option<TextureHandle>,
    paused: bool,
    frame: usize,
    status: String,
    pending: Option<Receiver<Result<(), String>>>,
}
impl Default for Library {
    fn default() -> Self {
        Self {
            clips: serde_json::from_slice(include_bytes!("../../motion/index.json")).unwrap(),
            selected: 0,
            sheet: None,
            paused: false,
            frame: 0,
            status: String::new(),
            pending: None,
        }
    }
}

impl Gallery {
    pub(super) fn motion_panel(&mut self, ui: &mut Ui) {
        if ui.button("Online search…").clicked(){self.dialog=Some(Dialog::Online);}
        let m = &mut self.motion;
        if let Some(rx) = &m.pending {
            match rx.try_recv() {
                Ok(res) => {
                    m.status = res.err().unwrap_or_else(|| "Verified and saved.".into());
                    m.pending = None
                }
                Err(std::sync::mpsc::TryRecvError::Disconnected) => {
                    m.status = "Download interrupted.".into();
                    m.pending = None
                }
                _ => ui.ctx().request_repaint_after(Duration::from_millis(150)),
            }
        }
        let folder = catalog::folder().join("Motion");
        let busy = m.pending.is_some();
        ui.horizontal_top(|ui| {
            ui.vertical(|ui| {
                ui.set_width(202.);
                ui.add_enabled_ui(!busy, |ui| {
                    for (i, item) in m.clips.iter().enumerate() {
                        let b = Button::new(&item.title).selected(i == m.selected);
                        if ui.add_sized([195., 31.], b).clicked() {
                            m.selected = i;
                            m.sheet = None;
                            m.status.clear();
                            m.frame = 0;
                        }
                    }
                });
            });
            let item = &m.clips[m.selected];
            let sheet = m.sheet.get_or_insert_with(|| {
                let img = image::load_from_memory(item.sheet()).unwrap().into_rgba8();
                texture(ui.ctx(), &item.id, &img)
            });
            if !m.paused {
                m.frame = (ui.input(|i| i.time) * 24. / item.seconds) as usize % 24;
                ui.ctx()
                    .request_repaint_after(Duration::from_secs_f64(item.seconds / 24.));
            }
            let origin = pos2((m.frame % 6) as f32 / 6., (m.frame / 6) as f32 / 4.);
            ui.add(
                egui::Image::new((sheet.id(), vec2(448., 252.)))
                    .uv(Rect::from_min_size(origin, vec2(1. / 6., 1. / 4.))),
            );
        });
        let item = &m.clips[m.selected];
        let path = folder.join(format!("{}.mp4", item.id));
        let saved = path.is_file() && !path.is_symlink();
        ui.label(format!(
            "{}   ·   1080p   ·   {} s   ·   {:.2} MB   ·   Silent loop",
            item.provider,
            item.seconds,
            item.size as f64 / 1e6
        ));
        ui.horizontal(|ui| {
            if ui
                .button(if m.paused {
                    "Play preview"
                } else {
                    "Pause preview"
                })
                .clicked()
            {
                m.paused = !m.paused
            }
            if ui
                .add_enabled(
                    !busy && !saved,
                    Button::new(if busy {
                        "Downloading…"
                    } else if saved {
                        "Saved"
                    } else {
                        "Download MP4"
                    }),
                )
                .clicked()
            {
                let (tx, rx) = channel();
                let (agent, clip, file, ctx) = (
                    self.agent.clone(),
                    item.clone(),
                    path.clone(),
                    ui.ctx().clone(),
                );
                m.pending = Some(rx);
                m.status = "Downloading and verifying…".into();
                thread::spawn(move || {
                    let _ = tx.send(clip.download(&agent, &file));
                    ctx.request_repaint();
                });
            }
            if ui
                .add_enabled(saved && self.live.path.is_some(), Button::new("Apply"))
                .clicked()
            {
                m.status = item
                    .apply(&path, &mut self.live)
                    .err()
                    .unwrap_or_else(|| "Playback started. Use Player settings to stop.".into())
            }
            if ui
                .add_enabled(saved, Button::new("Copy file path"))
                .clicked()
            {
                ui.ctx().copy_text(path.display().to_string());
            }
            if ui.button("Player settings").clicked() {
                self.dialog = Some(Dialog::Live)
            }
        });
        if !m.status.is_empty() {
            ui.label(&m.status);
        }
        if saved {
            ui.label(path.display().to_string());
        }
        if self.live.path.is_none() {
            ui.label("Apply requires Frame. Preview and download work without it.");
        }
        ui.separator();
        ui.horizontal_wrapped(|ui| {
            ui.label("More sources in browser:");
            ui.hyperlink_to("NASA", "https://science.nasa.gov/svs/moon-phases-loop/");
            ui.hyperlink_to("MotionBGs", "https://motionbgs.com/");
            ui.hyperlink_to("WallsFlow", "https://wallsflow.com/");
            ui.label("Check usage rights before import.");
        });
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn preview_without_frame() {
        let ctx = Context::default();
        let mut app = Gallery::new(&ctx, true, true);
        app.live.path = None;
        app.dialog = Some(Dialog::Discover);
        for i in 0..app.motion.clips.len() {
            app.motion.selected = i;
            app.motion.sheet = None;
            let out = ctx.run(RawInput::default(), |ctx| app.render(ctx));
            assert!(!out.shapes.is_empty());
            assert_eq!(app.motion.sheet.as_ref().unwrap().size(), [1536, 576]);
        }
    }
    #[test]
    fn download_without_frame() {
        let lib = Library::default();
        let dir = std::env::temp_dir().join(format!("all-wallpaper-motion-{}", std::process::id()));
        fs::create_dir(&dir).unwrap();
        for clip in &lib.clips {
            if clip.id == "moon" {
                assert_eq!(clip.url(), MOON);
                continue;
            }
            let name = format!("{}.mp4", clip.id);
            let dst = dir.join(&name);
            let src = Path::new(env!("CARGO_MANIFEST_DIR"))
                .join("../../motion")
                .join(&name);
            let mut data = fs::read(src).unwrap();
            assert!(clip.url().ends_with(&format!("/{REVISION}/motion/{name}")));
            clip.save(&data[..], &dst).unwrap();
            assert_eq!(data, fs::read(&dst).unwrap());
            assert!(clip.save(&data[..], &dst).is_err());
            fs::remove_file(&dst).unwrap();
            data[0] ^= 1;
            assert!(clip.save(&data[..], &dst).is_err());
            assert!(!dst.exists());
        }
        fs::remove_dir(dir).unwrap();
    }

    #[test]
    #[ignore = "contacts GitHub and NASA; run manually with --ignored"]
    fn real_downloads_without_frame() {
        let agent = catalog::network();
        let dir = std::env::temp_dir().join(format!("all-wallpaper-online-{}", std::process::id()));
        fs::create_dir(&dir).unwrap();
        for item in Library::default().clips {
            let path = dir.join(format!("{}.mp4", item.id));
            item.download(&agent, &path).unwrap();
            item.verify(fs::File::open(&path).unwrap()).unwrap();
            fs::remove_file(path).unwrap();
        }
        fs::remove_dir(dir).unwrap();
    }
}

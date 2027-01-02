//! Optional external frame-rust 3.9.1 player. No shell or auto-downloads.
use std::{
    fs, io,
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
};

pub const MEDIA: &[&str] = &[
    "mp4", "webm", "mkv", "mov", "avi", "m4v", "wmv", "gif", "png", "jpg", "jpeg", "webp",
];
pub const SCALES: [&str; 4] = ["fill", "fit", "stretch", "center"];
pub const WORKER: &str = if cfg!(windows) {
    "frame-tools.exe"
} else {
    "frame-tools"
};

fn default_tool() -> Option<PathBuf> {
    #[cfg(windows)]
    let path = PathBuf::from(std::env::var_os("LOCALAPPDATA")?)
        .join("Programs/frame-rust/bin/frame-tools.exe");
    #[cfg(not(windows))]
    let path = PathBuf::from("/usr/bin/frame-tools");
    tool(&path).ok()
}

fn tool(path: &Path) -> Result<PathBuf, String> {
    let p = path
        .canonicalize()
        .map_err(|_| format!("Locate {WORKER} in the installed Frame folder."))?;
    if !path.is_absolute()
        || !p.is_file()
        || !p
            .file_name()
            .and_then(|x| x.to_str())
            .is_some_and(|x| x.eq_ignore_ascii_case(WORKER))
    {
        return Err(format!("Choose the trusted {WORKER} executable."));
    }
    Ok(p)
}

fn media_file(path: &Path) -> Result<(PathBuf, &'static str), String> {
    let file = path
        .canonicalize()
        .map_err(|_| "Cannot open the media file.")?;
    if !file.is_file() {
        return Err("Choose a regular file.".into());
    }
    let ext = file
        .extension()
        .and_then(|s| s.to_str())
        .unwrap_or_default()
        .to_ascii_lowercase();
    let kind = if MEDIA.contains(&ext.as_str()) {
        "run-video"
    } else if ext == "pkg" {
        "run-scene"
    } else if file
        .file_name()
        .unwrap_or_default()
        .to_string_lossy()
        .to_ascii_lowercase()
        .ends_with(".model3.json")
    {
        "run-live2d"
    } else {
        return Err("Choose supported media, a .pkg scene or a .model3.json model.".into());
    };
    Ok((file, kind))
}

fn command(exe: &Path) -> Command {
    let mut cmd = Command::new(exe);
    cmd.current_dir(exe.parent().unwrap())
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x08000000);
    }
    cmd
}

pub struct Session {
    pub path: Option<PathBuf>,
    pub sound: bool,
    pub scale: usize,
    pub status: String,
    child: Option<Child>,
    manager: Option<Child>,
    cached: Option<PathBuf>,
}
impl Session {
    pub fn new() -> Self {
        Self {
            path: default_tool(),
            sound: false,
            scale: 0,
            status: String::new(),
            child: None,
            manager: None,
            cached: None,
        }
    }
    pub fn locate(&mut self, path: PathBuf) -> Result<(), String> {
        self.path = Some(tool(&path)?);
        self.status.clear();
        Ok(())
    }
    fn worker(&self) -> Result<PathBuf, String> {
        tool(
            self.path
                .as_deref()
                .ok_or("Locate the installed Frame worker first.")?,
        )
    }
    pub fn start(&mut self, path: &Path) -> Result<(), String> {
        let exe = self.worker()?;
        let (file, kind) = media_file(path)?;
        let mut cmd = command(&exe);
        cmd.arg(kind).arg(file);
        if kind == "run-video" {
            cmd.arg("--scale").arg(SCALES[self.scale]);
            if self.sound {
                cmd.arg("--unmute");
            }
        } else if kind == "run-scene" && !self.sound {
            cmd.arg("--mute");
        }
        self.stop().map_err(|e| e.to_string())?;
        self.child = Some(
            cmd.spawn()
                .map_err(|e| format!("Could not start Frame: {e}"))?,
        );
        self.status = "Playback started.".into();
        Ok(())
    }
    pub fn selected(&mut self, folder: &Path, bytes: &[u8], ext: &str) -> Result<(), String> {
        use std::{
            io::Write,
            time::{SystemTime, UNIX_EPOCH},
        };
        fs::create_dir_all(folder).map_err(|e| e.to_string())?;
        let stamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap_or_default()
            .as_nanos();
        let file = folder.join(format!("frame-{}-{stamp}.{ext}", std::process::id()));
        let mut f = fs::File::create_new(&file).map_err(|e| e.to_string())?;
        let written = f.write_all(bytes);
        drop(f);
        if let Err(e) = written
            .map_err(|e| e.to_string())
            .and_then(|_| self.start(&file))
        {
            let _ = fs::remove_file(file);
            return Err(e);
        }
        self.cached = Some(file);
        Ok(())
    }
    pub fn open_manager(&mut self) -> Result<(), String> {
        if let Some(child) = self.manager.as_mut() {
            if matches!(child.try_wait(), Ok(None)) {
                self.status = "Frame manager is already open.".into();
                return Ok(());
            }
        }
        let path = self.worker()?;
        let parent = path.parent().unwrap();
        #[cfg(windows)]
        let exe = parent
            .parent()
            .ok_or("Missing Frame folder")?
            .join("frame-rust.exe");
        #[cfg(not(windows))]
        let exe = parent.join("frame-rust");
        self.manager = Some(
            command(&exe)
                .spawn()
                .map_err(|e| format!("Cannot open Frame manager: {e}"))?,
        );
        self.status = "Frame manager runs independently.".into();
        Ok(())
    }
    pub fn stop(&mut self) -> io::Result<()> {
        if let Some(child) = self.child.as_mut() {
            if child.try_wait()?.is_none() {
                child.kill()?;
            }
            child.wait()?;
        }
        self.child = None;
        if let Some(path) = self.cached.take() {
            let _ = fs::remove_file(path);
        }
        self.status = "Playback stopped.".into();
        Ok(())
    }
    pub fn poll(&mut self) -> bool {
        if let Some(manager) = self.manager.as_mut() {
            if let Ok(Some(_)) = manager.try_wait() {
                self.manager = None;
            }
        }
        if let Some(child) = self.child.as_mut() {
            if let Ok(Some(code)) = child.try_wait() {
                let _ = self.stop();
                if !code.success() {
                    self.status =
                        format!("Frame exited ({code}). Check media and desktop support.");
                }
            }
        }
        self.child.is_some() || self.manager.is_some()
    }
}
impl Drop for Session {
    fn drop(&mut self) {
        let _ = self.stop();
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn rejects_non_media_and_non_worker() {
        let file = Path::new(env!("CARGO_MANIFEST_DIR")).join("Cargo.toml");
        assert!(media_file(&file).is_err());
        assert!(tool(&file).is_err());
        assert!(tool(Path::new(WORKER)).is_err());
    }
    #[cfg(target_os = "linux")]
    #[test]
    fn launch_and_reap_only_our_child() {
        use std::{os::unix::fs::PermissionsExt, thread, time::Duration};
        let folder = std::env::temp_dir().join(format!("aw-frame-test-{}", std::process::id()));
        fs::create_dir(&folder).unwrap();
        let exe = folder.join(WORKER);
        fs::write(
            &exe,
            "#!/bin/sh\nprintf '%s\\n' \"$@\" > args\nexec sleep 10\n",
        )
        .unwrap();
        fs::set_permissions(&exe, fs::Permissions::from_mode(0o700)).unwrap();
        for (name, kind) in [
            ("scene.pkg", "run-scene"),
            ("model.model3.json", "run-live2d"),
        ] {
            let f = folder.join(name);
            fs::write(&f, b"dummy").unwrap();
            assert_eq!(media_file(&f).unwrap().1, kind);
        }
        let video = folder.join("Snow & ночь.MP4");
        fs::write(&video, b"test").unwrap();
        let mut s = Session::new();
        s.locate(exe).unwrap();
        s.scale = 1;
        s.start(&video).unwrap();
        for _ in 0..100 {
            if fs::read_to_string(folder.join("args"))
                .unwrap_or_default()
                .ends_with("fit\n")
            {
                break;
            }
            thread::sleep(Duration::from_millis(10));
        }
        assert_eq!(
            fs::read_to_string(folder.join("args")).unwrap(),
            format!("run-video\n{}\n--scale\nfit\n", video.display())
        );
        assert!(s.poll());
        s.selected(&folder, b"test", "png").unwrap();
        let tmp = s.cached.clone().unwrap();
        assert!(tmp.exists());
        s.stop().unwrap();
        assert!(!tmp.exists());
        assert!(video.exists());
        assert!(!s.poll());
        fs::remove_dir_all(folder).unwrap();
    }
}

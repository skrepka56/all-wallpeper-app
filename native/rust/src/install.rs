use std::{fs, path::Path};
use crate::catalog::{decode,folder,frame};

/// Two slots allow the shell to keep the previous file while applying changes.
pub fn apply(raw:&[u8],size:(u32,u32),placement:usize)->Result<(),String> {
    let dir = folder().join("Wallpapers");
    fs::create_dir_all(&dir).map_err(|_| "Cannot create wallpaper folder")?;
    let marker=dir.join("current");
    let id=if fs::read_to_string(&marker).as_deref().ok()==Some("1") {"2"} else {"1"};
    let path=dir.join(format!("background-{id}.png"));
    let picture=frame(decode(raw)?,size,placement);
    picture.to_rgb8().save(&path).map_err(|_| "Cannot save this wallpaper")?;
    install(&path)?;
    fs::write(marker,id).map_err(|_| "Wallpaper set. Could not record the current slot.".into())
}

#[cfg(windows)]
fn install(path:&Path)->Result<(),String> {
    use std::os::windows::ffi::OsStrExt;
    #[link(name="user32")]
    extern "system" {
        fn SystemParametersInfoW(action:u32,param:u32,value:*mut std::ffi::c_void,flags:u32)->i32;
    }
    let mut wide:Vec<u16>=path.as_os_str().encode_wide().chain(Some(0)).collect();
    // SPI_SETDESKWALLPAPER takes a NUL-terminated UTF-16 path; wide lives through the call.
    if unsafe {SystemParametersInfoW(0x0014,0,wide.as_mut_ptr().cast(),3)}==0 {
        return Err(std::io::Error::last_os_error().to_string());
    }
    Ok(())
}

#[cfg(not(windows))]
fn install(path:&Path)->Result<(),String> {
    use std::{env,process::Command};
    fn run(bin:&str,args:&[&str])->Result<String,String>{
        let r=Command::new(bin).args(args).output().map_err(|_| format!("Cannot start {bin}"))?;
        if !r.status.success(){return Err(format!("{bin} could not change your wallpaper."));}
        Ok(String::from_utf8_lossy(&r.stdout).into_owned())
    }
    let session = env::var("XDG_CURRENT_DESKTOP").or_else(|_|env::var("DESKTOP_SESSION"))
        .unwrap_or_default().to_lowercase();
    let file=path.to_str().ok_or("Cannot read the wallpaper path")?;
    if session.contains("plasma") || session.contains("kde"){
        run("plasma-apply-wallpaperimage",&[file])?;
    } else if session.contains("xfce"){
        let keys=run("xfconf-query",&["-c","xfce4-desktop","-l"])?;
        let mut applied=false;
        for key in keys.lines().filter(|s|s.starts_with("/backdrop/")&&s.ends_with("/last-image")){
            run("xfconf-query",&["-c","xfce4-desktop","-p",key,"-s",file])?;
            applied=true;
        }
        if !applied{return Err("Set a background once in Xfce settings first.".into());}
    } else if session.contains("mate"){
        run("gsettings",&["set","org.mate.background","picture-filename",file])?;
    } else if ["gnome","unity","ubuntu","cinnamon","budgie"].iter().any(|s|session.contains(*s)){
        let schema=if session.contains("cinnamon"){"org.cinnamon.desktop.background"}
            else {"org.gnome.desktop.background"};
        let uri=url::Url::from_file_path(path).map_err(|_|"Invalid local path")?;
        let keys=run("gsettings",&["list-keys",schema])?;
        if !keys.lines().any(|k|k=="picture-uri"){return Err("Desktop background settings missing".into());}
        for k in ["picture-uri","picture-uri-dark"]{
            if keys.lines().any(|key|key==k){run("gsettings",&["set",schema,k,uri.as_str()])?;}
        }
    } else {return Err("Use Save original and set the wallpaper in your desktop settings.".into());}
    Ok(())
}

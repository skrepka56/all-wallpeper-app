fn main() {
    println!("cargo:rerun-if-changed=../desktop/icon.ico");
    #[cfg(windows)]
    {
        winres::WindowsResource::new()
            .set_icon("../desktop/icon.ico")
            .set("CompanyName", "All Wallpaper Project")
            .set("ProductName", "All Wallpaper • Rust Edition")
            .set("FileDescription", "All Wallpaper • Rust Edition")
            .set("LegalCopyright", "© All Wallpaper contributors")
            .compile()
            .expect("Windows application resources");
    }
}

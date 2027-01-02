fn main() {
    println!("cargo:rerun-if-changed=../desktop/icon.ico");
    #[cfg(windows)]
    {
        winres::WindowsResource::new()
            .set_icon("../desktop/icon.ico")
            .set("CompanyName", "All Wallpeper Project")
            .set("ProductName", "All Wallpeper • Rust Edition")
            .set("FileDescription", "All Wallpeper • Rust Edition")
            .set("LegalCopyright", "© All Wallpeper contributors")
            .compile()
            .expect("Windows application resources");
    }
}

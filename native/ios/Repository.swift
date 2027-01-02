import Foundation
import UIKit
import ImageIO
import Photos

struct Folder: Decodable, Identifiable {
    let path: String
    let sha: String
    var id: String { path }
    var name: String { path.components(separatedBy: "--").last ?? path }
}

struct Picture: Identifiable, Codable {
    let path: String
    let bytes: Int
    let title: String
    var id: String { path }
    var name: String {
        let base = ((path as NSString).lastPathComponent as NSString).deletingPathExtension
        return title.isEmpty ? base.replacingOccurrences(of: "_", with: " ") : title
    }
    var fileType: String { (path as NSString).pathExtension.lowercased() }
    var fileSize: String { ByteCountFormatter.string(fromByteCount: Int64(bytes), countStyle: .file) }
}

struct Catalog: Decodable {
    let folders: [Folder]
    let chosen: [Picture]

    private enum Keys: CodingKey { case folders, chosen }

    init(from decoder: Decoder) throws {
        let root = try decoder.container(keyedBy: Keys.self)
        folders = try root.decode([Folder].self, forKey: .folders)
        var items = try root.nestedUnkeyedContainer(forKey: .chosen)
        var photos = [Picture]()
        while !items.isAtEnd {
            var row = try items.nestedUnkeyedContainer()
            photos.append(Picture(path: try row.decode(String.self),
                                  bytes: try row.decode(Int.self),
                                  title: try row.decode(String.self)))
        }
        chosen = photos
    }

    init(folders: [Folder], chosen: [Picture]) {
        self.folders = folders
        self.chosen = chosen
    }

    static func bundled() throws -> Catalog {
        guard let file = Bundle.main.url(forResource: "catalog", withExtension: "json") else {
            throw GalleryError("The starter catalog is unavailable.")
        }
        return try JSONDecoder().decode(Catalog.self, from: Data(contentsOf: file))
    }
}

struct GalleryError: LocalizedError {
    let message: String
    init(_ message: String) { self.message = message }
    var errorDescription: String? { message }
}

actor Repository {
    static let shared = Repository()
    private let trees = "https://api.github.com/repos/skrepka56/all-wallpaper/git/trees/"
    private let raw = "https://raw.githubusercontent.com/skrepka56/all-wallpaper/main/"
    private let block = 1024 * 1024
    private let session: URLSession
    private let thumbnails = NSCache<NSString, UIImage>()

    init() {
        let config = URLSessionConfiguration.default
        config.httpMaximumConnectionsPerHost = 4
        config.timeoutIntervalForRequest = 18
        config.timeoutIntervalForResource = 90
        config.httpAdditionalHeaders = ["User-Agent": "All-Wallpaper-iOS/2.0.1"]
        config.urlCache = URLCache(memoryCapacity: 6 * 1024 * 1024, diskCapacity: 80 * 1024 * 1024, diskPath: nil)
        session = URLSession(configuration: config)
        thumbnails.totalCostLimit = 32 * 1024 * 1024
    }

    private struct Tree: Decodable {
        struct Entry: Decodable {
            let type: String
            let mode: String
            let sha: String
            let path: String
            let size: Int?
        }
        let truncated: Bool
        let tree: [Entry]
    }

    private func fetch(_ url: URL, limit: Int) async throws -> Data {
        try Task.checkCancellation()
        let policy: URLRequest.CachePolicy = url.lastPathComponent == "catalog.json" || url.lastPathComponent == "main"
            ? .reloadIgnoringLocalCacheData : .useProtocolCachePolicy
        let (file, response) = try await session.download(for: URLRequest(url: url, cachePolicy: policy))
        defer { try? FileManager.default.removeItem(at: file) }
        try Task.checkCancellation()
        guard let http = response as? HTTPURLResponse, http.url?.scheme == "https",
              http.url?.host == url.host else { throw GalleryError("Unexpected download source.") }
        switch http.statusCode {
        case 200: break
        case 403, 429: throw GalleryError("GitHub request limit reached. Try again later.")
        case 404: throw GalleryError("File not found. Refresh the library.")
        default: throw GalleryError("GitHub returned status \(http.statusCode).")
        }
        let size = try file.resourceValues(forKeys: [.fileSizeKey]).fileSize ?? 0
        guard size > 0, size <= limit else { throw GalleryError("The file is empty or exceeds the size limit.") }
        return try Data(contentsOf: file, options: .mappedIfSafe)
    }

    func latest(manual: Bool) async throws -> Catalog {
        if manual { thumbnails.removeAllObjects() }
        do {
            let url = URL(string: raw + ".wallpaper/catalog.json")!
            let data = try await fetch(url, limit: 12 * block)
            let fresh = try JSONDecoder().decode(Catalog.self, from: data)
            let folders = fresh.folders.filter { !$0.path.isEmpty && !$0.path.hasPrefix(".") && !$0.path.contains("/") }
            return Catalog(folders: folders, chosen: fresh.chosen.filter { $0.bytes > 0 && valid($0.path) })
        } catch {
            try Task.checkCancellation()
            return try await fallback()
        }
    }

    // Allow indexing to catch up after a push. Only fetch the root tree here.
    private func fallback() async throws -> Catalog {
        let data = try await fetch(URL(string: trees + "main")!, limit: 2 * block)
        let root = try JSONDecoder().decode(Tree.self, from: data)
        let result = root.tree.filter {
            $0.type == "tree" && !$0.path.hasPrefix(".") && !$0.path.contains("/")
        }.map { Folder(path: $0.path, sha: $0.sha) }
        guard !root.truncated else { throw GalleryError("GitHub returned an incomplete directory.") }
        let names = Set(result.map(\.path))
        var chosen = try Catalog.bundled().chosen.filter {
            guard let folder = $0.path.split(separator: "/").first else { return false }
            return $0.path.contains("/") && names.contains(String(folder))
        }
        for item in root.tree {
            guard item.type == "blob", item.mode != "120000", valid(item.path),
                  let size = item.size, size > 0 else { continue }
            chosen.append(Picture(path: item.path, bytes: size, title: ""))
        }
        let folders = result.sorted { $0.path.localizedStandardCompare($1.path) == .orderedAscending }
        return Catalog(folders: folders, chosen: chosen)
    }

    func pictures(in folder: Folder) async throws -> ([Picture], Bool) {
        guard [40, 64].contains(folder.sha.count), folder.sha.allSatisfy({ $0.isHexDigit }) else {
            throw GalleryError("Please refresh the library.")
        }
        let url = URL(string: trees + folder.sha + "?recursive=1")!
        let tree = try JSONDecoder().decode(Tree.self, from: try await fetch(url, limit: 24 * block))
        var result = [Picture]()
        for entry in tree.tree {
            guard entry.type == "blob", entry.mode != "120000", let size = entry.size,
                  size > 0, valid(entry.path) else { continue }
            if result.count == 50_000 { return (result, true) }
            result.append(Picture(path: folder.path + "/" + entry.path, bytes: size, title: ""))
        }
        return (result, tree.truncated)
    }

    private func valid(_ path: String) -> Bool {
        let parts = path.components(separatedBy: "/")
        return parts.allSatisfy { !$0.isEmpty && !$0.hasPrefix(".") }
            && ["jpeg", "jpg", "png", "webp"].contains((path as NSString).pathExtension.lowercased())
    }

    private func original(_ photo: Picture, small: Bool) async throws -> Data {
        let limit = (small ? 3 : 40) * block
        guard photo.bytes > 0, photo.bytes <= limit else { throw GalleryError("This image exceeds the download limit.") }
        let safe = CharacterSet.alphanumerics.union(CharacterSet(charactersIn: "/-._~"))
        guard valid(photo.path), let path = photo.path.addingPercentEncoding(withAllowedCharacters: safe),
              let url = URL(string: raw + path) else { throw GalleryError("Invalid image path.") }
        return try await fetch(url, limit: limit)
    }

    func image(_ photo: Picture, small: Bool) async throws -> UIImage {
        if small, let cached = thumbnails.object(forKey: photo.path as NSString) { return cached }
        let data = try await original(photo, small: small)
        try Task.checkCancellation()
        let image = try decode(data, longestSide: small ? 490 : 3000)
        if small {
            thumbnails.setObject(image, forKey: photo.path as NSString,
                                 cost: Int(image.size.width * image.size.height * 4))
        }
        return image
    }

    private func decode(_ data: Data, longestSide: Int) throws -> UIImage {
        let options: [CFString: Any] = [
            kCGImageSourceCreateThumbnailFromImageAlways: true,
            kCGImageSourceCreateThumbnailWithTransform: true,
            kCGImageSourceThumbnailMaxPixelSize: longestSide,
            kCGImageSourceShouldCacheImmediately: true
        ]
        guard let source = CGImageSourceCreateWithData(data as CFData, nil),
              let props = CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [CFString: Any],
              let width = props[kCGImagePropertyPixelWidth] as? Int,
              let height = props[kCGImagePropertyPixelHeight] as? Int,
              width > 0, height > 0, width <= 60_000_000 / height,
              let bitmap = CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary)
        else { throw GalleryError("Could not open the image. Maximum size is 60 megapixels.") }
        return UIImage(cgImage: bitmap)
    }

    func save(_ photo: Picture) async throws {
        let permission = await PHPhotoLibrary.requestAuthorization(for: .addOnly)
        guard permission == .authorized || permission == .limited else {
            throw GalleryError("Allow adding to Photos in Settings, then try again.")
        }
        let data = try await original(photo, small: false)
        let resource: Data
        if photo.path.lowercased().hasSuffix(".webp") {
            guard let png = try decode(data, longestSide: 4096).pngData() else {
                throw GalleryError("Unable to convert this WebP file.")
            }
            resource = png
        } else {
            _ = try decode(data, longestSide: 64)
            resource = data
        }
        try await PHPhotoLibrary.shared().performChanges {
            PHAssetCreationRequest.forAsset().addResource(with: .photo, data: resource, options: nil)
        }
    }
}

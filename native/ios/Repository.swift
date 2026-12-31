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
    var name: String { title.isEmpty ? (path as NSString).lastPathComponent : title }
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

    static func bundled() throws -> Catalog {
        guard let file = Bundle.main.url(forResource: "catalog", withExtension: "json") else {
            throw GalleryError("Каталог отсутствует в сборке.")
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
    private let trees = "https://api.github.com/repos/skrepka56/all-wallpeper/git/trees/"
    private let raw = "https://raw.githubusercontent.com/skrepka56/all-wallpeper/main/"
    private let block = 1024 * 1024
    private let session: URLSession
    private let thumbnails = NSCache<NSString, UIImage>()

    init() {
        let config = URLSessionConfiguration.default
        config.httpMaximumConnectionsPerHost = 4
        config.timeoutIntervalForRequest = 18
        config.timeoutIntervalForResource = 90
        config.httpAdditionalHeaders = ["User-Agent": "All-Wallpeper-iOS/1.2"]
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
        let (file, response) = try await session.download(from: url)
        defer { try? FileManager.default.removeItem(at: file) }
        try Task.checkCancellation()
        guard let http = response as? HTTPURLResponse, http.url?.scheme == "https",
              http.url?.host == url.host else { throw GalleryError("Неизвестный источник.") }
        switch http.statusCode {
        case 200: break
        case 403, 429: throw GalleryError("GitHub временно ограничил запросы. Повторите позже.")
        case 404: throw GalleryError("Файл не найден. Обновите список подборок.")
        default: throw GalleryError("GitHub вернул ошибку \(http.statusCode).")
        }
        let size = try file.resourceValues(forKeys: [.fileSizeKey]).fileSize ?? 0
        guard size > 0, size <= limit else { throw GalleryError("Неподходящий размер файла.") }
        return try Data(contentsOf: file, options: .mappedIfSafe)
    }

    func folders() async throws -> [Folder] {
        let data = try await fetch(URL(string: trees + "main")!, limit: 2 * block)
        let root = try JSONDecoder().decode(Tree.self, from: data)
        let result = root.tree.filter {
            $0.type == "tree" && $0.path.contains("--") && !$0.path.contains("/")
        }.map { Folder(path: $0.path, sha: $0.sha) }
        guard !result.isEmpty else { throw GalleryError("Подборок не найдено.") }
        return result.sorted { $0.path.localizedStandardCompare($1.path) == .orderedAscending }
    }

    func pictures(in folder: Folder) async throws -> ([Picture], Bool) {
        guard [40, 64].contains(folder.sha.count), folder.sha.allSatisfy({ $0.isHexDigit }) else {
            throw GalleryError("Нужно обновить список подборок.")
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
        let limit = (small ? 3 : 32) * block
        guard photo.bytes > 0, photo.bytes <= limit else { throw GalleryError("Файл больше 32 МБ.") }
        let safe = CharacterSet.alphanumerics.union(CharacterSet(charactersIn: "/-._~"))
        guard valid(photo.path), let path = photo.path.addingPercentEncoding(withAllowedCharacters: safe),
              let url = URL(string: raw + path) else { throw GalleryError("Путь недоступен.") }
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
        else { throw GalleryError("Не удалось открыть изображение. Лимит — 60 Мп.") }
        return UIImage(cgImage: bitmap)
    }

    func save(_ photo: Picture) async throws {
        let permission = await PHPhotoLibrary.requestAuthorization(for: .addOnly)
        guard permission == .authorized || permission == .limited else {
            throw GalleryError("Разрешите добавление фото в настройках приложения.")
        }
        let data = try await original(photo, small: false)
        let resource: Data
        if photo.path.lowercased().hasSuffix(".webp") {
            guard let png = try decode(data, longestSide: 4096).pngData() else {
                throw GalleryError("Не удалось преобразовать WebP.")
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

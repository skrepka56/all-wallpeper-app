import SwiftUI

private let accent = Color(red: 0.41, green: 0.78, blue: 0.98)
private let charcoal = Color(red: 0.06, green: 0.08, blue: 0.11)
private let panel = Color(red: 0.10, green: 0.125, blue: 0.155)
private let chip = Color(red: 0.145, green: 0.175, blue: 0.21)

@main
struct AllWallpeper: App {
    var body: some Scene {
        WindowGroup {
            Gallery()
                .preferredColorScheme(.dark)
                .tint(accent)
        }
    }
}

private enum Tab: String, CaseIterable {
    case mine = "Mine", gallery = "Explore", favorites = "Favorites"
    var icon: String {
        switch self {
        case .mine: return "person"
        case .gallery: return "square.grid.2x2.fill"
        case .favorites: return "heart"
        }
    }
}

private enum Filter: String, CaseIterable {
    case all = "Filters", jpeg = "JPEG", png = "PNG", webp = "WebP", light = "Under 1 MB"

    func matches(_ item: Picture) -> Bool {
        switch self {
        case .all: return true
        case .jpeg: return ["jpg", "jpeg"].contains(item.fileType)
        case .png: return item.fileType == "png"
        case .webp: return item.fileType == "webp"
        case .light: return item.bytes < 1024 * 1024
        }
    }
}

private enum Order: String, CaseIterable {
    case catalog = "Default", name = "Name", small = "Smallest", large = "Largest", reverse = "Reverse"
}

private struct Selection: Identifiable {
    let id: Int
    let items: [Picture]
}

private struct Playlist: Identifiable, Codable {
    let id: UUID
    let name: String
    var items: [Picture]
}

private final class SavedLibrary: ObservableObject {
    @Published var favorites = [Picture]() { didSet { save(favorites, key: "favorites") } }
    @Published var history = [Picture]() { didSet { save(history, key: "history") } }
    @Published var playlists = [Playlist]() { didSet { save(playlists, key: "playlists") } }

    init() {
        favorites = Self.read("favorites")
        history = Self.read("history")
        playlists = Self.read("playlists")
    }

    private static func read<T: Decodable>(_ key: String) -> [T] {
        guard let data = UserDefaults.standard.data(forKey: key) else { return [] }
        return (try? JSONDecoder().decode([T].self, from: data)) ?? []
    }
    private func save<T: Encodable>(_ items: [T], key: String) {
        if let data = try? JSONEncoder().encode(items) { UserDefaults.standard.set(data, forKey: key) }
    }
    func liked(_ item: Picture) -> Bool { favorites.contains { $0.id == item.id } }
    func toggle(_ item: Picture) {
        if liked(item) { favorites.removeAll { $0.id == item.id } }
        else { favorites.insert(item, at: 0) }
    }
    func record(_ item: Picture) {
        history = [item] + Array(history.filter { $0.id != item.id }.prefix(99))
    }
}

private struct PlaylistPicker: View {
    @ObservedObject var library: SavedLibrary
    let photo: Picture?
    let choose: (UUID?) -> Void
    @Environment(\.dismiss) private var dismiss
    @State private var creating = false
    @State private var name = ""
    private var trimmed: String { name.trimmingCharacters(in: .whitespacesAndNewlines) }

    private func select(_ group: Playlist) {
        guard let photo else { choose(group.id); dismiss(); return }
        guard let position = library.playlists.firstIndex(where: { $0.id == group.id }) else { return }
        if group.items.contains(where: { $0.id == photo.id }) {
            library.playlists[position].items.removeAll { $0.id == photo.id }
        } else { library.playlists[position].items.append(photo) }
    }
    var body: some View {
        NavigationStack {
            List {
                if library.playlists.isEmpty {
                    Text("Create a playlist, then add wallpapers from the preview.").foregroundColor(.secondary)
                }
                ForEach(library.playlists) { group in
                    Button { select(group) } label: {
                        HStack {
                            Label(group.name, systemImage: "list.bullet").foregroundColor(.white)
                            Spacer()
                            if let photo, group.items.contains(where: { $0.id == photo.id }) {
                                Image(systemName: "checkmark")
                            }
                            Text("\(group.items.count)").foregroundColor(.secondary)
                        }
                    }
                }
                .onDelete { library.playlists.remove(atOffsets: $0) }
                Button("New playlist") { name = ""; creating = true }
            }
            .navigationTitle("Playlists")
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() } } }
            .alert("New playlist", isPresented: $creating) {
                TextField("Playlist name", text: $name)
                Button("Cancel", role: .cancel) {}
                Button("Create") {
                    let group = Playlist(id: UUID(), name: trimmed, items: photo.map { [$0] } ?? [])
                    library.playlists.append(group)
                    if photo == nil { choose(group.id); dismiss() }
                }
                .disabled(trimmed.isEmpty || trimmed.count > 48 || library.playlists.contains { $0.name == trimmed })
            }
        }
    }
}

private struct Gallery: View {
    @StateObject private var library = SavedLibrary()
    @State private var folders = [Folder]()
    @State private var chosen = [Picture]()
    @State private var album: Folder?
    @State private var current = [Picture]()
    @State private var selected: Selection?
    @State private var lastPath = ""
    @State private var tab = Tab.gallery
    @State private var query = ""
    @State private var folderQuery = ""
    @State private var loading = false
    @State private var refreshing = false
    @State private var notice = ""
    @State private var filter = Filter.all
    @State private var order = Order.catalog
    @State private var playlistID: UUID?
    @State private var showPlaylists = false
    @State private var showFolders = false
    @State private var request: Task<Void, Never>?
    @State private var started = false
    @State private var revision = 0
    @FocusState private var focused: Bool
    @Environment(\.horizontalSizeClass) private var sizeClass

    private var playlist: Playlist? { library.playlists.first { $0.id == playlistID } }
    private var title: String { tab == .gallery ? (playlist?.name ?? album?.name ?? "Library") : tab.rawValue }
    private var filtered: [Picture] {
        var source: [Picture]
        switch tab {
        case .gallery: source = playlist?.items ?? current
        case .favorites: source = library.favorites
        case .mine: source = library.history
        }
        var result = source.filter {
            filter.matches($0) && (query.isEmpty || $0.name.localizedCaseInsensitiveContains(query)
                || $0.path.localizedCaseInsensitiveContains(query))
        }
        switch order {
        case .catalog: break
        case .name: result.sort { $0.name.localizedStandardCompare($1.name) == .orderedAscending }
        case .small: result.sort { $0.bytes < $1.bytes }
        case .large: result.sort { $0.bytes > $1.bytes }
        case .reverse: result.reverse()
        }
        return result
    }

    private func change(to next: Tab) {
        focused = false
        query = ""
        tab = next
    }

    private func open(_ folder: Folder?, playlist: UUID? = nil, refreshing: Bool = false) {
        request?.cancel()
        album = folder
        playlistID = playlist
        notice = ""
        if !refreshing { change(to: .gallery) }
        guard let folder else { current = chosen; loading = false; return }
        loading = true
        current = []
        request = Task { @MainActor in
            do {
                let (items, partial) = try await Repository.shared.pictures(in: folder)
                guard !Task.isCancelled else { return }
                current = items
                if partial { notice = "Showing a partial collection." }
            } catch {
                if Task.isCancelled { return }
                notice = error.localizedDescription
            }
            loading = false
        }
    }

    @MainActor
    private func refresh(manual: Bool) async {
        guard !refreshing else { return }
        refreshing = true
        defer { refreshing = false }
        do {
            let fresh = try await Repository.shared.latest(manual: manual)
            guard !Task.isCancelled else { return }
            folders = fresh.folders
            chosen = fresh.chosen
            if manual { revision += 1; notice = "" }
            if let album {
                let updated = folders.first { $0.id == album.id }
                if manual || updated?.sha != album.sha { open(updated, refreshing: true) }
            } else { current = chosen }
        } catch {
            if manual || chosen.isEmpty { notice = error.localizedDescription }
        }
    }

    private func pill(_ text: String, _ icon: String, active: Bool = false) -> some View {
        HStack(spacing: 6) {
            Image(systemName: icon)
            Text(text).lineLimit(1).minimumScaleFactor(0.72)
        }
        .font(.subheadline.weight(.medium))
        .foregroundColor(active ? accent : .white)
        .frame(maxWidth: .infinity, minHeight: 38)
        .background(chip, in: RoundedRectangle(cornerRadius: 11))
        .overlay { RoundedRectangle(cornerRadius: 11).strokeBorder(.white.opacity(0.13)) }
    }

    private var controls: some View {
        HStack(spacing: 7) {
            Menu {
                Picker("Filter", selection: $filter) {
                    ForEach(Filter.allCases, id: \.self) { choice in
                        Text(choice == .all ? "All images" : choice.rawValue).tag(choice)
                    }
                }
            } label: { pill(filter.rawValue, "slider.horizontal.3", active: filter != .all) }
            Button { focused = false; showPlaylists = true } label: {
                pill("Playlists", "list.bullet", active: tab == .gallery && playlist != nil)
            }
            Menu {
                Picker("Sort by", selection: $order) {
                    ForEach(Order.allCases, id: \.self) { choice in Text(choice.rawValue).tag(choice) }
                }
            } label: { pill(order.rawValue, "chevron.down") }
        }
    }

    private var header: some View {
        VStack(spacing: 9) {
            HStack(spacing: 2) {
                Text(title).font(.title.bold()).lineLimit(1)
                Spacer()
                Button { focused = false; folderQuery = ""; showFolders = true } label: {
                    Image(systemName: "folder").frame(width: 44, height: 44)
                }.accessibilityLabel("Collections")
                Button { Task { await refresh(manual: true) } } label: {
                    Image(systemName: "arrow.clockwise").frame(width: 44, height: 44)
                }.disabled(refreshing).accessibilityLabel("Refresh library")
            }.font(.title3).foregroundColor(.white)
            HStack(spacing: 10) {
                Image(systemName: "magnifyingglass")
                TextField("Search by name or path", text: $query)
                    .focused($focused).autocorrectionDisabled()
                    .textInputAutocapitalization(.never)
                if !query.isEmpty {
                    Button { query = "" } label: { Image(systemName: "xmark.circle.fill") }
                        .accessibilityLabel("Clear search")
                }
            }
            .padding(.horizontal, 13).frame(minHeight: 42)
            .background(chip.opacity(0.78), in: RoundedRectangle(cornerRadius: 12))
            .overlay { RoundedRectangle(cornerRadius: 12).strokeBorder(.white.opacity(0.16)) }
            controls
        }
        .padding(.horizontal, 13).padding(.top, 4).padding(.bottom, 13)
    }

    private var tabs: some View {
        HStack(spacing: 0) {
            ForEach(Tab.allCases, id: \.self) { item in
                Button {
                    if item == .gallery { open(nil) } else { change(to: item) }
                } label: {
                    VStack(spacing: 4) {
                        Image(systemName: item.icon).font(.title3)
                        Text(item.rawValue).font(.caption.weight(.medium))
                    }
                    .frame(maxWidth: .infinity, minHeight: 54)
                    .foregroundColor(item == tab ? accent : .white)
                    .background(item == tab ? accent.opacity(0.17) : Color.clear, in: RoundedRectangle(cornerRadius: 19))
                    .contentShape(Rectangle())
                }
            }
        }
        .padding(.horizontal, 10).padding(.vertical, 5)
        .background(panel)
    }

    private var browser: some View {
        NavigationStack {
            List {
                Button("Library") { open(nil); showFolders = false }
                ForEach(folders.filter { folderQuery.isEmpty || $0.path.localizedCaseInsensitiveContains(folderQuery) }) { folder in
                    Button { open(folder); showFolders = false } label: {
                        HStack {
                            Text(folder.name).foregroundColor(.white)
                            Spacer()
                            if folder.id == album?.id { Image(systemName: "checkmark") }
                        }
                        .contentShape(Rectangle())
                    }
                }
            }
            .navigationTitle("Collections")
            .searchable(text: $folderQuery)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Close") { showFolders = false } } }
            .refreshable { await refresh(manual: true) }
        }
    }

    private func tile(_ item: Picture, show: @escaping () -> Void) -> some View {
        let liked = library.liked(item)
        return ZStack(alignment: .topTrailing) {
            Button(action: show) {
                chip.aspectRatio(1.58, contentMode: .fit)
                    .overlay { Artwork(photo: item, small: true) }
                    .overlay(alignment: .bottomLeading) {
                        LinearGradient(colors: [.clear, .black.opacity(0.84)], startPoint: .top, endPoint: .bottom)
                            .frame(height: 52)
                            .overlay(alignment: .bottomLeading) {
                                Text(item.name).lineLimit(1).font(.footnote.bold()).foregroundColor(.white)
                                    .padding(.horizontal, 10).padding(.bottom, 8)
                            }
                    }
            }.accessibilityLabel(item.name)
            Button { library.toggle(item) } label: {
                Image(systemName: liked ? "star.fill" : "star")
                    .font(.body.weight(.semibold)).foregroundColor(liked ? accent : .white)
                    .shadow(color: .black, radius: 3)
                    .frame(width: 42, height: 42)
                    .background(LinearGradient(colors: [.black.opacity(0.52), .clear], startPoint: .topTrailing, endPoint: .bottomLeading))
            }.accessibilityLabel(liked ? "Remove from favorites" : "Add to favorites")
        }
        .clipShape(RoundedRectangle(cornerRadius: 12))
        .overlay {
            RoundedRectangle(cornerRadius: 12).strokeBorder(item.id == lastPath ? accent : .white.opacity(0.12),
                                                           lineWidth: item.id == lastPath ? 3 : 1)
                .allowsHitTesting(false)
        }
    }

    private var emptyMessage: String {
        if tab == .favorites && library.favorites.isEmpty { return "Tap the star on a wallpaper to add a favorite." }
        if tab == .mine && library.history.isEmpty { return "Wallpapers you save to Photos will appear here." }
        if tab == .gallery && playlist?.items.isEmpty == true { return "Use Playlists in the preview to add wallpapers." }
        return "No matches. Try a different filter or collection."
    }

    private func grid(_ photos: [Picture]) -> some View {
        ScrollView {
            LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 8), count: sizeClass == .regular ? 4 : 2), spacing: 8) {
                ForEach(photos.indices, id: \.self) { index in
                    let item = photos[index]
                    tile(item) {
                        focused = false
                        lastPath = item.path
                        selected = Selection(id: index, items: photos)
                    }
                    .id(item.path)
                }
            }.padding(.horizontal, 10).padding(.bottom, 10)
        }
        .scrollDismissesKeyboard(.immediately)
        .refreshable { await refresh(manual: true) }
        .overlay {
            if photos.isEmpty {
                if loading && tab == .gallery { ProgressView() }
                else { Text(emptyMessage).foregroundColor(.secondary).multilineTextAlignment(.center).padding(30) }
            }
        }
    }

    var body: some View {
        VStack(spacing: 0) {
            header
            if !notice.isEmpty && tab == .gallery {
                HStack {
                    Text(notice).font(.footnote)
                    Spacer()
                    Button("Dismiss") { notice = "" }
                }.padding(.horizontal).padding(.vertical, 6)
            }
            grid(filtered).id(tab.rawValue + (album?.path ?? "") + String(revision))
            tabs
        }
        .background(LinearGradient(colors: [panel, charcoal], startPoint: .top, endPoint: .bottom).ignoresSafeArea())
        .task {
            guard !started else { return }
            started = true
            if let seed = try? Catalog.bundled() {
                chosen = seed.chosen
                current = seed.chosen
                folders = seed.folders
                library.favorites = library.favorites.map { favorite in
                    seed.chosen.first(where: { $0.id == favorite.id }) ?? favorite
                }
            }
            await refresh(manual: false)
        }
        .sheet(isPresented: $showFolders) { browser }
        .sheet(isPresented: $showPlaylists) {
            PlaylistPicker(library: library, photo: nil) { open(nil, playlist: $0) }
        }
        .fullScreenCover(item: $selected) { selection in
            Viewer(items: selection.items, start: selection.id, library: library, lastPath: $lastPath)
                .preferredColorScheme(.dark)
        }
    }
}

private struct Artwork: View {
    let photo: Picture
    let small: Bool
    var fill = true
    @State private var picture: UIImage?
    @State private var failure = ""
    @State private var attempt = 0

    var body: some View {
        GeometryReader { area in
            ZStack {
                charcoal
                if let picture {
                    Image(uiImage: picture).resizable()
                        .aspectRatio(contentMode: fill ? .fill : .fit)
                        .frame(width: area.size.width, height: area.size.height)
                } else if !failure.isEmpty {
                    if small {
                        Image(systemName: "photo").foregroundColor(.secondary)
                    } else {
                        VStack(spacing: 16) {
                            Text(failure).multilineTextAlignment(.center)
                            Button("Try again") { attempt += 1 }.foregroundColor(accent)
                        }.padding()
                    }
                } else { ProgressView() }
            }
            .frame(width: area.size.width, height: area.size.height)
            .clipped()
        }
        .task(id: photo.path + "#\(attempt)") {
            picture = nil
            failure = ""
            do {
                let result = try await Repository.shared.image(photo, small: small)
                if !Task.isCancelled { picture = result }
            } catch {
                if !Task.isCancelled { failure = error.localizedDescription }
            }
        }
    }
}

private struct Viewer: View {
    let items: [Picture]
    @State private var index: Int
    @ObservedObject var library: SavedLibrary
    @Binding var lastPath: String
    @Environment(\.dismiss) private var dismiss
    @State private var saving = false
    @State private var fill = true
    @State private var message = ""
    @State private var showAlert = false
    @State private var saved = false
    @State private var showPlaylists = false
    @State private var stripVisible = false
    @State private var trialEnds: Date?

    init(items: [Picture], start: Int, library: SavedLibrary, lastPath: Binding<String>) {
        self.items = items
        _index = State(initialValue: start)
        self.library = library
        _lastPath = lastPath
    }

    private var photo: Picture { items[index] }
    private var liked: Bool { library.liked(photo) }

    private func export() {
        let selection = photo
        saving = true
        Task { @MainActor in
            do {
                try await Repository.shared.save(selection)
                library.record(selection)
                saved = true
                message = "Open Settings → Wallpaper → Add New Wallpaper → Photos. Choose the saved picture and adjust its position."
            } catch {
                saved = false
                message = error.localizedDescription
            }
            saving = false
            showAlert = true
        }
    }

    private func go(to position: Int) {
        guard items.indices.contains(position), !saving, trialEnds == nil else { return }
        index = position
        lastPath = items[position].path
    }

    private var filmstrip: some View {
        ScrollViewReader { proxy in
            ScrollView(.horizontal, showsIndicators: false) {
                LazyHStack(spacing: 6) {
                    ForEach(items.indices, id: \.self) { position in
                        Button { go(to: position) } label: {
                            Artwork(photo: items[position], small: true)
                                .frame(width: 74, height: 50)
                                .clipShape(RoundedRectangle(cornerRadius: 8))
                                .overlay {
                                    if position == index {
                                        RoundedRectangle(cornerRadius: 8).strokeBorder(accent, lineWidth: 2)
                                    }
                                }
                        }
                        .accessibilityLabel(items[position].name)
                        .id(position)
                    }
                }
            }
            .frame(height: 50)
            .onAppear { proxy.scrollTo(index, anchor: .center) }
            .onChange(of: index) { target in
                withAnimation { proxy.scrollTo(target, anchor: .center) }
            }
        }
    }

    private var navigation: some View {
        HStack(spacing: 0) {
            Button { dismiss() } label: {
                Image(systemName: "arrow.left").frame(width: 48, height: 48)
            }.accessibilityLabel("Back")
            Spacer()
            Button { library.toggle(photo) } label: {
                Image(systemName: liked ? "heart.fill" : "heart")
                    .foregroundColor(liked ? accent : .white)
                    .frame(width: 48, height: 48)
            }.accessibilityLabel(liked ? "Remove from favorites" : "Add to favorites")
            Menu {
                Button { showPlaylists = true } label: { Label("Playlists", systemImage: "list.bullet") }
                Button { stripVisible.toggle() } label: {
                    Label(stripVisible ? "Hide filmstrip" : "Show filmstrip", systemImage: "film")
                }
            } label: {
                Image(systemName: "ellipsis").rotationEffect(.degrees(90)).frame(width: 48, height: 48)
            }.accessibilityLabel("Wallpaper options")
        }
        .font(.title2).padding(.horizontal, 4)
        .background(LinearGradient(colors: [.black.opacity(0.56), .clear], startPoint: .top, endPoint: .bottom))
    }

    private var properties: some View {
        VStack(spacing: 2) {
            Button { fill.toggle() } label: {
                HStack {
                    Label("Preview", systemImage: "rectangle.inset.filled")
                    Spacer()
                    Text(fill ? "Fill screen" : "Fit image")
                    Image(systemName: "arrow.left.arrow.right").foregroundColor(.secondary)
                }
                .padding(.horizontal, 13).frame(minHeight: 44).background(chip)
            }
            Button { showPlaylists = true } label: {
                HStack {
                    Label("Playlists", systemImage: "list.bullet")
                    Spacer()
                    Text("Add or remove")
                    Image(systemName: "chevron.right").foregroundColor(.secondary)
                }
                .padding(.horizontal, 13).frame(minHeight: 44).background(chip)
            }
            HStack {
                Label("File", systemImage: "photo")
                Spacer()
                Text("\(photo.fileType.uppercased())  ·  \(photo.fileSize)").foregroundColor(.secondary)
            }
            .padding(.horizontal, 13).frame(minHeight: 44).background(chip)
        }
        .font(.subheadline).clipShape(RoundedRectangle(cornerRadius: 13))
    }

    private var actions: some View {
        VStack(spacing: 10) {
            HStack {
                Text(photo.name).font(.title2.bold()).lineLimit(1)
                Spacer()
                Button { stripVisible.toggle() } label: {
                    Text("\(index + 1) / \(items.count)").font(.footnote).monospacedDigit()
                        .foregroundColor(.secondary).frame(minHeight: 38)
                }.accessibilityLabel("Toggle filmstrip")
            }
            if stripVisible { filmstrip }
            properties
            Button(action: export) {
                Text(saving ? "Saving…" : "Save to Photos")
                    .font(.headline).foregroundColor(charcoal)
                    .frame(maxWidth: .infinity, minHeight: 49)
                    .background(accent, in: RoundedRectangle(cornerRadius: 12))
            }
            Button { trialEnds = Date().addingTimeInterval(60) } label: {
                Text("Try for a minute").fontWeight(.semibold)
                    .frame(maxWidth: .infinity, minHeight: 47)
                    .background(chip, in: RoundedRectangle(cornerRadius: 12))
                    .overlay { RoundedRectangle(cornerRadius: 12).strokeBorder(.white.opacity(0.23)) }
            }
        }
        .padding(.horizontal, 15).padding(.bottom, 10)
    }

    private func trial(until end: Date) -> some View {
        VStack(spacing: 8) {
            TimelineView(.periodic(from: .now, by: 1)) { context in
                Text(context.date, format: .dateTime.hour().minute())
                    .font(.system(size: 66, weight: .medium, design: .rounded))
                Text(context.date, format: .dateTime.weekday(.wide).month(.abbreviated).day())
                    .font(.title3.weight(.medium))
            }.shadow(radius: 5)
            Spacer()
            Button { trialEnds = nil } label: {
                HStack {
                    Text("End preview")
                    Text(end, style: .timer).monospacedDigit()
                }
                .padding(.horizontal, 18).frame(minHeight: 48).background(charcoal.opacity(0.88), in: Capsule())
            }
        }
        .padding(.top, 55).padding(.bottom, 28)
        .task {
            try? await Task.sleep(nanoseconds: 60_000_000_000)
            if !Task.isCancelled { trialEnds = nil }
        }
    }

    private var picture: some View {
        Artwork(photo: photo, small: false, fill: fill)
            .id(photo.id)
            .ignoresSafeArea()
            .contentShape(Rectangle())
            .gesture(DragGesture(minimumDistance: 25).onEnded { value in
                if abs(value.translation.width) > abs(value.translation.height) {
                    go(to: index + (value.translation.width < 0 ? 1 : -1))
                }
            })
    }

    var body: some View {
        GeometryReader { area in
            ZStack {
                picture
                if let end = trialEnds { trial(until: end) }
                else {
                    VStack(spacing: 0) {
                        navigation
                        Spacer(minLength: 10)
                        VStack(spacing: 4) {
                            Capsule().fill(.white.opacity(0.27)).frame(width: 46, height: 4).padding(.top, 9)
                            if area.size.height < (stripVisible ? 560 : 500) {
                                ScrollView { actions }.frame(height: max(130, area.size.height * 0.52))
                            } else { actions }
                        }
                        .frame(maxWidth: 600)
                        .background(panel, in: RoundedRectangle(cornerRadius: 24))
                        .background(panel.padding(.top, 25).ignoresSafeArea(edges: .bottom))
                    }
                }
            }
        }
        .disabled(saving)
        .foregroundColor(.white)
        .background(charcoal.ignoresSafeArea())
        .sheet(isPresented: $showPlaylists) {
            PlaylistPicker(library: library, photo: photo) { _ in }
        }
        .alert(saved ? "Saved to Photos" : "Could not save", isPresented: $showAlert) {
            Button("OK", role: .cancel) {}
        } message: { Text(message) }
    }
}

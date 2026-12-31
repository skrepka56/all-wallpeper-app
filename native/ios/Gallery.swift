import SwiftUI

private let accent = Color(red: 1, green: 0.4, blue: 0)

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
    case gallery = "Обои", folders = "Подборки", favorites = "Избранное"
    var icon: String {
        switch self {
        case .gallery: return "square.grid.2x2"
        case .folders: return "folder"
        case .favorites: return "heart"
        }
    }
}

private struct Selection: Identifiable {
    let id: Int
    let items: [Picture]
}

private struct Gallery: View {
    @State private var folders = [Folder]()
    @State private var chosen = [Picture]()
    @State private var album: Folder?
    @State private var current = [Picture]()
    @State private var favorites = [Picture]()
    @State private var selected: Selection?
    @State private var lastPath = ""
    @State private var tab = Tab.gallery
    @State private var searching = false
    @State private var query = ""
    @State private var loading = false
    @State private var notice = ""
    @State private var reverse = false
    @State private var request: Task<Void, Never>?
    @FocusState private var focused: Bool

    private var title: String {
        tab == .gallery ? (album?.name ?? "Все обои") : tab.rawValue
    }
    private var filtered: [Picture] {
        var result = tab == .favorites ? favorites : current
        if !query.isEmpty {
            result = result.filter { $0.name.localizedCaseInsensitiveContains(query)
                || $0.path.localizedCaseInsensitiveContains(query) }
        }
        if reverse { result.reverse() }
        return result
    }

    private func change(to next: Tab) {
        query = ""
        searching = false
        tab = next
    }

    private func open(_ folder: Folder?) {
        request?.cancel()
        album = folder
        notice = ""
        lastPath = ""
        reverse = false
        change(to: .gallery)
        guard let folder else { current = chosen; loading = false; return }
        loading = true
        current = []
        request = Task { @MainActor in
            do {
                let (items, partial) = try await Repository.shared.pictures(in: folder)
                guard !Task.isCancelled else { return }
                current = items
                if partial { notice = "Показана часть подборки." }
            } catch {
                if Task.isCancelled { return }
                notice = error.localizedDescription
            }
            loading = false
        }
    }

    private var header: some View {
        HStack(spacing: 4) {
            if searching {
                Image(systemName: "magnifyingglass")
                TextField("Поиск", text: $query)
                    .focused($focused).autocorrectionDisabled()
                    .textInputAutocapitalization(.never)
                    .onAppear { focused = true }
                Button("Готово") { query = ""; searching = false }
            } else {
                Button { change(to: .folders) } label: {
                    HStack {
                        Text(title).font(.title2.bold()).lineLimit(1)
                        if tab == .gallery { Image(systemName: "chevron.down").font(.subheadline) }
                    }
                }
                Spacer()
                Button { searching = true } label: {
                    Image(systemName: "magnifyingglass").frame(width: 44, height: 44)
                }.accessibilityLabel("Поиск")
                if tab != .folders {
                    Menu {
                        Button(reverse ? "Исходный порядок" : "Обратный порядок") { reverse.toggle() }
                        if tab == .gallery {
                            Button("Обновить") { open(album) }
                        }
                    } label: {
                        Image(systemName: "slider.horizontal.3").frame(width: 44, height: 44)
                    }.accessibilityLabel("Порядок и обновление")
                }
            }
        }
        .font(.title3).foregroundColor(.white)
        .padding(.leading, 16).padding(.trailing, 10).frame(minHeight: 56)
    }

    private var tabs: some View {
        HStack(spacing: 0) {
            ForEach(Tab.allCases, id: \.self) { item in
                Button { change(to: item) } label: {
                    VStack(spacing: 4) {
                        Image(systemName: item.icon).font(.title3)
                        Text(item.rawValue).font(.caption)
                    }
                    .frame(maxWidth: .infinity, minHeight: 56)
                    .foregroundColor(item == tab ? accent : .white)
                    .contentShape(Rectangle())
                }
            }
        }
    }

    private var browser: some View {
        List {
            Button("Все обои") { open(nil) }
            ForEach(folders.filter { query.isEmpty || $0.path.localizedCaseInsensitiveContains(query) }) { folder in
                Button { open(folder) } label: {
                    HStack {
                        Text(folder.name).foregroundColor(.white)
                        Spacer()
                        if folder.id == album?.id { Image(systemName: "checkmark") }
                    }
                    .contentShape(Rectangle())
                }
            }
        }
        .listStyle(.plain)
        .refreshable {
            do { folders = try await Repository.shared.folders() }
            catch { notice = error.localizedDescription }
        }
    }

    private func grid(_ photos: [Picture]) -> some View {
        ScrollView {
            LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 2), count: 3), spacing: 2) {
                ForEach(photos.indices, id: \.self) { index in
                    let item = photos[index]
                    Button {
                        lastPath = item.path
                        selected = Selection(id: index, items: photos)
                    } label: {
                        Color.black.aspectRatio(0.79, contentMode: .fit)
                            .overlay { Artwork(photo: item, small: true) }
                            .overlay { if item.path == lastPath { Rectangle().strokeBorder(accent, lineWidth: 2) } }
                    }
                    .accessibilityLabel(item.name)
                }
            }
        }
        .scrollDismissesKeyboard(.immediately)
        .overlay {
            if photos.isEmpty {
                if loading && tab == .gallery { ProgressView() }
                else if tab == .favorites && query.isEmpty {
                    Text("Нажмите на сердце в просмотре, чтобы сохранить обои здесь.")
                        .multilineTextAlignment(.center).padding(30)
                } else { Text("Ничего не найдено").foregroundColor(.secondary) }
            }
        }
    }

    var body: some View {
        VStack(spacing: 0) {
            header
            if !notice.isEmpty && tab != .favorites {
                HStack {
                    Text(notice).font(.footnote)
                    Spacer()
                    Button("Закрыть") { notice = "" }
                }.padding(.horizontal).padding(.vertical, 6)
            }
            if tab == .folders { browser }
            else { grid(filtered).id(tab.rawValue + (album?.path ?? "")) }
            tabs
        }
        .background(Color.black.ignoresSafeArea())
        .task {
            do {
                let seed = try Catalog.bundled()
                chosen = seed.chosen
                current = seed.chosen
                folders = seed.folders
                if let data = UserDefaults.standard.data(forKey: "favorites"),
                   let stored = try? JSONDecoder().decode([Picture].self, from: data) {
                    favorites = stored
                }
                if let fresh = try? await Repository.shared.folders() { folders = fresh }
            } catch { notice = error.localizedDescription }
        }
        .fullScreenCover(item: $selected) { selection in
            Viewer(items: selection.items, start: selection.id, favorites: $favorites, lastPath: $lastPath)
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
                Color(white: 0.08)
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
                            Button("Ещё раз") { attempt += 1 }.foregroundColor(accent)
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
    @Binding var favorites: [Picture]
    @Binding var lastPath: String
    @Environment(\.dismiss) private var dismiss
    @State private var saving = false
    @State private var fill = true
    @State private var message = ""
    @State private var showAlert = false
    @State private var saved = false

    init(items: [Picture], start: Int, favorites: Binding<[Picture]>, lastPath: Binding<String>) {
        self.items = items
        _index = State(initialValue: start)
        _favorites = favorites
        _lastPath = lastPath
    }

    private var photo: Picture { items[index] }
    private var liked: Bool { favorites.contains { $0.id == photo.id } }

    private func toggle() {
        if liked { favorites.removeAll { $0.id == photo.id } }
        else { favorites.insert(photo, at: 0) }
        if let data = try? JSONEncoder().encode(favorites) {
            UserDefaults.standard.set(data, forKey: "favorites")
        }
    }

    private func export() {
        let selection = photo
        saving = true
        Task { @MainActor in
            do {
                try await Repository.shared.save(selection)
                saved = true
                message = "Чтобы установить обои, откройте «Настройки» → «Обои» → «Добавить новые обои» → «Фото» и выберите сохранённое изображение."
            } catch {
                saved = false
                message = error.localizedDescription
            }
            saving = false
            showAlert = true
        }
    }

    private func go(to position: Int) {
        guard items.indices.contains(position), !saving else { return }
        index = position
        lastPath = items[position].path
    }

    private var filmstrip: some View {
        ScrollViewReader { proxy in
            ScrollView(.horizontal, showsIndicators: false) {
                LazyHStack(spacing: 3) {
                    ForEach(items.indices, id: \.self) { position in
                        Button { go(to: position) } label: {
                            Artwork(photo: items[position], small: true)
                                .frame(width: 55, height: 58)
                                .overlay {
                                    if position == index { Rectangle().strokeBorder(accent, lineWidth: 2) }
                                }
                        }
                        .accessibilityLabel(items[position].name)
                        .id(position)
                    }
                }
            }
            .frame(height: 58)
            .onAppear { proxy.scrollTo(index, anchor: .center) }
            .onChange(of: index) { target in
                withAnimation { proxy.scrollTo(target, anchor: .center) }
            }
        }
    }

    var body: some View {
        VStack(spacing: 10) {
            Artwork(photo: photo, small: false, fill: fill)
                .id(photo.id)
                .contentShape(Rectangle())
                .gesture(DragGesture(minimumDistance: 25).onEnded { value in
                    if abs(value.translation.width) > abs(value.translation.height) {
                        go(to: index + (value.translation.width < 0 ? 1 : -1))
                    }
                })
                .overlay(alignment: .top) {
                    HStack {
                        Button { dismiss() } label: {
                            Image(systemName: "arrow.left").frame(width: 48, height: 48)
                        }.accessibilityLabel("Назад")
                        Spacer()
                        Button(action: toggle) {
                            Image(systemName: liked ? "heart.fill" : "heart")
                                .foregroundColor(liked ? accent : .white)
                                .frame(width: 48, height: 48)
                        }.accessibilityLabel(liked ? "Убрать из избранного" : "В избранное")
                    }
                    .font(.title2).padding(6)
                    .background(LinearGradient(colors: [.black.opacity(0.65), .clear],
                                               startPoint: .top, endPoint: .bottom))
                }
            filmstrip
            HStack {
                Text("\(index + 1) / \(items.count)").monospacedDigit().minimumScaleFactor(0.6)
                Spacer()
                Button { fill.toggle() } label: {
                    Image(systemName: fill ? "arrow.down.right.and.arrow.up.left" : "arrow.up.left.and.arrow.down.right")
                        .frame(width: 44, height: 44)
                }.accessibilityLabel(fill ? "Показать целиком" : "Заполнить экран")
                Spacer()
                Button(action: export) {
                    Text(saving ? "Сохранение…" : "Сохранить")
                        .fontWeight(.semibold).foregroundColor(.black)
                        .padding(.horizontal, 16).frame(minHeight: 44)
                        .background(accent, in: RoundedRectangle(cornerRadius: 6))
                }
            }.padding(.horizontal, 16).padding(.bottom, 6)
        }
        .disabled(saving)
        .foregroundColor(.white)
        .background(Color.black.ignoresSafeArea())
        .alert(saved ? "Сохранено в «Фото»" : "Не удалось сохранить", isPresented: $showAlert) {
            Button("Понятно", role: .cancel) {}
        } message: { Text(message) }
    }
}

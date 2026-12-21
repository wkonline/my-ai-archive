import Foundation
import SwiftUI
import UniformTypeIdentifiers

struct ProjectContract: Identifiable, Equatable {
    let id: Int
    let number: String
    let customer: String

    init?(dict: [String: Any]) {
        guard let id = intValue(dict["id"]) else { return nil }
        self.id = id
        number = dict["contract_number"] as? String ?? ""
        customer = dict["customer_name"] as? String ?? ""
    }

    var displayTitle: String {
        customer.isEmpty ? number : "\(number) · \(customer)"
    }
}

struct ProjectFolder: Identifiable, Equatable {
    let id: Int
    let name: String
    let relativePath: String
    let parentPath: String
    let isSystem: Bool
    let fileCount: Int

    init?(dict: [String: Any]) {
        guard let id = intValue(dict["id"]) else { return nil }
        self.id = id
        name = dict["name"] as? String ?? "未命名"
        relativePath = dict["relative_path"] as? String ?? ""
        parentPath = dict["parent_path"] as? String ?? ""
        isSystem = dict["is_system"] as? Bool ?? false
        fileCount = intValue(dict["file_count"]) ?? 0
    }
}

struct ProjectDocument: Identifiable, Equatable {
    let id: Int
    let filename: String
    let size: Int64
    let mtime: String
    let missing: Bool
    let folderPath: String

    init?(dict: [String: Any]) {
        guard let id = intValue(dict["id"]) else { return nil }
        self.id = id
        filename = dict["filename"] as? String ?? "未命名文件"
        size = int64Value(dict["size"]) ?? 0
        mtime = dict["mtime"] as? String ?? ""
        missing = dict["missing"] as? Bool ?? false
        folderPath = dict["folder_path"] as? String ?? ""
    }
}

private func intValue(_ value: Any?) -> Int? {
    if let value = value as? Int { return value }
    if let value = value as? NSNumber { return value.intValue }
    if let value = value as? String { return Int(value) }
    return nil
}

private func int64Value(_ value: Any?) -> Int64? {
    if let value = value as? Int64 { return value }
    if let value = value as? NSNumber { return value.int64Value }
    if let value = value as? String { return Int64(value) }
    return nil
}

private struct ShareFile: Identifiable {
    let id = UUID()
    let url: URL
}

enum ProjectDeleteTarget: Identifiable {
    case folder(ProjectFolder)
    case document(ProjectDocument)

    var id: String {
        switch self {
        case let .folder(folder): return "folder-\(folder.id)"
        case let .document(document): return "document-\(document.id)"
        }
    }

    var title: String {
        switch self {
        case let .folder(folder): return "删除文件夹「\(folder.name)」？"
        case let .document(document): return "删除文件「\(document.filename)」？"
        }
    }

    var message: String {
        switch self {
        case .folder: return "文件夹必须为空才能删除，删除后不可恢复。"
        case .document: return "文件会从共享目录中删除，删除后不可恢复。"
        }
    }
}

@MainActor
final class ProjectFilesStore: ObservableObject {
    @Published var contracts: [ProjectContract] = []
    @Published var selectedContract: ProjectContract?
    @Published var root: ProjectFolder?
    @Published var stack: [ProjectFolder] = []
    @Published var folders: [ProjectFolder] = []
    @Published var documents: [ProjectDocument] = []
    @Published var isLoading = false
    @Published var errorMessage: String?

    private var didLoad = false

    var currentFolder: ProjectFolder? { stack.last }

    func loadInitial() async {
        guard !didLoad else { return }
        didLoad = true
        isLoading = true
        do {
            contracts = try await APIClient.shared.projectContracts()
            if let first = contracts.first {
                await select(first)
            }
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    func select(_ contract: ProjectContract) async {
        selectedContract = contract
        root = nil
        stack = []
        folders = []
        documents = []
        await loadContract(contract)
    }

    func reload() async {
        if contracts.isEmpty {
            didLoad = false
            await loadInitial()
            return
        }
        guard let contract = selectedContract else { return }
        await loadContract(contract)
    }

    func open(_ folder: ProjectFolder) async {
        stack.append(folder)
        await loadFolder(folder.relativePath)
    }

    func go(to index: Int) async {
        guard stack.indices.contains(index) else { return }
        stack = Array(stack.prefix(index + 1))
        if let folder = stack.last {
            await loadFolder(folder.relativePath)
        }
    }

    func createFolder(name: String) async {
        let name = name.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !name.isEmpty, let contract = selectedContract, let folder = currentFolder else { return }
        isLoading = true
        do {
            _ = try await APIClient.shared.createProjectFolder(
                contractID: contract.id,
                parent: folder.relativePath,
                name: name
            )
            await loadFolder(folder.relativePath)
        } catch {
            errorMessage = error.localizedDescription
            isLoading = false
        }
    }

    func upload(_ urls: [URL]) async {
        guard let contract = selectedContract, let folder = currentFolder, !urls.isEmpty else { return }
        isLoading = true
        do {
            for url in urls {
                let access = url.startAccessingSecurityScopedResource()
                defer {
                    if access { url.stopAccessingSecurityScopedResource() }
                }
                let data = try Data(contentsOf: url)
                let name = url.lastPathComponent
                let mime = UTType(filenameExtension: url.pathExtension)?.preferredMIMEType
                    ?? "application/octet-stream"
                _ = try await APIClient.shared.uploadProjectFile(
                    contractID: contract.id,
                    folder: folder.relativePath,
                    data: data,
                    fileName: name,
                    mime: mime
                )
            }
            await loadFolder(folder.relativePath)
        } catch {
            errorMessage = error.localizedDescription
            isLoading = false
        }
    }

    func delete(_ target: ProjectDeleteTarget) async {
        guard let folder = currentFolder else { return }
        isLoading = true
        do {
            switch target {
            case let .folder(item):
                try await APIClient.shared.deleteProjectFolder(id: item.id)
            case let .document(item):
                try await APIClient.shared.deleteProjectDocument(id: item.id)
            }
            await loadFolder(folder.relativePath)
        } catch {
            errorMessage = error.localizedDescription
            isLoading = false
        }
    }

    func download(_ document: ProjectDocument) async -> URL? {
        do {
            let data = try await APIClient.shared.downloadProjectDocument(id: document.id)
            return try FileExport.write(data, filename: document.filename)
        } catch {
            errorMessage = error.localizedDescription
            return nil
        }
    }

    private func loadContract(_ contract: ProjectContract) async {
        isLoading = true
        errorMessage = nil
        do {
            var rootFolder = try await APIClient.shared.projectRoot(contractID: contract.id)
            if rootFolder == nil {
                try await APIClient.shared.scanProjectFiles(contractID: contract.id)
                rootFolder = try await APIClient.shared.projectRoot(contractID: contract.id)
            }
            guard let rootFolder else {
                root = nil
                stack = []
                folders = []
                documents = []
                isLoading = false
                return
            }
            root = rootFolder
            stack = [rootFolder]
            await loadFolder(rootFolder.relativePath)
        } catch {
            errorMessage = error.localizedDescription
            isLoading = false
        }
    }

    private func loadFolder(_ path: String) async {
        guard let contract = selectedContract else { return }
        isLoading = true
        errorMessage = nil
        do {
            folders = try await APIClient.shared.projectFolders(
                contractID: contract.id,
                folder: path
            )
            documents = try await APIClient.shared.projectDocuments(
                contractID: contract.id,
                folder: path
            )
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }
}

struct ProjectFilesView: View {
    @EnvironmentObject private var auth: AuthStore
    @StateObject private var store = ProjectFilesStore()

    @State private var showFolderAlert = false
    @State private var folderName = ""
    @State private var showImporter = false
    @State private var shareFile: ShareFile?
    @State private var deleteTarget: ProjectDeleteTarget?

    private var canUpload: Bool { auth.can("project_file_upload") }
    private var canDelete: Bool { auth.can("project_file_delete") }
    private var canDownload: Bool { auth.can("project_file_download") }

    var body: some View {
        ScrollView {
            LazyVStack(spacing: 12) {
                contractCard

                if store.isLoading && store.folders.isEmpty && store.documents.isEmpty {
                    ProgressView("加载项目资料…")
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 60)
                } else if store.root == nil {
                    EmptyStateView(
                        icon: "folder.badge.questionmark",
                        title: "暂无项目资料",
                        message: "当前合同还没有生产计划或共享目录"
                    )
                } else {
                    breadcrumb
                    actionCard

                    if !store.folders.isEmpty {
                        folderSection
                    }
                    if !store.documents.isEmpty {
                        documentSection
                    }
                    if store.folders.isEmpty && store.documents.isEmpty {
                        EmptyStateView(
                            icon: "folder",
                            title: "当前文件夹为空",
                            message: "可以上传文件或新建文件夹"
                        )
                    }
                }
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 12)
        }
        .background(PageBackground().ignoresSafeArea())
        .centeredNavTitle("项目资料")
        .refreshable {
            await store.reload()
        }
        .task {
            await store.loadInitial()
        }
        .fileImporter(
            isPresented: $showImporter,
            allowedContentTypes: [.data],
            allowsMultipleSelection: true
        ) { result in
            switch result {
            case let .success(urls):
                Task { await store.upload(urls) }
            case let .failure(error):
                store.errorMessage = error.localizedDescription
            }
        }
        .sheet(item: $shareFile) { file in
            ShareSheet(items: [file.url])
        }
        .alert("新建文件夹", isPresented: $showFolderAlert) {
            TextField("文件夹名称", text: $folderName)
            Button("创建") {
                let name = folderName
                folderName = ""
                Task { await store.createFolder(name: name) }
            }
            Button("取消", role: .cancel) {}
        }
        .alert("操作失败", isPresented: Binding(
            get: { store.errorMessage != nil },
            set: { if !$0 { store.errorMessage = nil } }
        )) {
            Button("重试") {
                Task { await store.reload() }
            }
            Button("好", role: .cancel) {}
        } message: {
            Text(store.errorMessage ?? "")
        }
        .confirmationDialog(
            deleteTarget?.title ?? "确认删除",
            isPresented: Binding(
                get: { deleteTarget != nil },
                set: { if !$0 { deleteTarget = nil } }
            ),
            titleVisibility: .visible
        ) {
            Button("删除", role: .destructive) {
                if let target = deleteTarget {
                    deleteTarget = nil
                    Task { await store.delete(target) }
                }
            }
            Button("取消", role: .cancel) { deleteTarget = nil }
        } message: {
            Text(deleteTarget?.message ?? "")
        }
    }

    private var contractCard: some View {
        SectionCard("合同", icon: "doc.text") {
            if store.contracts.isEmpty {
                Text("暂无可查看项目资料的合同")
                    .font(.subheadline)
                    .foregroundColor(.secondary)
            } else {
                Menu {
                    ForEach(store.contracts) { contract in
                        Button {
                            Task { await store.select(contract) }
                        } label: {
                            if contract.id == store.selectedContract?.id {
                                Label(contract.displayTitle, systemImage: "checkmark")
                            } else {
                                Text(contract.displayTitle)
                            }
                        }
                    }
                } label: {
                    HStack(spacing: 10) {
                        VStack(alignment: .leading, spacing: 3) {
                            Text(store.selectedContract?.displayTitle ?? "选择合同")
                                .font(.subheadline.weight(.semibold))
                                .foregroundColor(.primary)
                                .lineLimit(1)
                            Text("项目资料按合同目录管理")
                                .font(.caption2)
                                .foregroundColor(.secondary)
                        }
                        Spacer(minLength: 8)
                        Image(systemName: "chevron.up.chevron.down")
                            .font(.caption.weight(.semibold))
                            .foregroundColor(.secondary)
                    }
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
            }
        }
    }

    private var breadcrumb: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 4) {
                ForEach(Array(store.stack.enumerated()), id: \.element.id) { index, folder in
                    if index > 0 {
                        Image(systemName: "chevron.right")
                            .font(.caption2)
                            .foregroundColor(.secondary)
                    }
                    Button {
                        Task { await store.go(to: index) }
                    } label: {
                        Text(folder.name)
                            .font(.caption.weight(index == store.stack.count - 1 ? .semibold : .regular))
                            .foregroundColor(index == store.stack.count - 1 ? .primary : .blue)
                            .lineLimit(1)
                    }
                    .buttonStyle(.plain)
                }
            }
            .padding(.horizontal, 4)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private var actionCard: some View {
        HStack(spacing: 10) {
            if canUpload {
                Button {
                    showImporter = true
                } label: {
                    Label("上传文件", systemImage: "arrow.up.doc.fill")
                        .font(.subheadline.weight(.semibold))
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent)
                .tint(AppTheme.accent)

                Button {
                    folderName = ""
                    showFolderAlert = true
                } label: {
                    Label("新建文件夹", systemImage: "folder.badge.plus")
                        .font(.subheadline.weight(.semibold))
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.bordered)
                .tint(AppTheme.accent)
            } else {
                Text("当前账号只能查看和下载项目资料")
                    .font(.caption)
                    .foregroundColor(.secondary)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
        }
    }

    private var folderSection: some View {
        SectionCard("文件夹", icon: "folder.fill") {
            VStack(spacing: 0) {
                ForEach(Array(store.folders.enumerated()), id: \.element.id) { index, folder in
                    Button {
                        Task { await store.open(folder) }
                    } label: {
                        HStack(spacing: 12) {
                            Image(systemName: "folder.fill")
                                .font(.system(size: 17, weight: .semibold))
                                .foregroundColor(.blue)
                                .frame(width: 28)
                            VStack(alignment: .leading, spacing: 3) {
                                Text(folder.name)
                                    .font(.subheadline.weight(.medium))
                                    .foregroundColor(.primary)
                                    .lineLimit(1)
                                Text(folder.fileCount > 0 ? "\(folder.fileCount) 个文件" : "空文件夹")
                                    .font(.caption2)
                                    .foregroundColor(.secondary)
                            }
                            Spacer(minLength: 6)
                            Image(systemName: "chevron.right")
                                .font(.caption.weight(.semibold))
                                .foregroundColor(Color.secondary.opacity(0.5))
                        }
                        .padding(.vertical, 9)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .contextMenu {
                        if canDelete && !folder.isSystem {
                            Button(role: .destructive) {
                                deleteTarget = .folder(folder)
                            } label: {
                                Label("删除文件夹", systemImage: "trash")
                            }
                        }
                    }
                    if index < store.folders.count - 1 {
                        Divider().padding(.leading, 40)
                    }
                }
            }
        }
    }

    private var documentSection: some View {
        SectionCard("文件", icon: "doc.fill") {
            VStack(spacing: 0) {
                ForEach(Array(store.documents.enumerated()), id: \.element.id) { index, document in
                    Button {
                        guard canDownload else { return }
                        Task {
                            if let url = await store.download(document) {
                                shareFile = ShareFile(url: url)
                            }
                        }
                    } label: {
                        HStack(spacing: 12) {
                            Image(systemName: documentIcon(document.filename))
                                .font(.system(size: 17, weight: .semibold))
                                .foregroundColor(documentColor(document.filename))
                                .frame(width: 28)
                            VStack(alignment: .leading, spacing: 3) {
                                Text(document.filename)
                                    .font(.subheadline.weight(.medium))
                                    .foregroundColor(.primary)
                                    .lineLimit(1)
                                HStack(spacing: 6) {
                                    Text(formatFileSize(document.size))
                                    if !document.mtime.isEmpty {
                                        Text(shortTime(document.mtime))
                                    }
                                    if document.missing {
                                        Text("文件缺失").foregroundColor(.red)
                                    }
                                }
                                .font(.caption2)
                                .foregroundColor(.secondary)
                            }
                            Spacer(minLength: 6)
                            Image(systemName: "square.and.arrow.down")
                                .font(.caption.weight(.semibold))
                                .foregroundColor(canDownload ? AppTheme.accent : Color.secondary)
                        }
                        .padding(.vertical, 9)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .contextMenu {
                        if canDownload {
                            Button {
                                Task {
                                    if let url = await store.download(document) {
                                        shareFile = ShareFile(url: url)
                                    }
                                }
                            } label: {
                                Label("下载", systemImage: "square.and.arrow.down")
                            }
                        }
                        if canDelete {
                            Button(role: .destructive) {
                                deleteTarget = .document(document)
                            } label: {
                                Label("删除文件", systemImage: "trash")
                            }
                        }
                    }
                    if index < store.documents.count - 1 {
                        Divider().padding(.leading, 40)
                    }
                }
            }
        }
    }
}

private func documentIcon(_ name: String) -> String {
    switch (name as NSString).pathExtension.lowercased() {
    case "jpg", "jpeg", "png", "gif", "webp", "heic": return "photo.fill"
    case "pdf": return "doc.richtext.fill"
    case "xls", "xlsx", "csv": return "tablecells.fill"
    case "dwg", "dxf": return "scribble.variable"
    case "zip", "rar", "7z": return "archivebox.fill"
    default: return "doc.fill"
    }
}

private func documentColor(_ name: String) -> Color {
    switch (name as NSString).pathExtension.lowercased() {
    case "jpg", "jpeg", "png", "gif", "webp", "heic": return .purple
    case "pdf": return .red
    case "xls", "xlsx", "csv": return .green
    case "dwg", "dxf": return .orange
    default: return .blue
    }
}

private func formatFileSize(_ bytes: Int64) -> String {
    ByteCountFormatter.string(fromByteCount: bytes, countStyle: .file)
}

private func shortTime(_ value: String) -> String {
    String(value.prefix(16)).replacingOccurrences(of: "T", with: " ")
}

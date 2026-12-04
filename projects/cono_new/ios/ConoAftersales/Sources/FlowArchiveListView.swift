import SwiftUI

struct FlowArchiveListView: View {
    @EnvironmentObject private var auth: AuthStore
    @StateObject private var store = FlowArchiveListStore()

    @State private var showFilters = false
    @State private var showForm = false
    @State private var searchTask: Task<Void, Never>?
    @State private var exportURL: URL?
    @State private var showShare = false
    @State private var isExporting = false
    @State private var exportError: String?

    var body: some View {
        Group {
            List { listContent }
            .listStyle(.insetGrouped)
            .navigationTitle("产品档案")
            .searchable(text: $store.filters.keyword, placement: .navigationBarDrawer(displayMode: .always), prompt: "序列号 / 型号")
            .onSubmit(of: .search) { Task { await store.load() } }
            .onChange(of: store.filters.keyword) { _ in
                searchTask?.cancel()
                searchTask = Task { try? await Task.sleep(nanoseconds: 350_000_000); if !Task.isCancelled { await store.load() } }
            }
            .refreshable { await store.load() }
            .toolbar {
                ToolbarItem(placement: .navigationBarLeading) {
                    Menu {
                        Button(role: .destructive) { auth.logout() } label: { Label("退出登录", systemImage: "power") }
                    } label: { Image(systemName: "person.crop.circle") }
                }
                ToolbarItem(placement: .navigationBarTrailing) {
                    trailingActions
                }
            }
            .sheet(isPresented: $showFilters) {
                FlowFilterView(filters: store.filters, onApply: { filters in store.filters = filters; Task { await store.load() } })
            }
            .sheet(isPresented: $showForm) {
                FlowArchiveFormView(mode: .create) { Task { await store.load() } }
            }
            .sheet(isPresented: $showShare) {
                if let url = exportURL { ShareSheet(items: [url]) }
            }
            .alert("提示", isPresented: Binding(get: { store.errorMessage != nil || exportError != nil }, set: { if !$0 { store.errorMessage = nil; exportError = nil } })) {
                Button("好", role: .cancel) {}
            } message: { Text(store.errorMessage ?? exportError ?? "") }
            .onAppear { if store.archives.isEmpty { Task { await store.load() } } }
        }
    }

    private var trailingActions: some View {
        HStack(spacing: 16) {
            Button { showFilters = true } label: {
                Image(systemName: "line.3.horizontal.decrease.circle")
            }
            if auth.can("flow_archive_add") {
                Button { showForm = true } label: {
                    Image(systemName: "plus")
                }
            }
            if auth.can("flow_archive_download_excel") {
                Menu {
                    Button { export() } label: {
                        Label("导出 Excel", systemImage: "square.and.arrow.up")
                    }
                } label: {
                    isExporting ? AnyView(ProgressView()) : AnyView(Image(systemName: "ellipsis.circle"))
                }
            }
        }
    }

    @ViewBuilder
    private var listContent: some View {
        if store.isLoading && store.archives.isEmpty {
            HStack {
                Spacer()
                ProgressView("加载中…")
                Spacer()
            }
            .padding(.vertical, 30)
        } else if store.archives.isEmpty {
            emptyState
        } else {
            archiveSection
        }
    }

    private var emptyState: some View {
        VStack(spacing: 10) {
            Image(systemName: "cube.box")
                .font(.system(size: 34))
                .foregroundColor(.secondary)
            Text(store.filters.isActive ? "没有符合条件的记录" : "暂无产品档案")
                .foregroundColor(.secondary)
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 50)
    }

    private var archiveSection: some View {
        Section {
            ForEach(store.archives) { archive in
                archiveRow(archive)
            }
        } header: {
            EmptyView()
        } footer: {
            listFooter
        }
    }

    private func archiveRow(_ archive: ProductArchiveRecord) -> some View {
        NavigationLink {
            FlowArchiveDetailView(archive: archive) {
                await store.load()
            }
        } label: {
            FlowArchiveRowView(archive: archive)
        }
        .onAppear {
            Task { await store.loadMoreIfNeeded(current: archive) }
        }
    }

    @ViewBuilder
    private var listFooter: some View {
        if store.isLoading && !store.archives.isEmpty {
            HStack {
                Spacer()
                ProgressView()
                Spacer()
            }
        } else if !store.hasMore && !store.archives.isEmpty {
            Text("共 \(store.total) 条")
                .frame(maxWidth: .infinity)
        }
    }

    private func export() {
        guard !isExporting else { return }
        isExporting = true
        Task {
            do {
                let data = try await APIClient.shared.exportProductArchives(filters: store.filters)
                let filename = FileExport.excelFilename(prefix: "product_archive")
                exportURL = try FileExport.write(data, filename: filename)
                showShare = true
            } catch { exportError = error.localizedDescription }
            isExporting = false
        }
    }
}
// MARK: - Row View

struct FlowArchiveRowView: View {
    let archive: ProductArchiveRecord

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack {
                Text(archive.serialNumber)
                    .font(.headline)
                if archive.statusDisplay != nil {
                    Text(archive.statusDisplay!)
                        .font(.caption)
                        .padding(.horizontal, 6)
                        .padding(.vertical, 2)
                        .background(statusColor(for: archive.status))
                        .foregroundStyle(.white)
                        .cornerRadius(4)
                }
                Spacer()
            }
            if archive.productcategoryName != nil || archive.productModel != nil {
                Text("\(archive.productcategoryName ?? "") · \(archive.productModel ?? "")")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
            if archive.customerName != nil {
                Text("客户：\(archive.customerName!)")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
            Text("经手人：\(archive.handlerName ?? "") · 入库：\(archive.stockDate)")
                .font(.caption2)
                .foregroundStyle(.tertiary)
        }
        .padding(.vertical, 4)
    }

    private func statusColor(for status: Int) -> Color {
        switch status {
        case 1: return .green
        case 2: return .blue
        case 3: return .orange
        case 4: return .gray
        default: return .secondary
        }
    }
}

// MARK: - Detail View

struct FlowArchiveDetailView: View {
    let archive: ProductArchiveRecord
    let onSaved: () async -> Void

    @EnvironmentObject private var auth: AuthStore
    @Environment(\.dismiss) private var dismiss
    @State private var showLogs = false
    @State private var showEdit = false
    @State private var errorMessage: String?

    var body: some View {
        ScrollView {
            Form {
                Section("基本信息") {
                    HStack {
                        Text("序列号").foregroundStyle(.secondary)
                        Spacer()
                        Text(archive.serialNumber)
                    }
                    HStack {
                        Text("产品名称").foregroundStyle(.secondary)
                        Spacer()
                        Text(archive.productcategoryName ?? "-")
                    }
                    HStack {
                        Text("产品型号").foregroundStyle(.secondary)
                        Spacer()
                        Text(archive.productModel ?? "-")
                    }
                    HStack {
                        Text("经手人").foregroundStyle(.secondary)
                        Spacer()
                        Text(archive.handlerName ?? "-")
                    }
                    HStack {
                        Text("入库日期").foregroundStyle(.secondary)
                        Spacer()
                        Text(archive.stockDate)
                    }
                }
                Section("状态") {
                    HStack {
                        Text("当前状态").foregroundStyle(.secondary)
                        Spacer()
                        Text(archive.statusDisplay ?? "-")
                    }
                    HStack {
                        Text("所在位置").foregroundStyle(.secondary)
                        Spacer()
                        Text(archive.locationTypeDisplay ?? "-")
                    }
                    if let name = archive.customerName {
                        HStack {
                            Text("客户").foregroundStyle(.secondary)
                            Spacer()
                            Text(name)
                        }
                    }
                    HStack {
                        Text("启用").foregroundStyle(.secondary)
                        Spacer()
                        Text(archive.isActive ? "是" : "否")
                    }
                }
                if let superseded = archive.supersededBySerial, !superseded.isEmpty {
                    Section("换板信息") {
                        HStack {
                            Text("接替档案").foregroundStyle(.secondary)
                            Spacer()
                            Text(superseded)
                        }
                    }
                }
            }
            .navigationTitle("档案详情")
        }
        .toolbar {
            ToolbarItem(placement: .navigationBarTrailing) {
                Menu {
                    if auth.can("flow_archive_edit") {
                        Button("编辑档案") { showEdit = true }
                        Button(archive.activeActionTitle, role: .destructive) {
                            Task { await toggleActive() }
                        }
                    }
                    Button("操作日志") { showLogs = true }
                } label: {
                    Image(systemName: "ellipsis.circle")
                }
            }
        }
        .sheet(isPresented: $showLogs) {
            FlowArchiveLogView(archiveId: archive.id)
        }
        .sheet(isPresented: $showEdit) {
            FlowArchiveFormView(mode: .edit(archive)) {
                await onSaved()
            }
        }
        .alert("提示", isPresented: Binding(
            get: { errorMessage != nil },
            set: { if !$0 { errorMessage = nil } }
        )) {
            Button("好", role: .cancel) {}
        } message: {
            Text(errorMessage ?? "")
        }
    }

    private func toggleActive() async {
        do {
            try await APIClient.shared.toggleArchiveActive(id: archive.id)
            await onSaved()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
    }
}

// MARK: - Log View

struct FlowArchiveLogView: View {
    let archiveId: Int
    @Environment(\.dismiss) private var dismiss
    @State private var logs: [FlowStatusLogRecord] = []
    @State private var isLoading = true

    var body: some View {
        NavigationView {
            List {
                if isLoading {
                    HStack { Spacer(); ProgressView(); Spacer() }
                } else if logs.isEmpty {
                    VStack(spacing: 10) {
                        Image(systemName: "doc.text")
                            .font(.system(size: 30))
                            .foregroundColor(.secondary)
                        Text("暂无日志")
                            .foregroundColor(.secondary)
                    }
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 40)
                } else {
                    ForEach(logs) { log in
                        LogRowView(log: log)
                    }
                }
            }
            .navigationTitle("操作日志")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("关闭") { dismiss() }
                }
            }
            .onAppear { Task { await loadLogs() } }
        }
        .navigationViewStyle(.stack)
    }

    private func loadLogs() async {
        defer { isLoading = false }
        do {
            logs = try await APIClient.shared.archiveLogs(archiveId: archiveId)
        } catch {
            print("Failed to load logs: \(error)")
        }
    }
}

struct LogRowView: View {
    let log: FlowStatusLogRecord
    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(log.remark ?? "")
                .font(.subheadline)
            Text("\(log.operatorName ?? "") · \(log.createTime ?? "")")
                .font(.caption2)
                .foregroundStyle(.secondary)
        }
    }
}

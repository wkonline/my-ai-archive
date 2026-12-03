import SwiftUI

struct ArchiveListView: View {
    @EnvironmentObject private var auth: AuthStore
    @StateObject private var store = ArchiveListStore()

    @State private var showFilters = false
    @State private var showForm = false
    @State private var editing: ArchiveRecord?
    @State private var searchTask: Task<Void, Never>?
    @State private var actionError: String?

    var body: some View {
        List {
            if store.isLoading && store.records.isEmpty {
                HStack {
                    Spacer()
                    ProgressView("加载中…")
                    Spacer()
                }
                .padding(.vertical, 30)
            } else if store.records.isEmpty {
                VStack(spacing: 10) {
                    Image(systemName: "cpu")
                        .font(.system(size: 34))
                        .foregroundColor(.secondary)
                    Text(store.filters.isActive ? "没有符合条件的档案" : "暂无产品档案")
                        .foregroundColor(.secondary)
                }
                .frame(maxWidth: .infinity)
                .padding(.vertical, 50)
            } else {
                Section {
                    ForEach(store.records) { record in
                        NavigationLink {
                            ArchiveRecordView(archiveID: record.id) {
                                Task { await store.load() }
                            }
                        } label: {
                            ArchiveRowView(record: record)
                        }
                        .onAppear {
                            Task { await store.loadMoreIfNeeded(current: record) }
                        }
                        .swipeActions(edge: .trailing, allowsFullSwipe: false) {
                            if auth.can("flow_archive_edit") {
                                Button {
                                    editing = record
                                } label: {
                                    Label("编辑", systemImage: "pencil")
                                }
                                .tint(.blue)

                                Button {
                                    Task { await toggleActive(record) }
                                } label: {
                                    Label(record.isActive ? "停用" : "启用",
                                          systemImage: record.isActive ? "pause.circle" : "play.circle")
                                }
                                .tint(record.isActive ? .orange : .green)
                            }
                            if auth.can("flow_archive_stock"), record.status == 3 {
                                Button {
                                    Task { await markStocked(record) }
                                } label: {
                                    Label("维修完成", systemImage: "checkmark.circle")
                                }
                                .tint(.green)
                            }
                        }
                    }
                } header: {
                    EmptyView()
                } footer: {
                    if store.isLoading && !store.records.isEmpty {
                        HStack {
                            Spacer()
                            ProgressView()
                            Spacer()
                        }
                    } else if !store.hasMore && !store.records.isEmpty {
                        Text("共 \(store.total) 条")
                            .frame(maxWidth: .infinity)
                    }
                }
            }
        }
        .listStyle(.insetGrouped)
        .navigationTitle("产品档案")
        .searchable(
            text: $store.filters.serialNumber,
            placement: .navigationBarDrawer(displayMode: .always),
            prompt: "产品序列号"
        )
        .onSubmit(of: .search) {
            Task { await store.load() }
        }
        .onChange(of: store.filters.serialNumber) { _ in
            searchTask?.cancel()
            searchTask = Task {
                try? await Task.sleep(nanoseconds: 350_000_000)
                if !Task.isCancelled {
                    await store.load()
                }
            }
        }
        .refreshable {
            await store.load()
        }
        .toolbar {
            ToolbarItem(placement: .navigationBarTrailing) {
                HStack(spacing: 16) {
                    Button {
                        showFilters = true
                    } label: {
                        ZStack(alignment: .topTrailing) {
                            Image(systemName: "line.3.horizontal.decrease.circle")
                            if store.filters.isActive {
                                Circle()
                                    .fill(Color.red)
                                    .frame(width: 7, height: 7)
                                    .offset(x: 2, y: -2)
                            }
                        }
                    }

                    if auth.can("flow_archive_add") {
                        Button {
                            showForm = true
                        } label: {
                            Image(systemName: "plus")
                        }
                    }
                }
            }
        }
        .sheet(isPresented: $showFilters) {
            ArchiveFilterView(filters: store.filters) { filters in
                store.filters = filters
                Task { await store.load() }
            }
        }
        .sheet(isPresented: $showForm) {
            ArchiveFormView(mode: .create) {
                Task { await store.load() }
            }
        }
        .sheet(item: $editing) { record in
            ArchiveFormView(mode: .edit(record)) {
                Task { await store.load() }
            }
        }
        .alert("提示", isPresented: Binding(
            get: { store.errorMessage != nil || actionError != nil },
            set: {
                if !$0 {
                    store.errorMessage = nil
                    actionError = nil
                }
            }
        )) {
            Button("好", role: .cancel) {}
        } message: {
            Text(store.errorMessage ?? actionError ?? "")
        }
        .onAppear {
            if store.records.isEmpty {
                Task { await store.load() }
            }
        }
    }

    private func markStocked(_ record: ArchiveRecord) async {
        do {
            _ = try await APIClient.shared.stockProductArchive(id: record.id)
            await store.load()
        } catch {
            actionError = error.localizedDescription
        }
    }

    private func toggleActive(_ record: ArchiveRecord) async {
        do {
            _ = try await APIClient.shared.toggleProductArchive(id: record.id)
            await store.load()
        } catch {
            actionError = error.localizedDescription
        }
    }
}

struct ArchiveRowView: View {
    let record: ArchiveRecord

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline) {
                Text(record.serialNumber)
                    .font(.headline)
                Spacer()
                StatusBadge(text: record.statusText, color: statusColor)
            }

            HStack(spacing: 6) {
                Text(record.productcategoryName ?? "-")
                Text("·")
                Text(record.productModel ?? "-")
            }
            .font(.caption)
            .foregroundColor(.secondary)
            .lineLimit(1)

            HStack(spacing: 8) {
                Text(record.locationText)
                if let handler = record.handlerName, !handler.isEmpty {
                    Text("经手：\(handler)")
                }
                Text("入库 \(record.stockDate)")
            }
            .font(.caption2)
            .foregroundColor(.secondary)
            .lineLimit(1)

            if record.isSuperseded || !record.isActive {
                HStack(spacing: 6) {
                    if record.isSuperseded {
                        StatusBadge(text: "已换板", color: .gray)
                    }
                    if !record.isActive {
                        StatusBadge(text: "已停用", color: .red)
                    }
                }
            }
        }
        .padding(.vertical, 4)
    }

    private var statusColor: Color {
        switch record.status {
        case 1: return .green
        case 2: return .orange
        case 3: return .red
        case 4: return .gray
        default: return .gray
        }
    }
}

struct ArchiveFilterView: View {
    @Environment(\.dismiss) private var dismiss
    let original: ArchiveFilters
    let onApply: (ArchiveFilters) -> Void

    @State private var serialNumber: String
    @State private var productModel: String
    @State private var customerName: String
    @State private var status: Int?
    @State private var includeInactive: Bool

    init(filters: ArchiveFilters, onApply: @escaping (ArchiveFilters) -> Void) {
        original = filters
        self.onApply = onApply
        _serialNumber = State(initialValue: filters.serialNumber)
        _productModel = State(initialValue: filters.productModel)
        _customerName = State(initialValue: filters.customerName)
        _status = State(initialValue: filters.status)
        _includeInactive = State(initialValue: filters.includeInactive)
    }

    var body: some View {
        NavigationView {
            Form {
                Section("检索条件") {
                    TextField("产品序列号", text: $serialNumber)
                    TextField("产品型号", text: $productModel)
                    TextField("客户名称", text: $customerName)
                    Picker("当前状态", selection: $status) {
                        Text("全部").tag(Int?.none)
                        Text("公司库存").tag(Int?.some(1))
                        Text("客户试用中").tag(Int?.some(2))
                        Text("维修中").tag(Int?.some(3))
                        Text("客户留用").tag(Int?.some(4))
                    }
                    Toggle("显示已停用", isOn: $includeInactive)
                }
            }
            .navigationTitle("筛选")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("取消") { dismiss() }
                }
                ToolbarItem(placement: .navigationBarLeading) {
                    Button("重置") {
                        serialNumber = ""
                        productModel = ""
                        customerName = ""
                        status = nil
                        includeInactive = false
                    }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("应用") {
                        onApply(ArchiveFilters(
                            serialNumber: serialNumber,
                            productModel: productModel,
                            customerName: customerName,
                            status: status,
                            includeInactive: includeInactive
                        ))
                        dismiss()
                    }
                }
            }
        }
        .navigationViewStyle(.stack)
    }
}

import SwiftUI

struct CollectionListView: View {
    @EnvironmentObject private var auth: AuthStore
    @StateObject private var store = CollectionListStore()

    @State private var showFilters = false
    @State private var showForm = false
    @State private var editingRecord: CollectionRecord?
    @State private var searchTask: Task<Void, Never>?
    @State private var exportURL: URL?
    @State private var showShare = false
    @State private var isExporting = false
    @State private var exportError: String?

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
                    Image(systemName: "yensign.circle")
                        .font(.system(size: 34))
                        .foregroundColor(.secondary)
                    Text(store.filters.isActive ? "没有符合条件的回款" : "暂无回款记录")
                        .foregroundColor(.secondary)
                }
                .frame(maxWidth: .infinity)
                .padding(.vertical, 50)
            } else {
                Section {
                    ForEach(store.records) { record in
                        CollectionRowView(record: record)
                            .contentShape(Rectangle())
                            .onTapGesture {
                                if auth.can("collection_edit") {
                                    editingRecord = record
                                }
                            }
                            .swipeActions(edge: .trailing, allowsFullSwipe: false) {
                                if auth.can("collection_delete") {
                                    Button(role: .destructive) {
                                        Task { await delete(record) }
                                    } label: {
                                        Label("删除", systemImage: "trash")
                                    }
                                }
                                if auth.can("collection_edit") {
                                    Button {
                                        editingRecord = record
                                    } label: {
                                        Label("编辑", systemImage: "square.and.pencil")
                                    }
                                    .tint(.blue)
                                }
                            }
                            .onAppear {
                                Task { await store.loadMoreIfNeeded(current: record) }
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
        .leftAlignedNavTitle("回款登记")
        .searchable(
            text: $store.filters.keyword,
            placement: .navigationBarDrawer(displayMode: .always),
            prompt: "客户名称 / 合同编号"
        )
        .onSubmit(of: .search) {
            Task { await store.load() }
        }
        .onChange(of: store.filters.keyword) { _ in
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

                    if auth.can("collection_add") || auth.can("collection_create") {
                        Button {
                            showForm = true
                        } label: {
                            Image(systemName: "plus")
                        }
                    }

                    if auth.can("collection_download_excel") {
                        Menu {
                            Button {
                                export()
                            } label: {
                                Label("导出 Excel", systemImage: "square.and.arrow.up")
                            }
                        } label: {
                            if isExporting {
                                ProgressView()
                            } else {
                                Image(systemName: "ellipsis.circle")
                            }
                        }
                    }
                }
            }
        }
        .sheet(isPresented: $showFilters) {
            CollectionFilterView(filters: store.filters) { filters in
                store.filters = filters
                Task { await store.load() }
            }
        }
        .sheet(isPresented: $showForm) {
            CollectionFormView(mode: .create) {
                Task { await store.load() }
            }
        }
        .sheet(item: $editingRecord) { record in
            CollectionFormView(mode: .edit(record)) {
                Task { await store.load() }
            }
        }
        .sheet(isPresented: $showShare) {
            if let exportURL {
                ShareSheet(items: [exportURL])
            }
        }
        .alert("提示", isPresented: Binding(
            get: { store.errorMessage != nil || exportError != nil },
            set: {
                if !$0 {
                    store.errorMessage = nil
                    exportError = nil
                }
            }
        )) {
            Button("好", role: .cancel) {}
        } message: {
            Text(store.errorMessage ?? exportError ?? "")
        }
        .onAppear {
            if store.records.isEmpty {
                Task { await store.load() }
            }
        }
    }

    private func delete(_ record: CollectionRecord) async {
        do {
            try await APIClient.shared.deleteCollection(id: record.id)
            await store.load()
        } catch {
            store.errorMessage = error.localizedDescription
        }
    }

    private func export() {
        guard !isExporting else { return }
        isExporting = true
        Task {
            do {
                let data = try await APIClient.shared.exportCollections(filters: store.filters)
                let filename = FileExport.excelFilename(prefix: "collection_data")
                exportURL = try FileExport.write(data, filename: filename)
                showShare = true
            } catch {
                exportError = error.localizedDescription
            }
            isExporting = false
        }
    }
}

struct CollectionRowView: View {
    let record: CollectionRecord

    var body: some View {
        VStack(alignment: .leading, spacing: 7) {
            HStack(alignment: .firstTextBaseline) {
                Text(record.customerName ?? "-")
                    .font(.headline)
                    .lineLimit(1)
                Spacer()
                Text("¥\(Money.string(record.amount, decimals: true))")
                    .font(.headline)
                    .foregroundColor(.green)
            }

            HStack {
                Text(record.contractNumber ?? "-")
                    .font(.subheadline)
                    .foregroundColor(.blue)
                Spacer()
                Text(record.date)
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            HStack(spacing: 12) {
                Text(record.collectionMethodDisplay ?? CollectionMethod.title(for: record.collectionMethod))
                if let total = record.contractTotalPrice {
                    Text("合同 ¥\(Money.string(total))")
                }
                if let balance = record.contractBalance {
                    Text("欠款 ¥\(Money.string(balance))")
                        .foregroundColor(balance > 0 ? .red : .green)
                }
            }
            .font(.caption2)
            .foregroundColor(.secondary)

            if let ratio = record.collectionRatio {
                ProgressView(value: min(max(Double(ratio) / 100, 0), 1))
                    .tint(ratio >= 100 ? .green : .blue)
            }
        }
        .padding(.vertical, 5)
    }
}

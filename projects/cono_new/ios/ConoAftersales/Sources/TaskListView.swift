import SwiftUI

struct TaskListView: View {
    @EnvironmentObject private var auth: AuthStore
    @StateObject private var store = TaskListStore()

    @State private var showFilters = false
    @State private var showForm = false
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
                    Image(systemName: "paperplane")
                        .font(.system(size: 34))
                        .foregroundColor(.secondary)
                    Text(store.filters.isActive ? "没有符合条件的任务单" : "暂无任务单")
                        .foregroundColor(.secondary)
                }
                .frame(maxWidth: .infinity)
                .padding(.vertical, 50)
            } else {
                Section {
                    ForEach(store.records) { record in
                        NavigationLink {
                            TaskRecordView(taskID: record.id) {
                                Task { await store.load() }
                            }
                        } label: {
                            TaskRowView(record: record)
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
        .leftAlignedNavTitle("派任务单")
        .searchable(
            text: $store.filters.keyword,
            placement: .navigationBarDrawer(displayMode: .always),
            prompt: "产品名称 / 型号"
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

                    if auth.can("task_add") {
                        Button {
                            showForm = true
                        } label: {
                            Image(systemName: "plus")
                        }
                    }

                    if auth.can("task_list") {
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
            TaskFilterView(filters: store.filters) { filters in
                store.filters = filters
                Task { await store.load() }
            }
        }
        .sheet(isPresented: $showForm) {
            TaskFormView(mode: .create) {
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

    private func export() {
        guard !isExporting else { return }
        isExporting = true
        Task {
            do {
                let data = try await APIClient.shared.exportTasks(filters: store.filters)
                let filename = FileExport.excelFilename(prefix: "task_data")
                exportURL = try FileExport.write(data, filename: filename)
                showShare = true
            } catch {
                exportError = error.localizedDescription
            }
            isExporting = false
        }
    }
}

struct TaskRowView: View {
    let record: TaskRecord

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline) {
                Text(record.planNumber?.isEmpty == false ? record.planNumber! : "临时计划")
                    .font(.headline)
                Spacer()
                Text(record.date)
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            if let customer = record.customerName, !customer.isEmpty {
                Text(customer)
                    .font(.subheadline)
            }

            HStack(spacing: 6) {
                Text(record.productcategory ?? "-")
                Text("·")
                Text(record.product ?? "-")
            }
            .font(.caption)
            .foregroundColor(.secondary)
            .lineLimit(1)

            HStack(spacing: 10) {
                Text("计划 \(record.planQuantity ?? 0)")
                Text("下单 \(record.quantity ?? 0)")
                Spacer()
                if let man = record.productionManName, !man.isEmpty {
                    Text("负责人 \(man)")
                }
            }
            .font(.caption2)
            .foregroundColor(.secondary)
        }
        .padding(.vertical, 5)
    }
}

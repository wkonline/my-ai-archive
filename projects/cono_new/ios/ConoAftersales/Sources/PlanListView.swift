import SwiftUI

struct PlanListView: View {
    @EnvironmentObject private var auth: AuthStore
    @StateObject private var store = PlanListStore()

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
                    Image(systemName: "calendar")
                        .font(.system(size: 34))
                        .foregroundColor(.secondary)
                    Text(store.filters.isActive ? "没有符合条件的生产计划" : "暂无生产计划")
                        .foregroundColor(.secondary)
                }
                .frame(maxWidth: .infinity)
                .padding(.vertical, 50)
            } else {
                Section {
                    ForEach(store.records) { record in
                        NavigationLink {
                            PlanRecordView(planID: record.id) {
                                Task { await store.load() }
                            }
                        } label: {
                            PlanRowView(record: record)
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
        .leftAlignedNavTitle("生产计划")
        .searchable(
            text: $store.filters.keyword,
            placement: .navigationBarDrawer(displayMode: .always),
            prompt: "产品名称 / 型号 / 合同号"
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

                    if auth.can("plan_add") {
                        Button {
                            showForm = true
                        } label: {
                            Image(systemName: "plus")
                        }
                    }

                    if auth.can("plan_download_excel") {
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
            PlanFilterView(filters: store.filters) { filters in
                store.filters = filters
                Task { await store.load() }
            }
        }
        .sheet(isPresented: $showForm) {
            PlanFormView(mode: .create) {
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
                let data = try await APIClient.shared.exportPlans(filters: store.filters)
                let filename = FileExport.excelFilename(prefix: "plan_data")
                exportURL = try FileExport.write(data, filename: filename)
                showShare = true
            } catch {
                exportError = error.localizedDescription
            }
            isExporting = false
        }
    }
}

struct PlanRowView: View {
    let record: PlanRecord

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline) {
                Text(record.planNumber?.isEmpty == false ? record.planNumber! : "备用计划")
                    .font(.headline)
                Spacer()
                StatusBadge(text: record.statusText, color: statusColor)
            }

            if let customer = record.customerName, !customer.isEmpty {
                Text(customer)
                    .font(.subheadline)
            }

            HStack(spacing: 6) {
                Text(record.productcategoryName ?? "-")
                Text("·")
                Text(record.productModel ?? "-")
            }
            .font(.caption)
            .foregroundColor(.secondary)
            .lineLimit(1)

            HStack(spacing: 10) {
                Text("数量 \(record.quantity) \(record.unitDisplay ?? "")")
                Text("已派 \(record.taskedQuantity ?? 0)")
                Text("已发 \(record.deliveredQuantity ?? 0)")
            }
            .font(.caption2)
            .foregroundColor(.secondary)

            HStack(spacing: 8) {
                Text("生效 \(record.effectiveDate)")
                Text("交货 \(record.deliveryDate)")
            }
            .font(.caption2)
            .foregroundColor(.secondary)
        }
        .padding(.vertical, 5)
    }

    private var statusColor: Color {
        switch record.completedStatus {
        case 1: return .red
        case 2: return .orange
        case 4: return .pink
        case 3: return .green
        default: return .gray
        }
    }
}

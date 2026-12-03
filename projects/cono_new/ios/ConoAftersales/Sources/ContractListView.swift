import SwiftUI

struct ContractListView: View {
    @EnvironmentObject private var auth: AuthStore
    @StateObject private var store = ContractListStore()

    @State private var showFilters = false
    @State private var showForm = false
    @State private var searchTask: Task<Void, Never>?
    @State private var exportURL: URL?
    @State private var showShare = false
    @State private var isExporting = false
    @State private var exportError: String?

    var body: some View {
        List {
            if let stats = store.stats {
                Section {
                    LazyVGrid(columns: [GridItem(.flexible()), GridItem(.flexible())], spacing: 8) {
                        ContractStatTile(title: "合同总数", value: "\(stats.count)", color: .blue)
                        ContractStatTile(title: "合同总额", value: "¥\(Money.compact(stats.totalAmount))", color: .indigo)
                        ContractStatTile(title: "未完结", value: "\(stats.pendingCount)", color: .orange)
                        ContractStatTile(title: "已完结", value: "\(stats.doneCount)", color: .green)
                    }
                    .padding(.vertical, 4)
                }
            }

            if store.isLoading && store.records.isEmpty {
                HStack {
                    Spacer()
                    ProgressView("加载中…")
                    Spacer()
                }
                .padding(.vertical, 30)
            } else if store.records.isEmpty {
                VStack(spacing: 10) {
                    Image(systemName: "doc.text.magnifyingglass")
                        .font(.system(size: 34))
                        .foregroundColor(.secondary)
                    Text(store.filters.isActive ? "没有符合条件的合同" : "暂无合同")
                        .foregroundColor(.secondary)
                }
                .frame(maxWidth: .infinity)
                .padding(.vertical, 50)
            } else {
                Section {
                    ForEach(store.records) { record in
                        NavigationLink {
                            ContractRecordView(contractID: record.id) {
                                Task {
                                    await store.load()
                                    await store.loadStats()
                                }
                            }
                        } label: {
                            ContractRowView(record: record)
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
        .navigationTitle("合同管理")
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
            await store.loadStats()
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

                    if auth.can("contract_add") || auth.can("contract_create") {
                        Button {
                            showForm = true
                        } label: {
                            Image(systemName: "plus")
                        }
                    }

                    if auth.can("contract_download_excel") {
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
            ContractFilterView(filters: store.filters) { filters in
                store.filters = filters
                Task { await store.load() }
            }
        }
        .sheet(isPresented: $showForm) {
            ContractFormView(mode: .create) {
                Task {
                    await store.load()
                    await store.loadStats()
                }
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
                Task {
                    await store.load()
                    await store.loadStats()
                }
            }
        }
    }

    private func export() {
        guard !isExporting else { return }
        isExporting = true
        Task {
            do {
                let data = try await APIClient.shared.exportContracts(filters: store.filters)
                let filename = FileExport.excelFilename(prefix: "contract_data")
                exportURL = try FileExport.write(data, filename: filename)
                showShare = true
            } catch {
                exportError = error.localizedDescription
            }
            isExporting = false
        }
    }
}

private struct ContractStatTile: View {
    let title: String
    let value: String
    let color: Color

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title)
                .font(.caption)
                .foregroundColor(.secondary)
            Text(value)
                .font(.title3)
                .fontWeight(.semibold)
                .foregroundColor(color)
                .lineLimit(1)
                .minimumScaleFactor(0.75)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(10)
        .background(color.opacity(0.08))
        .clipShape(RoundedRectangle(cornerRadius: 10))
    }
}

struct ContractRowView: View {
    let record: ContractRecord

    var body: some View {
        VStack(alignment: .leading, spacing: 7) {
            HStack(alignment: .firstTextBaseline) {
                Text(record.contractNumber)
                    .font(.headline)
                Spacer()
                Text("¥\(Money.string(record.totalPrice, decimals: true))")
                    .font(.subheadline)
                    .fontWeight(.semibold)
            }

            HStack {
                Text(record.customerName ?? "-")
                    .font(.subheadline)
                    .lineLimit(1)
                Spacer()
                Text(record.date)
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            HStack(spacing: 12) {
                VStack(alignment: .leading, spacing: 3) {
                    Text("回款 \(record.paymentRatio ?? 0)%")
                        .font(.caption2)
                        .foregroundColor(.secondary)
                    ProgressView(value: record.paymentProgress)
                        .tint(record.paymentCompleted ? .green : .blue)
                }
                VStack(alignment: .leading, spacing: 3) {
                    Text("开票 \(record.invoiceRatio ?? 0)%")
                        .font(.caption2)
                        .foregroundColor(.secondary)
                    ProgressView(value: record.invoiceProgress)
                        .tint(record.invoiceCompleted ? .green : .orange)
                }
            }

            HStack {
                if let saler = record.salerName, !saler.isEmpty {
                    Text("业务经理：\(saler)")
                }
                Spacer()
                Text("尾款 ¥\(Money.string(record.outstandingBalance ?? 0))")
                    .foregroundColor((record.outstandingBalance ?? 0) > 0 ? .red : .green)
            }
            .font(.caption2)
            .foregroundColor(.secondary)
        }
        .padding(.vertical, 5)
    }
}

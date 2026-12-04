import SwiftUI

struct FlowReturnListView: View {
    @EnvironmentObject private var auth: AuthStore
    @StateObject private var store = FlowReturnListStore()

    @State private var showFilters = false
    @State private var showForm = false
    @State private var searchTask: Task<Void, Never>?
    @State private var exportURL: URL?
    @State private var showShare = false
    @State private var isExporting = false
    @State private var exportError: String?

    var body: some View {
        Group {
            List {
                if store.isLoading && store.records.isEmpty {
                    HStack { Spacer(); ProgressView("加载中…"); Spacer() }
                        .padding(.vertical, 30)
                } else if store.records.isEmpty {
                    VStack(spacing: 10) {
                        Image(systemName: "arrow.uturn.backward")
                            .font(.system(size: 34))
                            .foregroundColor(.secondary)
                        Text(store.filters.isActive ? "没有符合条件的记录" : "暂无返回登记")
                            .foregroundColor(.secondary)
                    }
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 50)
                } else {
                    Section {
                        ForEach(store.records) { record in
                            NavigationLink {
                                FlowReturnDetailView(record: record)
                            } label: {
                                FlowReturnRowView(record: record)
                            }
                            .swipeActions(edge: .trailing, allowsFullSwipe: auth.can("flow_return_delete")) {
                                if auth.can("flow_return_delete") {
                                    Button(role: .destructive) { Task { await delete(record) } }
                                        label: { Label("删除", systemImage: "trash") }
                                }
                            }
                            .onAppear { Task { await store.loadMoreIfNeeded(current: record) } }
                        }
                    } header: { EmptyView() } footer: {
                        if store.isLoading && !store.records.isEmpty {
                            HStack { Spacer(); ProgressView(); Spacer() }
                        } else if !store.hasMore && !store.records.isEmpty {
                            Text("共 \(store.total) 条").frame(maxWidth: .infinity)
                        }
                    }
                }
            }
            .listStyle(.insetGrouped)
            .navigationTitle("返回登记")
            .searchable(text: $store.filters.keyword, placement: .navigationBarDrawer(displayMode: .always), prompt: "流转编号 / 序列号")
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
                    HStack(spacing: 16) {
                        Button { showFilters = true } label: {
                            ZStack(alignment: .topTrailing) {
                                Image(systemName: "line.3.horizontal.decrease.circle")
                                if store.filters.isActive { Circle().fill(Color.red).frame(width: 7, height: 7).offset(x: 2, y: -2) }
                            }
                        }
                        if auth.can("flow_return_download_excel") {
                            Menu { Button { export() } label: { Label("导出 Excel", systemImage: "square.and.arrow.up") } }
                            label: { isExporting ? ProgressView() : Image(systemName: "ellipsis.circle") }
                        }

                        if auth.can("flow_return_add") {
                            Button { showForm = true } label: { Image(systemName: "plus") }
                        }
                    }
                }
            }
            .sheet(isPresented: $showFilters) {
                FlowFilterView(filters: store.filters, showsStatus: false, onApply: { filters in
                    store.filters = filters
                    Task { await store.load() }
                })
            }
            .sheet(isPresented: $showForm) {
                FlowReturnFormView {
                    Task { await store.load() }
                }
            }
            .sheet(isPresented: $showShare) { if let url = exportURL { ShareSheet(items: [url]) } }
            .alert("提示", isPresented: Binding(get: { store.errorMessage != nil || exportError != nil }, set: { if !$0 { store.errorMessage = nil; exportError = nil } })) {
                Button("好", role: .cancel) {}
            } message: { Text(store.errorMessage ?? exportError ?? "") }
            .onAppear { if store.records.isEmpty { Task { await store.load() } } }
        }
    }

    private func delete(_ record: FlowReturnRecord) async {
        do { try await APIClient.shared.deleteFlowReturn(id: record.id); await store.load() }
        catch { store.errorMessage = error.localizedDescription }
    }

    private func export() {
        guard !isExporting else { return }
        isExporting = true
        Task {
            do {
                let data = try await APIClient.shared.exportFlowReturns(filters: store.filters)
                let filename = FileExport.excelFilename(prefix: "flow_return")
                exportURL = try FileExport.write(data, filename: filename)
                showShare = true
            } catch { exportError = error.localizedDescription }
            isExporting = false
        }
    }
}

struct FlowReturnRowView: View {
    let record: FlowReturnRecord

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack {
                Text(record.flowNumber ?? "流水号")
                    .font(.headline)
                Spacer()
                if let display = record.resultStatusDisplay {
                    Text(display)
                        .font(.caption)
                        .padding(.horizontal, 6)
                        .padding(.vertical, 2)
                        .background(Color.orange.opacity(0.15))
                        .foregroundStyle(.orange)
                        .cornerRadius(4)
                }
                if record.isBoardSwapped {
                    Image(systemName: "swap")
                        .font(.caption)
                        .foregroundStyle(.purple)
                }
            }
            Text("原序列号：\(record.snapshotSerial)")
                .font(.caption)
                .foregroundStyle(.secondary)
            if record.newArchiveSerial != nil, !record.newArchiveSerial!.isEmpty {
                Text("新序列号：\(record.newArchiveSerial!)")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
            if let sn = record.serviceNumber {
                Text("关联售后单：\(sn)")
                    .font(.caption2)
                    .foregroundStyle(.tertiary)
            }
            Text("返回日期：\(record.actualReturnDate)" + (record.customerName != nil ? " · \(record.customerName!)" : ""))
                .font(.caption2)
                .foregroundStyle(.tertiary)
        }
        .padding(.vertical, 4)
    }
}

struct FlowReturnDetailView: View {
    let record: FlowReturnRecord

    var body: some View {
        ScrollView {
            Form {
                Section("返回信息") {
                    HStack {
                        Text("流转编号").foregroundStyle(.secondary)
                        Spacer()
                        Text(record.flowNumber ?? "-")
                    }
                    HStack {
                        Text("返回序列号").foregroundStyle(.secondary)
                        Spacer()
                        Text(record.snapshotSerial)
                    }
                    if let model = record.snapshotModel {
                        HStack {
                            Text("型号快照").foregroundStyle(.secondary)
                            Spacer()
                            Text(model)
                        }
                    }
                    HStack {
                        Text("返回日期").foregroundStyle(.secondary)
                        Spacer()
                        Text(record.actualReturnDate)
                    }
                    HStack {
                        Text("是否换板").foregroundStyle(.secondary)
                        Spacer()
                        Text(record.isBoardSwapped ? "是" : "否")
                    }
                    if let newSerial = record.newArchiveSerial, !newSerial.isEmpty {
                        HStack {
                            Text("新序列号").foregroundStyle(.secondary)
                            Spacer()
                            Text(newSerial)
                        }
                    }
                    HStack {
                        Text("返回后状态").foregroundStyle(.secondary)
                        Spacer()
                        Text(record.resultStatusDisplay ?? "-")
                    }
                    if let sn = record.serviceNumber {
                        HStack {
                            Text("关联售后单").foregroundStyle(.secondary)
                            Spacer()
                            Text(sn)
                        }
                    }
                }
                Section("原寄出信息") {
                    HStack {
                        Text("客户").foregroundStyle(.secondary)
                        Spacer()
                        Text(record.customerName ?? "-")
                    }
                    HStack {
                        Text("原序列号").foregroundStyle(.secondary)
                        Spacer()
                        Text(record.archiveSerial ?? "-")
                    }
                }
            }
            .navigationTitle("返回详情")
        }
    }
}

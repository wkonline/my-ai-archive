import SwiftUI

struct FlowOutListView: View {
    @EnvironmentObject private var auth: AuthStore
    @StateObject private var store = FlowOutListStore()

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
                        Image(systemName: "paperplane")
                            .font(.system(size: 34))
                            .foregroundColor(.secondary)
                        Text(store.filters.isActive ? "没有符合条件的记录" : "暂无寄出登记")
                            .foregroundColor(.secondary)
                    }
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 50)
                } else {
                    Section {
                        ForEach(store.records) { record in
                            FlowOutRowView(record: record)
                                .swipeActions(edge: .trailing, allowsFullSwipe: auth.can("flow_out_delete")) {
                                    if auth.can("flow_out_delete") {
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
            .navigationTitle("寄出登记")
            .searchable(text: $store.filters.keyword, placement: .navigationBarDrawer(displayMode: .always), prompt: "流转编号 / 序列号 / 客户")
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
                        if auth.can("flow_out_add") {
                            Button { showForm = true } label: { Image(systemName: "plus") }
                        }
                        if auth.can("flow_out_download_excel") {
                            Menu { Button { export() } label: { Label("导出 Excel", systemImage: "square.and.arrow.up") } }
                            label: { isExporting ? ProgressView() : Image(systemName: "ellipsis.circle") }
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
                FlowOutFormView(onSaved: { Task { await store.load() } })
            }
            .sheet(isPresented: $showShare) { if let url = exportURL { ShareSheet(items: [url]) } }
            .alert("提示", isPresented: Binding(get: { store.errorMessage != nil || exportError != nil }, set: { if !$0 { store.errorMessage = nil; exportError = nil } })) {
                Button("好", role: .cancel) {}
            } message: { Text(store.errorMessage ?? exportError ?? "") }
            .onAppear { if store.records.isEmpty { Task { await store.load() } } }
        }
    }

    private func delete(_ record: FlowOutRecord) async {
        do { try await APIClient.shared.deleteFlowOut(id: record.id); await store.load() }
        catch { store.errorMessage = error.localizedDescription }
    }

    private func export() {
        guard !isExporting else { return }
        isExporting = true
        Task {
            do {
                let data = try await APIClient.shared.exportFlowOuts(filters: store.filters)
                let filename = FileExport.excelFilename(prefix: "flow_out")
                exportURL = try FileExport.write(data, filename: filename)
                showShare = true
            } catch { exportError = error.localizedDescription }
            isExporting = false
        }
    }
}

struct FlowOutRowView: View {
    let record: FlowOutRecord

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack {
                Text(record.flowNumber)
                    .font(.headline)
                Spacer()
                if record.returned {
                    Text("已返回")
                        .font(.caption)
                        .padding(.horizontal, 6)
                        .padding(.vertical, 2)
                        .background(Color.green.opacity(0.15))
                        .foregroundStyle(.green)
                        .cornerRadius(4)
                } else {
                    Text(record.statusDisplay ?? "")
                        .font(.caption)
                        .padding(.horizontal, 6)
                        .padding(.vertical, 2)
                        .background(Color.blue.opacity(0.15))
                        .foregroundStyle(.blue)
                        .cornerRadius(4)
                }
            }
            if record.archiveSerial != nil {
                Text("序列号：\(record.archiveSerial!)")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
            if record.customerName != nil {
                Text("客户：\(record.customerName!)")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
            Text("寄出：\(record.shipDate)" + (record.expressNumber != nil ? " · 快递：\(record.expressNumber!)" : ""))
                .font(.caption2)
                .foregroundStyle(.tertiary)
        }
        .padding(.vertical, 4)
    }
}

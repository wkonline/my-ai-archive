import SwiftUI

struct FlowOutListView: View {
    @EnvironmentObject private var auth: AuthStore
    @StateObject private var store = FlowOutListStore()

    @State private var showFilters = false
    @State private var showForm = false
    @State private var editing: FlowOutRecord?
    @State private var returningFlow: FlowOutRecord?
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
                    Image(systemName: "paperplane")
                        .font(.system(size: 34))
                        .foregroundColor(.secondary)
                    Text(store.filters.isActive ? "没有符合条件的寄出记录" : "暂无寄出记录")
                        .foregroundColor(.secondary)
                }
                .frame(maxWidth: .infinity)
                .padding(.vertical, 50)
            } else {
                Section {
                    ForEach(store.records) { record in
                        FlowOutRowView(record: record)
                            .onAppear {
                                Task { await store.loadMoreIfNeeded(current: record) }
                            }
                            .swipeActions(edge: .trailing, allowsFullSwipe: false) {
                                if record.status == 1, auth.can("flow_out_edit") {
                                    Button {
                                        editing = record
                                    } label: {
                                        Label("编辑", systemImage: "pencil")
                                    }
                                    .tint(.blue)
                                }
                                if record.status == 1, auth.can("flow_out_delete") {
                                    Button(role: .destructive) {
                                        Task { await delete(record) }
                                    } label: {
                                        Label("删除", systemImage: "trash")
                                    }
                                }
                                if record.status == 1, auth.can("flow_return_add") {
                                    Button {
                                        returningFlow = record
                                    } label: {
                                        Label("返回登记", systemImage: "arrow.uturn.backward")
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
        .navigationTitle("寄出登记")
        .searchable(
            text: $store.filters.flowNumber,
            placement: .navigationBarDrawer(displayMode: .always),
            prompt: "流转编号 / 序列号 / 客户"
        )
        .onSubmit(of: .search) {
            Task { await store.load() }
        }
        .onChange(of: store.filters.flowNumber) { _ in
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

                    if auth.can("flow_out_add") {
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
            FlowOutFilterView(filters: store.filters) { filters in
                store.filters = filters
                Task { await store.load() }
            }
        }
        .sheet(isPresented: $showForm) {
            FlowOutFormView(mode: .create) {
                Task { await store.load() }
            }
        }
        .sheet(item: $editing) { record in
            FlowOutFormView(mode: .edit(record)) {
                Task { await store.load() }
            }
        }
        .sheet(item: $returningFlow) { record in
            FlowReturnFormView(presetFlowOutID: record.id) {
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

    private func delete(_ record: FlowOutRecord) async {
        do {
            try await APIClient.shared.deleteFlowOut(id: record.id)
            await store.load()
        } catch {
            actionError = error.localizedDescription
        }
    }
}

struct FlowOutRowView: View {
    let record: FlowOutRecord

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline) {
                Text(record.flowNumber)
                    .font(.headline)
                Spacer()
                StatusBadge(text: record.statusText, color: record.status == 1 ? .orange : .green)
            }

            HStack(spacing: 6) {
                Text(record.productcategoryName ?? "-")
                Text("·")
                Text(record.productModel ?? "-")
                Text("·")
                Text(record.archiveSerial ?? "-")
            }
            .font(.caption)
            .foregroundColor(.secondary)
            .lineLimit(1)

            HStack(spacing: 8) {
                Text(record.customerName ?? "未知客户")
                Text("寄出 \(record.shipDate)")
            }
            .font(.caption2)
            .foregroundColor(.secondary)

            if let situation = record.situation, !situation.isEmpty {
                Text(situation)
                    .font(.caption2)
                    .foregroundColor(.secondary)
                    .lineLimit(2)
            }
        }
        .padding(.vertical, 4)
    }
}

struct FlowOutFilterView: View {
    @Environment(\.dismiss) private var dismiss
    let original: FlowOutFilters
    let onApply: (FlowOutFilters) -> Void

    @State private var useDateRange: Bool
    @State private var startDate: Date
    @State private var endDate: Date
    @State private var flowNumber: String
    @State private var customerName: String
    @State private var status: Int?

    init(filters: FlowOutFilters, onApply: @escaping (FlowOutFilters) -> Void) {
        original = filters
        self.onApply = onApply
        let now = Date()
        _useDateRange = State(initialValue: filters.startDate != nil && filters.endDate != nil)
        _startDate = State(initialValue: filters.startDate ?? now)
        _endDate = State(initialValue: filters.endDate ?? now)
        _flowNumber = State(initialValue: filters.flowNumber)
        _customerName = State(initialValue: filters.customerName)
        _status = State(initialValue: filters.status)
    }

    var body: some View {
        NavigationView {
            Form {
                Section("检索条件") {
                    Toggle("按寄出日期", isOn: $useDateRange)
                    if useDateRange {
                        DatePicker("开始", selection: $startDate, displayedComponents: .date)
                        DatePicker("结束", selection: $endDate, displayedComponents: .date)
                    }
                    TextField("流转编号", text: $flowNumber)
                    TextField("客户名称", text: $customerName)
                    Picker("流转状态", selection: $status) {
                        Text("全部").tag(Int?.none)
                        Text("在客户处").tag(Int?.some(1))
                        Text("已返回").tag(Int?.some(2))
                    }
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
                        useDateRange = false
                        flowNumber = ""
                        customerName = ""
                        status = nil
                    }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("应用") {
                        onApply(FlowOutFilters(
                            startDate: useDateRange ? startDate : nil,
                            endDate: useDateRange ? endDate : nil,
                            flowNumber: flowNumber,
                            customerName: customerName,
                            status: status
                        ))
                        dismiss()
                    }
                }
            }
        }
        .navigationViewStyle(.stack)
    }
}

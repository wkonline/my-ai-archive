import SwiftUI

struct FlowReturnListView: View {
    @EnvironmentObject private var auth: AuthStore
    @StateObject private var store = FlowReturnListStore()

    @State private var showFilters = false
    @State private var showForm = false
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
                    Image(systemName: "arrow.uturn.backward")
                        .font(.system(size: 34))
                        .foregroundColor(.secondary)
                    Text(store.filters.isActive ? "没有符合条件的返回记录" : "暂无返回记录")
                        .foregroundColor(.secondary)
                }
                .frame(maxWidth: .infinity)
                .padding(.vertical, 50)
            } else {
                Section {
                    ForEach(store.records) { record in
                        FlowReturnRowView(record: record)
                            .onAppear {
                                Task { await store.loadMoreIfNeeded(current: record) }
                            }
                            .swipeActions(edge: .trailing, allowsFullSwipe: false) {
                                if auth.can("flow_return_delete") {
                                    Button(role: .destructive) {
                                        Task { await delete(record) }
                                    } label: {
                                        Label("删除", systemImage: "trash")
                                    }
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
        .navigationTitle("返回登记")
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

                    if auth.can("flow_return_add") {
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
            FlowReturnFilterView(filters: store.filters) { filters in
                store.filters = filters
                Task { await store.load() }
            }
        }
        .sheet(isPresented: $showForm) {
            FlowReturnFormView(presetFlowOutID: nil) {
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

    private func delete(_ record: FlowReturnRecord) async {
        do {
            try await APIClient.shared.deleteFlowReturn(id: record.id)
            await store.load()
        } catch {
            actionError = error.localizedDescription
        }
    }
}

struct FlowReturnRowView: View {
    let record: FlowReturnRecord

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline) {
                Text(record.flowNumber ?? "—")
                    .font(.headline)
                Spacer()
                StatusBadge(text: record.resultText, color: record.resultStatus == 2 ? .red : .green)
            }

            HStack(spacing: 6) {
                Text(record.productcategoryName ?? "-")
                Text("·")
                Text(record.snapshotModel ?? "-")
                Text("·")
                Text(record.snapshotSerial ?? "-")
            }
            .font(.caption)
            .foregroundColor(.secondary)
            .lineLimit(1)

            HStack(spacing: 8) {
                Text(record.customerName ?? "未知客户")
                Text("返回 \(record.actualReturnDate ?? "-")")
                StatusBadge(text: record.isBoardSwapped ? "换板" : "原板",
                            color: record.isBoardSwapped ? .orange : .gray)
            }
            .font(.caption2)
            .foregroundColor(.secondary)

            if let service = record.serviceNumber, !service.isEmpty {
                Text("售后单 \(service)")
                    .font(.caption2)
                    .foregroundColor(.blue)
            }
        }
        .padding(.vertical, 4)
    }
}

struct FlowReturnFilterView: View {
    @Environment(\.dismiss) private var dismiss
    let original: FlowReturnFilters
    let onApply: (FlowReturnFilters) -> Void

    @State private var useDateRange: Bool
    @State private var startDate: Date
    @State private var endDate: Date
    @State private var flowNumber: String
    @State private var customerName: String

    init(filters: FlowReturnFilters, onApply: @escaping (FlowReturnFilters) -> Void) {
        original = filters
        self.onApply = onApply
        let now = Date()
        _useDateRange = State(initialValue: filters.startDate != nil && filters.endDate != nil)
        _startDate = State(initialValue: filters.startDate ?? now)
        _endDate = State(initialValue: filters.endDate ?? now)
        _flowNumber = State(initialValue: filters.flowNumber)
        _customerName = State(initialValue: filters.customerName)
    }

    var body: some View {
        NavigationView {
            Form {
                Section("检索条件") {
                    Toggle("按返回日期", isOn: $useDateRange)
                    if useDateRange {
                        DatePicker("开始", selection: $startDate, displayedComponents: .date)
                        DatePicker("结束", selection: $endDate, displayedComponents: .date)
                    }
                    TextField("流转编号", text: $flowNumber)
                    TextField("客户名称", text: $customerName)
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
                    }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("应用") {
                        onApply(FlowReturnFilters(
                            startDate: useDateRange ? startDate : nil,
                            endDate: useDateRange ? endDate : nil,
                            flowNumber: flowNumber,
                            customerName: customerName
                        ))
                        dismiss()
                    }
                }
            }
        }
        .navigationViewStyle(.stack)
    }
}

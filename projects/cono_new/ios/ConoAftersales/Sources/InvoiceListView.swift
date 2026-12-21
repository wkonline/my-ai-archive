import SwiftUI

struct InvoiceListView: View {
    @EnvironmentObject private var auth: AuthStore
    @StateObject private var store = InvoiceListStore()

    @State private var showFilters = false
    @State private var showForm = false
    @State private var editingRecord: InvoiceRecord?
    @State private var searchTask: Task<Void, Never>?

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
                    Image(systemName: "doc.plaintext")
                        .font(.system(size: 34))
                        .foregroundColor(.secondary)
                    Text(store.filters.isActive ? "没有符合条件的发票" : "暂无发票记录")
                        .foregroundColor(.secondary)
                }
                .frame(maxWidth: .infinity)
                .padding(.vertical, 50)
            } else {
                Section {
                    ForEach(store.records) { record in
                        InvoiceRowView(record: record)
                            .contentShape(Rectangle())
                            .onTapGesture {
                                if auth.can("invoice_edit") {
                                    editingRecord = record
                                }
                            }
                            .swipeActions(edge: .trailing, allowsFullSwipe: false) {
                                if auth.can("invoice_delete") {
                                    Button(role: .destructive) {
                                        Task { await delete(record) }
                                    } label: {
                                        Label("删除", systemImage: "trash")
                                    }
                                }
                                if auth.can("invoice_edit") {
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
        .centeredNavTitle("发票登记")
        .searchable(
            text: $store.filters.keyword,
            placement: .navigationBarDrawer(displayMode: .always),
            prompt: "客户名称 / 合同编号 / 发票号"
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

                    if auth.can("invoice_add") || auth.can("invoice_create") {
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
            InvoiceFilterView(filters: store.filters) { filters in
                store.filters = filters
                Task { await store.load() }
            }
        }
        .sheet(isPresented: $showForm) {
            InvoiceFormView(mode: .create) {
                Task { await store.load() }
            }
        }
        .sheet(item: $editingRecord) { record in
            InvoiceFormView(mode: .edit(record)) {
                Task { await store.load() }
            }
        }
        .alert("提示", isPresented: Binding(
            get: { store.errorMessage != nil },
            set: { if !$0 { store.errorMessage = nil } }
        )) {
            Button("好", role: .cancel) {}
        } message: {
            Text(store.errorMessage ?? "")
        }
        .onAppear {
            if store.records.isEmpty {
                Task { await store.load() }
            }
        }
    }

    private func delete(_ record: InvoiceRecord) async {
        do {
            try await APIClient.shared.deleteInvoice(id: record.id)
            await store.load()
        } catch {
            store.errorMessage = error.localizedDescription
        }
    }
}

struct InvoiceRowView: View {
    let record: InvoiceRecord

    var body: some View {
        VStack(alignment: .leading, spacing: 7) {
            HStack(alignment: .firstTextBaseline) {
                Text(record.customerName ?? "-")
                    .font(.headline)
                    .lineLimit(1)
                Spacer()
                Text("¥\(Money.string(record.amount, decimals: true))")
                    .font(.headline)
                    .foregroundColor(.orange)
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

            HStack {
                Text("发票号：\(record.invoiceNumber)")
                    .font(.caption2)
                    .foregroundColor(.secondary)
                    .lineLimit(1)
                Spacer()
                if let man = record.invoiceManName, !man.isEmpty {
                    Text(man)
                        .font(.caption2)
                        .foregroundColor(.secondary)
                }
            }

            HStack {
                Text("剩余未开发票")
                    .font(.caption2)
                    .foregroundColor(.secondary)
                Spacer()
                Text("¥\(Money.string(record.contractUninvoicedAmount ?? 0, decimals: true))")
                    .font(.caption)
                    .fontWeight(.semibold)
                    .foregroundColor((record.contractUninvoicedAmount ?? 0) > 0 ? .orange : .green)
            }
        }
        .padding(.vertical, 5)
    }
}

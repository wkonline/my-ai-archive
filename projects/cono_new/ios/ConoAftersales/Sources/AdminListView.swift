import SwiftUI

struct AdminListView: View {
    let module: AdminModule
    @StateObject private var store: AdminListStore

    init(module: AdminModule) {
        self.module = module
        _store = StateObject(wrappedValue: AdminListStore(module: module))
    }

    var body: some View {
        Group {
            if module == .company {
                CompanyInfoView()
            } else if module == .accounts {
                AccountsView()
            } else {
                content
            }
        }
        .navigationTitle(module.title)
        .navigationBarTitleDisplayMode(.inline)
    }

    private var content: some View {
        List {
            if let errorMessage = store.errorMessage {
                Section {
                    Text(errorMessage)
                        .font(.subheadline)
                        .foregroundColor(.red)
                }
            }

            if store.records.isEmpty && !store.isLoading {
                Text("暂无数据")
                    .foregroundColor(.secondary)
                    .frame(maxWidth: .infinity, alignment: .center)
                    .padding(.vertical, 30)
            } else {
                ForEach(store.records) { record in
                    NavigationLink {
                        AdminRecordDetailView(module: module, record: record)
                    } label: {
                        row(record)
                    }
                }

                if store.records.count < store.total {
                    Button {
                        Task { await store.loadMore() }
                    } label: {
                        HStack {
                            Spacer()
                            if store.isLoading {
                                ProgressView()
                            } else {
                                Text("加载更多（\(store.records.count)/\(store.total)）")
                            }
                            Spacer()
                        }
                    }
                }
            }
        }
        .listStyle(.plain)
        .searchable(text: $store.keyword, prompt: module.searchPrompt)
        .onSubmit(of: .search) {
            Task { await store.search() }
        }
        .refreshable {
            await store.search()
        }
        .task {
            await store.loadIfNeeded()
        }
    }

    private func row(_ record: AdminRecord) -> some View {
        VStack(alignment: .leading, spacing: 5) {
            Text(primaryText(record))
                .font(.headline)
                .lineLimit(1)

            let subtitle = module.columns.dropFirst().compactMap { column -> String? in
                let value = displayValue(record, column: column)
                guard value != "-" else { return nil }
                return "\(column.title)：\(value)"
            }.joined(separator: "  ")

            if !subtitle.isEmpty {
                Text(subtitle)
                    .font(.caption)
                    .foregroundColor(.secondary)
                    .lineLimit(2)
            }
        }
        .padding(.vertical, 3)
    }

    private func displayValue(_ record: AdminRecord, column: AdminColumn) -> String {
        let raw = record.values[column.key]
        if column.key == "permissions", let list = raw as? [Any] {
            return "\(list.count) 项"
        }
        if column.key == "menus", let list = raw as? [Any] {
            return "\(list.count) 个栏目"
        }
        return AdminValueFormatter.string(raw)
    }

    private func primaryText(_ record: AdminRecord) -> String {
        if let first = module.columns.first {
            let value = record.string(first.key)
            if value != "-" { return value }
        }
        if let name = record.values["name"] as? String, !name.isEmpty { return name }
        if let title = record.values["title"] as? String, !title.isEmpty { return title }
        return module.title
    }
}

struct AdminRecordDetailView: View {
    let module: AdminModule
    let record: AdminRecord

    var body: some View {
        List {
            ForEach(module.detailKeys(for: record), id: \.self) { key in
                if let value = record.values[key], !(value is NSNull) {
                    VStack(alignment: .leading, spacing: 4) {
                        Text(detailLabel(for: key))
                            .font(.caption)
                            .foregroundColor(.secondary)
                        detailValue(key: key, value: value)
                            .font(.subheadline)
                    }
                    .padding(.vertical, 3)
                }
            }
        }
        .navigationTitle(module.title)
        .navigationBarTitleDisplayMode(.inline)
    }

    @ViewBuilder
    private func detailValue(key: String, value: Any) -> some View {
        if key == "permissions", let list = value as? [Any] {
            Text("\(list.count) 项")
        } else if key == "menus", let list = value as? [Any] {
            Text("\(list.count) 个栏目")
        } else {
            Text(AdminValueFormatter.string(value))
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    private func detailLabel(for key: String) -> String {
        if module == .company && key == "company_name" { return "公司名称" }
        return AdminFieldLabels.label(key)
    }
}

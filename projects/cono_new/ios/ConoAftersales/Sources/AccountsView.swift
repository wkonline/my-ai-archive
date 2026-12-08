import SwiftUI

struct AccountsView: View {
    private enum AccountsTab: String, CaseIterable, Identifiable, Hashable {
        case invoiced
        case uninvoiced

        var id: String { rawValue }

        var title: String {
            switch self {
            case .invoiced: return "开票未付款"
            case .uninvoiced: return "未开票未付款"
            }
        }

        var key: String {
            switch self {
            case .invoiced: return "invoiced_unpaid"
            case .uninvoiced: return "uninvoiced_unpaid"
            }
        }

        var countKey: String {
            switch self {
            case .invoiced: return "invoiced_unpaid_count"
            case .uninvoiced: return "uninvoiced_unpaid_count"
            }
        }

        var balanceTitle: String {
            switch self {
            case .invoiced: return "开票应收余额"
            case .uninvoiced: return "未开票应收余额"
            }
        }

        var balanceKey: String {
            switch self {
            case .invoiced: return "total_invoiced_outstanding"
            case .uninvoiced: return "total_uninvoiced_outstanding"
            }
        }

        var sectionTitle: String { "\(title)合同" }
    }

    @State private var data: [String: Any] = [:]
    @State private var isLoading = false
    @State private var errorMessage: String?
    @State private var keyword = ""
    @State private var selectedTab: AccountsTab = .invoiced

    var body: some View {
        List {
            if let errorMessage {
                Section {
                    Text(errorMessage)
                        .foregroundColor(.red)
                        .font(.subheadline)
                }
            }

            Section {
                Picker("应收类型", selection: $selectedTab) {
                    ForEach(AccountsTab.allCases) { tab in
                        Text("\(tab.title) \(intValue(tab.countKey))").tag(tab)
                    }
                }
                .pickerStyle(.segmented)
            }

            Section {
                HStack {
                    Text(selectedTab.balanceTitle)
                    Spacer()
                    Text(money(selectedTab.balanceKey))
                        .fontWeight(.semibold)
                        .foregroundColor(.blue)
                }
            }

            contractSection(
                title: selectedTab.sectionTitle,
                key: selectedTab.key,
                count: intValue(selectedTab.countKey)
            )
        }
        .listStyle(.insetGrouped)
        .navigationTitle("应收应付")
        .navigationBarTitleDisplayMode(.inline)
        .searchable(text: $keyword, prompt: "搜索客户名称")
        .onSubmit(of: .search) {
            Task { await load() }
        }
        .refreshable {
            await load()
        }
        .task {
            await load()
        }
    }

    @ViewBuilder
    private func contractSection(title: String, key: String, count: Int) -> some View {
        let items = records(key)
        Section("\(title)（\(count) 单）") {
            if items.isEmpty {
                Text("暂无数据")
                    .foregroundColor(.secondary)
            } else {
                ForEach(Array(items.enumerated()), id: \.offset) { _, item in
                    VStack(alignment: .leading, spacing: 5) {
                        HStack {
                            Text(string(item["contract_number"]))
                                .font(.headline)
                            Spacer()
                            Text("¥\(numberText(item["outstanding_balance"]))")
                                .font(.subheadline)
                                .foregroundColor(.red)
                        }
                        Text(string(item["customer_name"]))
                            .font(.subheadline)
                        HStack(spacing: 12) {
                            Text("合同 ¥\(numberText(item["total_price"]))")
                            Text("已开票 ¥\(numberText(item["invoiced_amount"]))")
                            Text("已回款 ¥\(numberText(item["collected_amount"]))")
                        }
                        .font(.caption2)
                        .foregroundColor(.secondary)
                    }
                    .padding(.vertical, 3)
                }
            }
        }
    }

    private func load() async {
        guard !isLoading else { return }
        isLoading = true
        errorMessage = nil
        var query: [URLQueryItem] = []
        let text = keyword.trimmingCharacters(in: .whitespacesAndNewlines)
        if !text.isEmpty {
            query.append(URLQueryItem(name: "customer_name", value: text))
        }
        do {
            let json = try await APIClient.shared.adminJSON(path: "contract/ar/", query: query)
            data = (json as? [String: Any]) ?? [:]
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private func records(_ key: String) -> [[String: Any]] {
        data[key] as? [[String: Any]] ?? []
    }

    private func intValue(_ key: String) -> Int {
        if let value = data[key] as? Int { return value }
        if let value = data[key] as? NSNumber { return value.intValue }
        if let value = data[key] as? String { return Int(value) ?? 0 }
        return 0
    }

    private func money(_ key: String) -> String {
        "¥\(numberText(data[key]))"
    }

    private func numberText(_ value: Any?) -> String {
        let number: Double
        if let value = value as? Double {
            number = value
        } else if let value = value as? Int {
            number = Double(value)
        } else if let value = value as? NSNumber {
            number = value.doubleValue
        } else if let text = value as? String, let parsed = Double(text) {
            number = parsed
        } else {
            number = 0
        }
        return String(format: "%.2f", number)
    }

    private func string(_ value: Any?) -> String {
        guard let value, !(value is NSNull) else { return "-" }
        if let text = value as? String { return text.isEmpty ? "-" : text }
        return AdminValueFormatter.string(value)
    }
}

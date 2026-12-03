import SwiftUI

struct ContractFilterView: View {
    @Environment(\.dismiss) private var dismiss

    @State private var draft: ContractFilters
    @State private var useDate: Bool
    @State private var startDate: Date
    @State private var endDate: Date

    let onApply: (ContractFilters) -> Void

    init(filters: ContractFilters, onApply: @escaping (ContractFilters) -> Void) {
        _draft = State(initialValue: filters)
        _useDate = State(initialValue: filters.startDate != nil && filters.endDate != nil)
        _startDate = State(initialValue: filters.startDate ?? Calendar.current.date(byAdding: .month, value: -1, to: Date()) ?? Date())
        _endDate = State(initialValue: filters.endDate ?? Date())
        self.onApply = onApply
    }

    var body: some View {
        NavigationView {
            Form {
                Section("合同日期") {
                    Toggle("按日期筛选", isOn: $useDate)
                    if useDate {
                        DatePicker("开始日期", selection: $startDate, displayedComponents: .date)
                        DatePicker("结束日期", selection: $endDate, in: startDate..., displayedComponents: .date)
                    }
                }

                Section("状态") {
                    Picker("状态", selection: $draft.status) {
                        ForEach(ContractStatusFilter.allCases) { item in
                            Text(item.title).tag(item)
                        }
                    }
                }

                Section("检索") {
                    TextField("客户名称 / 合同编号", text: $draft.keyword)
                        .autocapitalization(.none)
                        .disableAutocorrection(true)
                }

                Section {
                    Button("清空筛选") {
                        let empty = ContractFilters()
                        draft = empty
                        useDate = false
                        onApply(empty)
                        dismiss()
                    }
                }
            }
            .navigationTitle("筛选合同")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("取消") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("应用") { apply() }
                }
            }
        }
        .navigationViewStyle(.stack)
    }

    private func apply() {
        var result = draft
        if useDate {
            result.startDate = startDate
            result.endDate = endDate
        } else {
            result.startDate = nil
            result.endDate = nil
        }
        onApply(result)
        dismiss()
    }
}

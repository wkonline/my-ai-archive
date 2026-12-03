import SwiftUI

struct PlanFilterView: View {
    @Environment(\.dismiss) private var dismiss

    @State private var draft: PlanFilters
    @State private var useDate: Bool
    @State private var startDate: Date
    @State private var endDate: Date

    let onApply: (PlanFilters) -> Void

    init(filters: PlanFilters, onApply: @escaping (PlanFilters) -> Void) {
        _draft = State(initialValue: filters)
        _useDate = State(initialValue: filters.startDate != nil && filters.endDate != nil)
        _startDate = State(initialValue: filters.startDate ?? Calendar.current.date(byAdding: .month, value: -1, to: Date()) ?? Date())
        _endDate = State(initialValue: filters.endDate ?? Date())
        self.onApply = onApply
    }

    var body: some View {
        NavigationView {
            Form {
                Section("生效日期") {
                    Toggle("按日期筛选", isOn: $useDate)
                    if useDate {
                        DatePicker("开始日期", selection: $startDate, in: ...Date(), displayedComponents: .date)
                        DatePicker("结束日期", selection: $endDate, in: startDate...Date(), displayedComponents: .date)
                    }
                }

                Section("生产状态") {
                    Picker("状态", selection: $draft.status) {
                        Text("全部").tag(Int?.none)
                        Text("待排产").tag(Optional(1))
                        Text("生产中").tag(Optional(2))
                        Text("部分完成").tag(Optional(4))
                        Text("已完成").tag(Optional(3))
                    }
                }

                Section("其他条件") {
                    TextField("项目编号 / 合同号", text: $draft.contractNumber)
                        .autocapitalization(.none)
                        .disableAutocorrection(true)
                    TextField("产品名称 / 型号", text: $draft.keyword)
                        .autocapitalization(.none)
                        .disableAutocorrection(true)
                }

                Section {
                    Button("清空筛选") {
                        let empty = PlanFilters()
                        draft = empty
                        useDate = false
                        onApply(empty)
                        dismiss()
                    }
                }
            }
            .navigationTitle("筛选生产计划")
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

import SwiftUI

struct CollectionFilterView: View {
    @Environment(\.dismiss) private var dismiss

    @State private var draft: CollectionFilters
    @State private var useStart: Bool
    @State private var useEnd: Bool
    @State private var startDate: Date
    @State private var endDate: Date

    let onApply: (CollectionFilters) -> Void

    init(filters: CollectionFilters, onApply: @escaping (CollectionFilters) -> Void) {
        _draft = State(initialValue: filters)
        _useStart = State(initialValue: filters.startDate != nil)
        _useEnd = State(initialValue: filters.endDate != nil)
        _startDate = State(initialValue: filters.startDate ?? Calendar.current.date(byAdding: .month, value: -1, to: Date()) ?? Date())
        _endDate = State(initialValue: filters.endDate ?? Date())
        self.onApply = onApply
    }

    var body: some View {
        NavigationView {
            Form {
                Section("回款日期") {
                    Toggle("开始日期", isOn: $useStart)
                    if useStart {
                        DatePicker("开始", selection: $startDate, displayedComponents: .date)
                    }
                    Toggle("结束日期", isOn: $useEnd)
                    if useEnd {
                        DatePicker("结束", selection: $endDate, displayedComponents: .date)
                    }
                }

                Section("检索") {
                    TextField("客户名称 / 合同编号", text: $draft.keyword)
                        .autocapitalization(.none)
                        .disableAutocorrection(true)
                }

                Section {
                    Button("清空筛选") {
                        let empty = CollectionFilters()
                        draft = empty
                        useStart = false
                        useEnd = false
                        onApply(empty)
                        dismiss()
                    }
                }
            }
            .navigationTitle("筛选回款")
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
        result.startDate = useStart ? startDate : nil
        result.endDate = useEnd ? endDate : nil
        onApply(result)
        dismiss()
    }
}

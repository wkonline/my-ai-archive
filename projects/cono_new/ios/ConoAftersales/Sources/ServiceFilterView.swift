import SwiftUI

struct ServiceFilterView: View {
    @Environment(\.dismiss) private var dismiss

    @State private var draft: ServiceFilters
    @State private var useDate: Bool
    @State private var startDate: Date
    @State private var endDate: Date

    let onApply: (ServiceFilters) -> Void

    init(filters: ServiceFilters, onApply: @escaping (ServiceFilters) -> Void) {
        _draft = State(initialValue: filters)
        _useDate = State(initialValue: filters.startDate != nil && filters.endDate != nil)
        _startDate = State(initialValue: filters.startDate ?? Calendar.current.date(byAdding: .day, value: -30, to: Date()) ?? Date())
        _endDate = State(initialValue: filters.endDate ?? Date())
        self.onApply = onApply
    }

    var body: some View {
        NavigationView {
            Form {
                Section {
                    Toggle("按接收日期筛选", isOn: $useDate)
                    if useDate {
                        DatePicker("开始日期", selection: $startDate, in: ...Date(), displayedComponents: .date)
                        DatePicker("结束日期", selection: $endDate, in: startDate...Date(), displayedComponents: .date)
                    }
                }

                Section("其他条件") {
                    TextField("客户名称", text: $draft.customerName)
                        .autocapitalization(.none)
                        .disableAutocorrection(true)
                    TextField("型号 / 产品名称", text: $draft.keyword)
                        .autocapitalization(.none)
                        .disableAutocorrection(true)
                }

                Section {
                    Button("清空筛选") {
                        let empty = ServiceFilters()
                        draft = empty
                        useDate = false
                        onApply(empty)
                        dismiss()
                    }
                }
            }
            .navigationTitle("筛选")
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
        draft = result
        onApply(result)
        dismiss()
    }
}

import SwiftUI

struct FlowFilterView: View {
    @Environment(\.dismiss) private var dismiss

    @State private var draft: FlowFilters
    @State private var useStart: Bool
    @State private var useEnd: Bool
    @State private var startDate: Date
    @State private var endDate: Date
    @State private var statusFilter: ArchiveStatusFilter = .all

    let onApply: (FlowFilters) -> Void
    let showsStatus: Bool

    init(
        filters: FlowFilters,
        showsStatus: Bool = true,
        onApply: @escaping (FlowFilters) -> Void
    ) {
        _draft = State(initialValue: filters)
        _useStart = State(initialValue: filters.startDate != nil)
        _useEnd = State(initialValue: filters.endDate != nil)
        _startDate = State(initialValue: filters.startDate ?? Calendar.current.date(byAdding: .month, value: -3, to: Date()) ?? Date())
        _endDate = State(initialValue: filters.endDate ?? Date())
        self.showsStatus = showsStatus
        self.onApply = onApply
    }

    var body: some View {
        NavigationView {
            Form {
                Section("日期范围") {
                    Toggle("开始日期", isOn: $useStart)
                    if useStart {
                        DatePicker("开始", selection: $startDate, in: ...Date(), displayedComponents: .date)
                    }
                    Toggle("结束日期", isOn: $useEnd)
                    if useEnd {
                        if useStart {
                            DatePicker("结束", selection: $endDate, in: startDate...Date(), displayedComponents: .date)
                        } else {
                            DatePicker("结束", selection: $endDate, in: ...Date(), displayedComponents: .date)
                        }
                    }
                }

                if showsStatus {
                    Section("状态筛选") {
                        Picker("状态", selection: $statusFilter) {
                            ForEach(ArchiveStatusFilter.allCases) { f in Text(f.title).tag(f) }
                        }
                    }
                }

                Section("关键字") {
                    TextField("流转编号 / 序列号 / 客户", text: $draft.keyword)
                        .autocapitalization(.none)
                        .disableAutocorrection(true)
                }

                Section {
                    Button("清空筛选") {
                        let empty = FlowFilters()
                        draft = empty
                        useStart = false
                        useEnd = false
                        statusFilter = .all
                        onApply(empty)
                        dismiss()
                    }
                    .foregroundStyle(.red)
                }
            }
            .navigationTitle("筛选流转")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("取消") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) { Button("应用") { apply() } }
            }
        }
        .navigationViewStyle(.stack)
    }

    private func apply() {
        var result = draft
        result.startDate = useStart ? startDate : nil
        result.endDate = useEnd ? endDate : nil
        result.status = statusFilter.rawValue == 0 ? nil : statusFilter.rawValue
        onApply(result)
        dismiss()
    }
}

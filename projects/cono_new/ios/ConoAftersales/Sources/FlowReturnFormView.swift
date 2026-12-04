import SwiftUI

struct FlowReturnFormView: View {
    let onSaved: () async -> Void

    @Environment(\.dismiss) private var dismiss
    @StateObject private var pendingStore = PendingFlowOutStore()

    @State private var selectedFlowOutID: Int?
    @State private var actualReturnDate = Date()
    @State private var isBoardSwapped = false
    @State private var newSerialNumber = ""
    @State private var resultStatus = 1
    @State private var errorMessage: String?

    var body: some View {
        NavigationView {
            Form {
                Section("待返回流转单") {
                    if pendingStore.isLoading {
                        HStack {
                            Spacer()
                            ProgressView("加载中…")
                            Spacer()
                        }
                    } else if pendingStore.items.isEmpty {
                        Text("暂无在客户处的流转单")
                            .foregroundColor(.secondary)
                    } else {
                        Picker("流转编号", selection: $selectedFlowOutID) {
                            Text("请选择").tag(nil as Int?)
                            ForEach(pendingStore.items) { item in
                                Text("\(item.flowNumber) — \(item.serialNumber)").tag(item.id as Int?)
                            }
                        }
                        if let selected = selectedPending {
                            HStack {
                                Text("客户")
                                    .foregroundColor(.secondary)
                                Spacer()
                                Text(selected.customerName ?? "-")
                            }
                            HStack {
                                Text("型号")
                                    .foregroundColor(.secondary)
                                Spacer()
                                Text(selected.productModel ?? "-")
                            }
                        }
                    }
                }

                Section("返回信息") {
                    DatePicker("实际返回日期", selection: $actualReturnDate, displayedComponents: .date)
                    Toggle("是否换板", isOn: $isBoardSwapped)
                    if isBoardSwapped {
                        TextField("新板序列号", text: $newSerialNumber)
                            .autocapitalization(.none)
                            .disableAutocorrection(true)
                    }
                    Picker("返回后状态", selection: $resultStatus) {
                        Text("公司库存").tag(1)
                        Text("维修中").tag(2)
                    }
                }
            }
            .navigationTitle("新建返回登记")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("取消") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("保存") { Task { await save() } }
                }
            }
            .alert("提示", isPresented: .constant(errorMessage != nil)) {
                Button("好", role: .cancel) { errorMessage = nil }
            } message: {
                Text(errorMessage ?? "")
            }
        }
        .navigationViewStyle(.stack)
    }

    private var selectedPending: FlowPendingOption? {
        pendingStore.items.first { $0.id == selectedFlowOutID }
    }

    private func save() async {
        guard let selectedFlowOutID else {
            errorMessage = "请选择要返回的流转单"
            return
        }
        let serial = newSerialNumber.trimmingCharacters(in: .whitespacesAndNewlines)
        if isBoardSwapped && serial.isEmpty {
            errorMessage = "换板时必须填写新板序列号"
            return
        }

        let payload = FlowReturnPayload(
            flowOut: selectedFlowOutID,
            actualReturnDate: DateOnly.string(from: actualReturnDate),
            isBoardSwapped: isBoardSwapped,
            newProductcategory: nil,
            newProduct: nil,
            newHandler: nil,
            newSerialNumber: isBoardSwapped ? serial : nil,
            resultStatus: resultStatus
        )

        do {
            _ = try await APIClient.shared.createFlowReturn(payload: payload)
            await onSaved()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
    }
}

@MainActor
private final class PendingFlowOutStore: ObservableObject {
    @Published var items: [FlowPendingOption] = []
    @Published var isLoading = true

    init() {
        Task { await load() }
    }

    func load() async {
        defer { isLoading = false }
        do {
            items = try await APIClient.shared.pendingFlowOuts()
        } catch {
            items = []
        }
    }
}

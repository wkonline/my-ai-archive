import SwiftUI

struct FlowOutFormView: View {
    let onSaved: () async -> Void
    @Environment(\.dismiss) private var dismiss

    @StateObject private var archives = ArchivePickerSource()
    @State private var selectedArchive: Int?
    @State private var selectedCustomer: Customer?
    @State private var showCustomerPicker = false
    @State private var customerAddress = ""
    @State private var contactName = ""
    @State private var contactPhone = ""
    @State private var shipDate: Date = Date()
    @State private var expressCompany = ""
    @State private var expressNumber = ""
    @State private var expectedReturnDate: Date?
    @State private var situation = ""
    @State private var errorMessage: String?
    @State private var nextNumber = ""

    var body: some View {
        NavigationView {
            Form {
                Section("产品档案") {
                    if archives.isLoading {
                        ProgressView()
                    } else if archives.items.isEmpty {
                        Text("暂无可用档案（公司库存且启用的）")
                            .foregroundColor(.secondary)
                    } else {
                        Picker("选择档案", selection: $selectedArchive) {
                            Text("请选择").tag(nil as Int?)
                            ForEach(archives.items) { a in
                                Text("\(a.serialNumber) — \(a.productModel ?? "")").tag(a.id as Int?)
                            }
                        }
                    }
                }

                Section("客户信息") {
                    Button {
                        showCustomerPicker = true
                    } label: {
                        HStack {
                            Text("客户")
                                .foregroundColor(.primary)
                            Spacer()
                            Text(selectedCustomer?.companyName ?? "请选择")
                                .foregroundColor(selectedCustomer == nil ? .secondary : .primary)
                        }
                    }
                    TextField("客户地址", text: $customerAddress)
                    TextField("联系人", text: $contactName)
                        .autocapitalization(.none)
                    TextField("联系电话", text: $contactPhone)
                        .keyboardType(.phonePad)
                }

                Section("物流信息") {
                    DatePicker("寄出日期", selection: $shipDate, displayedComponents: .date)
                        .onChange(of: shipDate) { _ in loadNextNumber() }
                    TextField("快递公司", text: $expressCompany)
                    TextField("快递单号", text: $expressNumber)
                    if let ert = expectedReturnDate {
                        DatePicker("预计返回", selection: Binding(get: { ert }, set: { expectedReturnDate = $0 }), displayedComponents: .date)
                    } else {
                        Button("设置预计返回日期") { expectedReturnDate = Calendar.current.date(byAdding: .day, value: 7, to: shipDate) }
                    }
                }

                Section("情况描述") {
                    TextField("寄板缘由", text: $situation)
                        .lineLimit(4)
                }

                if !nextNumber.isEmpty {
                    Section("自动生成的编号") {
                        Text(nextNumber)
                            .font(.system(.body, design: .monospaced))
                    }
                }
            }
            .navigationTitle("新建寄出登记")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("取消") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button("保存") {
                        Task { await save() }
                    }
                }
            }
            .alert("错误", isPresented: .constant(errorMessage != nil)) {
                Button("好", role: .cancel) { errorMessage = nil }
            } message: { Text(errorMessage ?? "") }
            .sheet(isPresented: $showCustomerPicker) {
                CustomerPickerView(
                    selected: Binding(
                        get: { selectedCustomer },
                        set: { selectedCustomer = $0 }
                    ),
                    source: .business
                )
            }
            .onAppear { loadNextNumber() }
        }
        .navigationViewStyle(.stack)
    }

    private func loadNextNumber() {
        Task {
            do {
                nextNumber = try await APIClient.shared.nextFlowOutNumber(shipDate: shipDate)
            } catch {}
        }
    }

    private func save() async {
        guard let archiveID = selectedArchive else { errorMessage = "请选择产品档案"; return }
        guard let customerID = selectedCustomer?.id else { errorMessage = "请选择客户"; return }
        guard !nextNumber.isEmpty else { errorMessage = "无法生成流转编号，请检查网络后重试"; return }

        errorMessage = nil
        do {
            let payload = FlowOutPayload(
                flowNumber: nextNumber,
                archive: archiveID,
                customer: customerID,
                customerAddress: customerAddress.trimmingCharacters(in: .whitespaces).isEmpty ? nil : customerAddress,
                contactName: contactName.trimmingCharacters(in: .whitespaces).isEmpty ? nil : contactName,
                contactPhone: contactPhone.trimmingCharacters(in: .whitespaces).isEmpty ? nil : contactPhone,
                shipDate: DateOnly.string(from: shipDate),
                expressCompany: expressCompany.trimmingCharacters(in: .whitespaces).isEmpty ? nil : expressCompany,
                expressNumber: expressNumber.trimmingCharacters(in: .whitespaces).isEmpty ? nil : expressNumber,
                expectedReturnDate: expectedReturnDate.map { DateOnly.string(from: $0) },
                situation: situation.trimmingCharacters(in: .whitespaces).isEmpty ? nil : situation
            )
            _ = try await APIClient.shared.createFlowOut(payload: payload)
            await onSaved()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
    }
}

@MainActor
private final class ArchivePickerSource: ObservableObject {
    @Published var items: [FlowArchiveOption] = []
    @Published var isLoading = true

    init() { Task { await load() } }

    func load() async {
        defer { isLoading = false }
        do { items = try await APIClient.shared.availableArchives() } catch { print("Archive load error: \(error)") }
    }
}

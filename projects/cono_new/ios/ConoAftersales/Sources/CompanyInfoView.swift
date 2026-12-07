import SwiftUI

struct CompanyInfoView: View {
    private struct Field: Identifiable {
        let id: String
        let title: String
    }

    private let fields: [Field] = [
        Field(id: "company_name", title: "公司名称"),
        Field(id: "company_tax_number", title: "公司税号"),
        Field(id: "company_bank_account", title: "银行账号"),
        Field(id: "company_bank", title: "开户行"),
        Field(id: "company_bank_code", title: "银行行号"),
        Field(id: "company_phone", title: "公司电话"),
        Field(id: "company_address", title: "公司地址"),
        Field(id: "company_fax", title: "公司传真"),
        Field(id: "company_email", title: "公司邮箱"),
        Field(id: "company_website", title: "公司网址")
    ]

    @State private var values: [String: String] = [:]
    @State private var recordID: Int?
    @State private var isLoading = false
    @State private var isSaving = false
    @State private var message: String?
    @State private var isError = false

    var body: some View {
        Form {
            Section {
                ForEach(fields) { field in
                    TextField(field.title, text: binding(field.id))
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                }
            }

            if let message {
                Section {
                    Text(message)
                        .font(.footnote)
                        .foregroundColor(isError ? .red : .green)
                }
            }

            Section {
                Button {
                    Task { await save() }
                } label: {
                    HStack {
                        Spacer()
                        if isSaving {
                            ProgressView()
                        } else {
                            Text("保存")
                        }
                        Spacer()
                    }
                }
                .disabled(isSaving || isLoading)
            }
        }
        .navigationTitle("公司信息")
        .navigationBarTitleDisplayMode(.inline)
        .overlay {
            if isLoading && values.isEmpty {
                ProgressView()
            }
        }
        .task { await load() }
    }

    private func binding(_ key: String) -> Binding<String> {
        Binding(
            get: { values[key] ?? "" },
            set: { values[key] = $0 }
        )
    }

    private func load() async {
        guard values.isEmpty else { return }
        isLoading = true
        defer { isLoading = false }
        do {
            apply(try await fetchRecord())
        } catch {
            message = error.localizedDescription
            isError = true
        }
    }

    private func save() async {
        isSaving = true
        message = nil
        defer { isSaving = false }

        let payload: [String: Any] = fields.reduce(into: [:]) { result, field in
            result[field.id] = values[field.id] ?? ""
        }
        do {
            let path = recordID.map { "company/\($0)/" } ?? "company/"
            let method = recordID == nil ? "POST" : "PUT"
            _ = try await APIClient.shared.adminSend(path: path, method: method, payload: payload)
            message = "保存成功"
            isError = false
            apply(try await fetchRecord())
        } catch {
            message = error.localizedDescription
            isError = true
        }
    }

    private func fetchRecord() async throws -> [String: Any]? {
        let json = try await APIClient.shared.adminJSON(path: "company/")
        if let dict = json as? [String: Any] {
            if let results = dict["results"] as? [[String: Any]] {
                return results.first
            }
            if dict["id"] != nil {
                return dict
            }
        }
        if let list = json as? [[String: Any]] {
            return list.first
        }
        return nil
    }

    private func apply(_ record: [String: Any]?) {
        if let id = record?["id"] as? Int {
            recordID = id
        } else if let id = record?["id"] as? NSNumber {
            recordID = id.intValue
        } else {
            recordID = nil
        }
        values = fields.reduce(into: [:]) { result, field in
            result[field.id] = Self.text(record?[field.id])
        }
    }

    private static func text(_ value: Any?) -> String {
        guard let value, !(value is NSNull) else { return "" }
        if let text = value as? String { return text }
        return String(describing: value)
    }
}

import SwiftUI

struct AdminFormView: View {
    let module: AdminModule
    let record: AdminRecord?
    let onSaved: () -> Void

    @Environment(\.dismiss) private var dismiss
    @EnvironmentObject private var auth: AuthStore

    @State private var text: [String: String] = [:]
    @State private var flags: [String: Bool] = [:]
    @State private var dates: [String: Date] = [:]
    @State private var contacts: [ContactDraft] = []
    @State private var options: [AdminOptionSource: [AdminOption]] = [:]
    @State private var isLoading = true
    @State private var isSaving = false
    @State private var errorMessage: String?

    private var isEditing: Bool { record != nil }
    private var isAdmin: Bool { auth.user?.role == "admin" }

    var body: some View {
        Form {
            Section {
                ForEach(module.fields) { field in
                    fieldRow(field)
                }
            } header: {
                Text(isEditing ? "编辑信息" : "基本信息")
            }

            if module == .product, let record, let productID = record.apiID {
                Section {
                    ProductImagesEditor(productID: productID)
                } header: {
                    Text("产品图片")
                }
            }

            if module == .customer {
                Section {
                    ForEach($contacts) { $contact in
                        contactEditor($contact)
                    }
                    .onDelete { contacts.remove(atOffsets: $0) }
                    Button {
                        contacts.append(ContactDraft(isPrimary: contacts.isEmpty))
                    } label: {
                        Label("添加联系人", systemImage: "plus.circle.fill")
                    }
                } header: {
                    Text("联系人")
                }
            }

            if let errorMessage {
                Section {
                    Text(errorMessage)
                        .font(.subheadline)
                        .foregroundColor(.red)
                }
            }
        }
        .navigationTitle(isEditing ? "编辑\(module.title)" : "新增\(module.title)")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .cancellationAction) {
                Button("取消") { dismiss() }
            }
            ToolbarItem(placement: .confirmationAction) {
                Button {
                    Task { await save() }
                } label: {
                    if isSaving {
                        ProgressView()
                    } else {
                        Text("保存")
                    }
                }
                .disabled(isSaving || isLoading)
            }
        }
        .task { await load() }
        .overlay {
            if isLoading {
                ProgressView("加载中…")
                    .padding(20)
                    .background(Color(.systemBackground).opacity(0.9))
                    .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
            }
        }
    }

    @ViewBuilder
    private func fieldRow(_ field: AdminField) -> some View {
        switch field.kind {
        case .text:
            TextField(field.label, text: binding(field.key))
                .disabled(field.readOnlyOnEdit && isEditing)
        case .secure:
            SecureField(field.label, text: binding(field.key))
        case .multiline:
            VStack(alignment: .leading, spacing: 6) {
                Text(field.label)
                    .font(.caption)
                    .foregroundColor(.secondary)
                TextEditor(text: binding(field.key))
                    .frame(minHeight: 90)
            }
        case .number:
            TextField(field.label, text: binding(field.key))
                .keyboardType(.numberPad)
        case .date:
            DatePicker(field.label, selection: dateBinding(field.key), displayedComponents: .date)
        case .toggle:
            Toggle(field.label, isOn: flagBinding(field.key))
        case .picker:
            Picker(field.label, selection: binding(field.key)) {
                Text("请选择").tag("")
                ForEach(optionsFor(field)) { option in
                    Text(option.label).tag(option.id)
                }
            }
            .disabled(field.key == "role" && !isAdmin)
        }
    }

    private func contactEditor(_ contact: Binding<ContactDraft>) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                TextField("姓名", text: contact.name)
                Toggle("主联系人", isOn: contact.isPrimary)
                    .labelsHidden()
            }
            TextField("电话", text: contact.phone)
                .keyboardType(.phonePad)
            TextField("职务", text: contact.title)
            TextField("备注", text: contact.remark)
        }
        .padding(.vertical, 4)
    }

    private func load() async {
        guard isLoading else { return }
        errorMessage = nil
        await loadOptions()

        if let record,
           let endpoint = module.endpoint,
           let id = record.apiID,
           let json = try? await APIClient.shared.adminJSON(path: endpoint + "\(id)/"),
           let dict = json as? [String: Any] {
            apply(dict)
        } else if let record {
            apply(record.values)
        } else {
            applyDefaults()
        }
        isLoading = false
    }

    private func loadOptions() async {
        let sources = Set(module.fields.compactMap { $0.optionSource })
        for source in sources {
            switch source {
            case .users:
                if let list = try? await APIClient.shared.adminList(path: "user/options/") {
                    options[.users] = list.compactMap { item in
                        guard let id = item["id"] as? Int,
                              let name = item["username"] as? String else { return nil }
                        return AdminOption(id: String(id), label: name, intValue: id)
                    }
                }
            case .departments:
                if let list = try? await APIClient.shared.adminList(path: "department/") {
                    options[.departments] = list.compactMap { item in
                        guard let id = item["id"] as? Int,
                              let title = item["title"] as? String else { return nil }
                        return AdminOption(id: String(id), label: title, intValue: id)
                    }
                }
            case .roles:
                if let list = try? await APIClient.shared.adminList(path: "auth-role/") {
                    options[.roles] = list.compactMap { item in
                        guard let key = item["key"] as? String else { return nil }
                        let name = (item["name"] as? String) ?? key
                        return AdminOption(id: key, label: "\(name)（\(key)）")
                    }
                }
            case .categories:
                if let list = try? await APIClient.shared.adminList(path: "productcategory/") {
                    options[.categories] = list.compactMap { item in
                        guard let id = item["id"] as? Int,
                              let name = item["name"] as? String else { return nil }
                        return AdminOption(id: String(id), label: name, intValue: id)
                    }
                }
            case .warehouses:
                if let list = try? await APIClient.shared.adminList(path: "warehouse/") {
                    options[.warehouses] = list.compactMap { item in
                        guard let id = item["id"] as? Int,
                              let name = item["name"] as? String else { return nil }
                        return AdminOption(id: String(id), label: name, intValue: id)
                    }
                }
            case .plans:
                if let json = try? await APIClient.shared.adminJSON(path: "project-nameplate/options/"),
                   let dict = json as? [String: Any],
                   let projects = dict["projects"] as? [[String: Any]] {
                    var items: [AdminOption] = []
                    for project in projects {
                        let projectNumber = project["project_number"] as? String ?? ""
                        let customer = project["customer_name"] as? String ?? ""
                        for product in project["products"] as? [[String: Any]] ?? [] {
                            guard let planID = product["plan_id"] as? Int else { continue }
                            let name = product["product_name"] as? String ?? ""
                            let model = product["product_model"] as? String ?? ""
                            let label = [projectNumber, customer, name, model]
                                .filter { !$0.isEmpty }.joined(separator: " · ")
                            items.append(AdminOption(
                                id: String(planID), label: label, intValue: planID))
                        }
                    }
                    options[.plans] = items
                }
            }
        }
    }

    private func apply(_ dict: [String: Any]) {
        for field in module.fields {
            switch field.kind {
            case .toggle:
                flags[field.key] = (dict[field.key] as? Bool) ?? false
            case .date:
                if let raw = dict[field.key] as? String, let date = Self.parseDate(raw) {
                    dates[field.key] = date
                }
            default:
                text[field.key] = stringValue(dict[field.key])
            }
        }
        if module == .customer, let list = dict["contacts"] as? [[String: Any]] {
            contacts = list.map { item in
                ContactDraft(
                    serverID: item["id"] as? Int,
                    name: stringValue(item["name"]),
                    phone: stringValue(item["phone"]),
                    title: stringValue(item["title"]),
                    remark: stringValue(item["remark"]),
                    isPrimary: (item["is_primary"] as? Bool) ?? false
                )
            }
        }
    }

    private func applyDefaults() {
        for field in module.fields {
            switch field.kind {
            case .toggle:
                flags[field.key] = field.key == "is_active"
            case .date:
                dates[field.key] = Date()
            default:
                text[field.key] = ""
            }
        }
        if module == .user { text["gender"] = "1" }
        if module == .announcement { text["kind"] = "1" }
    }

    private func save() async {
        guard !isSaving else { return }
        errorMessage = nil

        for field in module.fields where field.required {
            switch field.kind {
            case .toggle:
                continue
            case .date:
                if dates[field.key] == nil {
                    errorMessage = "请选择\(field.label)"
                    return
                }
            default:
                if field.key == "password" && isEditing { continue }
                if (text[field.key] ?? "").trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                    errorMessage = "请填写\(field.label)"
                    return
                }
            }
        }
        if module == .user && !isEditing && (text["password"] ?? "").isEmpty {
            errorMessage = "请填写初始密码"
            return
        }

        var payload: [String: Any] = [:]
        for field in module.fields {
            switch field.kind {
            case .toggle:
                payload[field.key] = flags[field.key] ?? false
            case .date:
                if let date = dates[field.key] {
                    payload[field.key] = Self.formatDate(date)
                }
            case .picker:
                let raw = text[field.key] ?? ""
                if raw.isEmpty { continue }
                if field.optionSource == .users || field.optionSource == .departments ||
                    field.optionSource == .categories || field.optionSource == .warehouses ||
                    field.optionSource == .plans ||
                    field.key == "gender" || field.key == "kind" {
                    if let int = Int(raw) { payload[field.key] = int }
                } else {
                    if field.key == "role" && !isAdmin { continue }
                    payload[field.key] = raw
                }
            case .number:
                if let int = Int(text[field.key] ?? "") { payload[field.key] = int }
            case .text, .secure, .multiline:
                let value = text[field.key] ?? ""
                if field.key == "password" && isEditing && value.isEmpty { continue }
                if field.key == "role" && !isAdmin { continue }
                payload[field.key] = value
            }
        }

        if module == .customer {
            payload["contacts"] = contacts
                .filter { !$0.name.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }
                .map { contact -> [String: Any] in
                    var dict: [String: Any] = [
                        "name": contact.name,
                        "phone": contact.phone,
                        "title": contact.title,
                        "remark": contact.remark,
                        "is_primary": contact.isPrimary
                    ]
                    if let serverID = contact.serverID { dict["id"] = serverID }
                    return dict
                }
        }

        guard let endpoint = module.endpoint else {
            errorMessage = "该模块不支持此操作"
            return
        }

        isSaving = true
        defer { isSaving = false }
        do {
            if let record, let id = record.apiID {
                _ = try await APIClient.shared.adminSend(
                    path: endpoint + "\(id)/", method: "PUT", payload: payload)
            } else {
                _ = try await APIClient.shared.adminSend(
                    path: endpoint, method: "POST", payload: payload)
            }
            onSaved()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    private func optionsFor(_ field: AdminField) -> [AdminOption] {
        if !field.options.isEmpty { return field.options }
        if let source = field.optionSource { return options[source] ?? [] }
        return []
    }

    private func binding(_ key: String) -> Binding<String> {
        Binding(get: { text[key] ?? "" }, set: { text[key] = $0 })
    }

    private func flagBinding(_ key: String) -> Binding<Bool> {
        Binding(get: { flags[key] ?? false }, set: { flags[key] = $0 })
    }

    private func dateBinding(_ key: String) -> Binding<Date> {
        Binding(get: { dates[key] ?? Date() }, set: { dates[key] = $0 })
    }

    private func stringValue(_ value: Any?) -> String {
        guard let value, !(value is NSNull) else { return "" }
        if let text = value as? String { return text }
        if let number = value as? NSNumber { return number.stringValue }
        return String(describing: value)
    }

    private static let dateFormatter: DateFormatter = {
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.dateFormat = "yyyy-MM-dd"
        return formatter
    }()

    private static func parseDate(_ raw: String) -> Date? {
        dateFormatter.date(from: String(raw.prefix(10)))
    }

    private static func formatDate(_ date: Date) -> String {
        dateFormatter.string(from: date)
    }
}

struct ContactDraft: Identifiable {
    let id = UUID()
    var serverID: Int?
    var name: String = ""
    var phone: String = ""
    var title: String = ""
    var remark: String = ""
    var isPrimary: Bool = false
}

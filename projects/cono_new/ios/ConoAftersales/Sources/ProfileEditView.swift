import SwiftUI

struct ProfileEditView: View {
    @EnvironmentObject private var auth: AuthStore
    @Environment(\.dismiss) private var dismiss

    @State private var username = ""
    @State private var gender = 0
    @State private var phone = ""
    @State private var idNumber = ""
    @State private var address = ""
    @State private var departmentID: Int?
    @State private var departments: [DepartmentOption] = []
    @State private var isLoading = false
    @State private var isSaving = false
    @State private var errorMessage: String?
    @State private var showSaved = false

    var body: some View {
        Form {
            Section("账号") {
                HStack {
                    Text("用户名")
                    Spacer()
                    Text(username.isEmpty ? (auth.user?.username ?? "-") : username)
                        .foregroundColor(.secondary)
                }
                Picker("性别", selection: $gender) {
                    Text("未设置").tag(0)
                    Text("男").tag(1)
                    Text("女").tag(2)
                }
                TextField("手机号", text: $phone)
                    .keyboardType(.phonePad)
                TextField("身份证号", text: $idNumber)
                TextField("地址", text: $address)
                Picker("部门", selection: $departmentID) {
                    Text("未设置").tag(Optional<Int>.none)
                    ForEach(departments) { department in
                        Text(department.title).tag(Optional(department.id))
                    }
                }
            }

            if let errorMessage {
                Section {
                    Text(errorMessage)
                        .font(.subheadline)
                        .foregroundColor(.red)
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
                            Text("保存修改")
                        }
                        Spacer()
                    }
                }
                .disabled(isSaving || phone.isEmpty || idNumber.isEmpty || address.isEmpty)
            }
        }
        .navigationTitle("修改资料")
        .navigationBarTitleDisplayMode(.inline)
        .task { await load() }
        .alert("保存成功", isPresented: $showSaved) {
            Button("好") { dismiss() }
        }
    }

    private func load() async {
        guard !isLoading else { return }
        isLoading = true
        defer { isLoading = false }

        if let json = try? await APIClient.shared.adminJSON(path: "user/me/"),
           let me = json as? [String: Any] {
            username = me["username"] as? String ?? ""
            gender = me["gender"] as? Int ?? 0
            phone = me["phone"] as? String ?? ""
            idNumber = me["id_number"] as? String ?? ""
            address = me["address"] as? String ?? ""
            departmentID = me["department"] as? Int
        }

        if let json = try? await APIClient.shared.adminJSON(path: "user/profile-options/"),
           let options = json as? [String: Any],
           let rawDepartments = options["departments"] as? [[String: Any]] {
            departments = rawDepartments.compactMap { item in
                guard let id = item["id"] as? Int, let title = item["title"] as? String else { return nil }
                return DepartmentOption(id: id, title: title)
            }
        }
    }

    private func save() async {
        guard !isSaving else { return }
        isSaving = true
        errorMessage = nil
        var payload: [String: Any] = [
            "phone": phone,
            "id_number": idNumber,
            "address": address
        ]
        if gender > 0 { payload["gender"] = gender }
        if let departmentID { payload["department"] = departmentID }
        do {
            _ = try await APIClient.shared.adminSend(path: "user/profile/", method: "POST", payload: payload)
            showSaved = true
        } catch {
            errorMessage = error.localizedDescription
        }
        isSaving = false
    }
}

private struct DepartmentOption: Identifiable {
    let id: Int
    let title: String
}

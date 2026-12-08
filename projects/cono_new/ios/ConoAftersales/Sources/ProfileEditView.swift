import SwiftUI
import UIKit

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
    @State private var avatar = ""
    @State private var systemAvatars: [String] = []
    @State private var isUploading = false
    @State private var showPhotoPicker = false
    @State private var isLoading = false
    @State private var isSaving = false
    @State private var errorMessage: String?
    @State private var showSaved = false

    var body: some View {
        Form {
            Section("头像") {
                HStack(spacing: 14) {
                    avatarView
                    VStack(alignment: .leading, spacing: 8) {
                        Button {
                            showPhotoPicker = true
                        } label: {
                            Label(isUploading ? "上传中..." : "上传自定义头像", systemImage: "photo")
                        }
                        .disabled(isUploading)
                        if !avatar.isEmpty {
                            Button("使用默认头像", role: .destructive) { avatar = "" }
                        }
                    }
                }
                if !systemAvatars.isEmpty {
                    LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 8), count: 6), spacing: 8) {
                        ForEach(systemAvatars, id: \.self) { path in
                            Button {
                                avatar = path
                            } label: {
                                AsyncImage(url: APIClient.shared.absoluteURL(path)) { phase in
                                    if case .success(let image) = phase {
                                        image.resizable().scaledToFill()
                                    } else {
                                        Color(.secondarySystemBackground)
                                    }
                                }
                                .frame(width: 44, height: 44)
                                .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
                                .overlay(
                                    RoundedRectangle(cornerRadius: 8, style: .continuous)
                                        .stroke(avatar == path ? Color.accentColor : Color.clear, lineWidth: 2)
                                )
                            }
                            .buttonStyle(.plain)
                        }
                    }
                }
            }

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
                .disabled(isSaving)
            }
        }
        .navigationTitle("修改资料")
        .navigationBarTitleDisplayMode(.inline)
        .task { await load() }
        .alert("保存成功", isPresented: $showSaved) {
            Button("好") { dismiss() }
        }
        .sheet(isPresented: $showPhotoPicker) {
            PhotoPicker { image in
                guard let image else { return }
                Task { await upload(image) }
            }
        }
    }

    @ViewBuilder
    private var avatarView: some View {
        if let url = APIClient.shared.absoluteURL(avatar) {
            AsyncImage(url: url) { phase in
                if case .success(let image) = phase {
                    image.resizable().scaledToFill()
                } else {
                    Color(.secondarySystemBackground)
                }
            }
            .frame(width: 72, height: 72)
            .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
        } else {
            ZStack {
                Color(.secondarySystemBackground)
                Text(String(username.prefix(1)))
                    .font(.title2.weight(.bold))
                    .foregroundColor(.secondary)
            }
            .frame(width: 72, height: 72)
            .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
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
            let loadedAvatar = me["avatar"] as? String ?? ""
            if loadedAvatar.isEmpty || loadedAvatar.hasPrefix("/") || loadedAvatar.hasPrefix("http") {
                avatar = loadedAvatar
            } else {
                avatar = "/" + loadedAvatar
            }
        }

        systemAvatars = (try? await APIClient.shared.systemAvatars()) ?? []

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
        var payload: [String: Any] = ["avatar": avatar]
        if !phone.isEmpty { payload["phone"] = phone }
        if !idNumber.isEmpty { payload["id_number"] = idNumber }
        if !address.isEmpty { payload["address"] = address }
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

    private func upload(_ image: UIImage) async {
        guard let data = image.jpegData(compressionQuality: 0.85) else { return }
        isUploading = true
        errorMessage = nil
        do {
            let res = try await APIClient.shared.uploadAvatar(data)
            avatar = res["avatar"] as? String ?? avatar
        } catch {
            errorMessage = error.localizedDescription
        }
        isUploading = false
    }
}

private struct DepartmentOption: Identifiable {
    let id: Int
    let title: String
}

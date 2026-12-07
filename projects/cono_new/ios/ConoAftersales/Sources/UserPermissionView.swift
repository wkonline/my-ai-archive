import SwiftUI

struct UserPermissionView: View {
    let userID: String
    let username: String

    @Environment(\.dismiss) private var dismiss
    @State private var isLoading = true
    @State private var isSaving = false
    @State private var errorMessage: String?
    @State private var roles: [AdminOption] = []
    @State private var roleKey = ""
    @State private var menuCustomize = false
    @State private var menuGroups: [PermissionGroup] = []
    @State private var permissionGroups: [PermissionGroup] = []
    @State private var selectedMenus: Set<String> = []
    @State private var extra: Set<String> = []
    @State private var denied: Set<String> = []

    var body: some View {
        Form {
            Section {
                Picker("角色", selection: $roleKey) {
                    ForEach(roles) { option in
                        Text(option.label).tag(option.id)
                    }
                }
                Toggle("自定义顶部栏目", isOn: $menuCustomize)
            } header: {
                Text("账号：\(username)")
            }

            if menuCustomize {
                Section("顶部栏目") {
                    ForEach(menuGroups) { group in
                        DisclosureGroup(group.name) {
                            ForEach(group.items) { item in
                                Toggle(item.label, isOn: menuBinding(item.id))
                            }
                        }
                    }
                }
            }

            Section("功能权限") {
                ForEach(permissionGroups) { group in
                    DisclosureGroup(group.name) {
                        ForEach(group.items) { item in
                            Picker(item.label, selection: permissionBinding(item.id)) {
                                Text("跟随角色").tag(0)
                                Text("允许").tag(1)
                                Text("禁止").tag(2)
                            }
                            .pickerStyle(.menu)
                        }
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
                            Text("保存权限")
                        }
                        Spacer()
                    }
                }
                .disabled(isSaving)
            }
        }
        .navigationTitle("权限配置")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .cancellationAction) {
                Button("取消") { dismiss() }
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

    private func load() async {
        guard isLoading else { return }
        guard let json = try? await APIClient.shared.adminJSON(path: "user/\(userID)/permission/"),
              let dict = json as? [String: Any] else {
            errorMessage = "无法加载权限配置"
            isLoading = false
            return
        }

        if let user = dict["user"] as? [String: Any] {
            roleKey = user["role"] as? String ?? ""
        }
        roles = (dict["roles"] as? [[String: Any]] ?? []).compactMap { item in
            guard let key = item["key"] as? String else { return nil }
            let name = item["name"] as? String ?? key
            return AdminOption(id: key, label: "\(name)（\(key)）")
        }
        if roleKey.isEmpty, let first = roles.first {
            roleKey = first.id
        }
        permissionGroups = PermissionParser.groups(dict["permission_groups"], labelKey: "label")
        menuGroups = PermissionParser.groups(dict["menu_groups"], labelKey: "title")
        extra = Set(dict["extra_permissions"] as? [String] ?? [])
        denied = Set(dict["denied_permissions"] as? [String] ?? [])
        selectedMenus = Set(dict["menus"] as? [String] ?? [])
        menuCustomize = dict["menu_customize"] as? Bool ?? false
        isLoading = false
    }

    private func save() async {
        guard !isSaving else { return }
        isSaving = true
        defer { isSaving = false }
        let payload: [String: Any] = [
            "role": roleKey,
            "extra_permissions": Array(extra).sorted(),
            "denied_permissions": Array(denied).sorted(),
            "menus": Array(selectedMenus).sorted(),
            "menu_customize": menuCustomize
        ]
        do {
            _ = try await APIClient.shared.adminSend(
                path: "user/\(userID)/permission/",
                method: "POST",
                payload: payload
            )
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    private func menuBinding(_ id: String) -> Binding<Bool> {
        Binding(
            get: { selectedMenus.contains(id) },
            set: { value in
                if value {
                    selectedMenus.insert(id)
                } else {
                    selectedMenus.remove(id)
                }
            }
        )
    }

    private func permissionBinding(_ code: String) -> Binding<Int> {
        Binding(
            get: {
                if extra.contains(code) { return 1 }
                if denied.contains(code) { return 2 }
                return 0
            },
            set: { value in
                extra.remove(code)
                denied.remove(code)
                if value == 1 { extra.insert(code) }
                if value == 2 { denied.insert(code) }
            }
        )
    }
}

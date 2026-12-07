import SwiftUI

struct RolePermissionView: View {
    let roleID: String
    let roleKey: String
    let roleName: String

    @Environment(\.dismiss) private var dismiss
    @State private var isLoading = true
    @State private var isSaving = false
    @State private var errorMessage: String?
    @State private var name = ""
    @State private var menuGroups: [PermissionGroup] = []
    @State private var permissionGroups: [PermissionGroup] = []
    @State private var selectedMenus: Set<String> = []
    @State private var selectedPermissions: Set<String> = []
    @State private var menuURLs: [String: String] = [:]

    var body: some View {
        Form {
            Section {
                TextField("角色名称", text: $name)
                HStack {
                    Text("角色标识")
                    Spacer()
                    Text(roleKey)
                        .foregroundColor(.secondary)
                }
            }

            if roleKey == "admin" {
                Section {
                    Text("管理员权限由系统自动同步，这里只修改角色名称。")
                        .font(.caption)
                        .foregroundColor(.secondary)
                }
            } else {
                Section("顶部栏目") {
                    ForEach(menuGroups) { group in
                        DisclosureGroup(group.name) {
                            ForEach(group.items) { item in
                                Toggle(item.label, isOn: menuBinding(item.id))
                            }
                        }
                    }
                }

                Section("功能权限") {
                    ForEach(permissionGroups) { group in
                        DisclosureGroup(group.name) {
                            ForEach(group.items) { item in
                                Toggle(item.label, isOn: permissionBinding(item.id))
                            }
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
        .navigationTitle("角色权限")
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
        name = roleName

        if let json = try? await APIClient.shared.adminJSON(path: "auth-role/permission-options/"),
           let dict = json as? [String: Any] {
            permissionGroups = PermissionParser.groups(dict["permission_groups"], labelKey: "label")
            menuGroups = PermissionParser.groups(dict["menu_groups"], labelKey: "title")
            for group in menuGroups {
                for item in group.items {
                    if let url = item.url { menuURLs[item.id] = url }
                }
            }
        }

        if let json = try? await APIClient.shared.adminJSON(path: "auth-role/\(roleID)/"),
           let dict = json as? [String: Any] {
            name = dict["name"] as? String ?? roleName
            selectedPermissions = Set(dict["permissions"] as? [String] ?? [])
            if let menus = dict["menus"] as? [[String: Any]] {
                selectedMenus = Set(menus.compactMap { $0["title"] as? String })
            }
        }
        isLoading = false
    }

    private func save() async {
        guard !isSaving else { return }
        isSaving = true
        defer { isSaving = false }

        do {
            if roleKey == "admin" {
                _ = try await APIClient.shared.adminSend(
                    path: "auth-role/\(roleID)/",
                    method: "PUT",
                    payload: ["name": name]
                )
            } else {
                let menus = selectedMenus.sorted().map { title -> [String: Any] in
                    ["title": title, "url": menuURLs[title] ?? ""]
                }
                _ = try await APIClient.shared.adminSend(
                    path: "auth-role/\(roleID)/",
                    method: "PUT",
                    payload: [
                        "key": roleKey,
                        "name": name,
                        "menus": menus,
                        "permissions": Array(selectedPermissions).sorted()
                    ]
                )
            }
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

    private func permissionBinding(_ code: String) -> Binding<Bool> {
        Binding(
            get: { selectedPermissions.contains(code) },
            set: { value in
                if value {
                    selectedPermissions.insert(code)
                } else {
                    selectedPermissions.remove(code)
                }
            }
        )
    }
}

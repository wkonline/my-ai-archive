import SwiftUI

struct ProfileView: View {
    @EnvironmentObject private var auth: AuthStore
    @AppStorage("serverRoot") private var serverRoot = "http://192.168.1.202:8001"

    @State private var showSettings = false
    @State private var editingServer = ""
    @State private var me: [String: Any]?

    var body: some View {
        NavigationView {
            ScrollView {
                VStack(spacing: 16) {
                    ProfileHeaderCard(
                        name: displayName,
                        role: auth.user?.roleDisplay ?? auth.user?.role ?? "",
                        department: me?["department_name"] as? String ?? "",
                        server: serverRoot,
                        avatar: me?["avatar"] as? String ?? auth.user?.avatar
                    )

                    SectionCard("账号", icon: "person.crop.circle") {
                        VStack(spacing: 0) {
                            NavigationLink {
                                ProfileEditView()
                            } label: {
                                ModuleLinkRow(title: "修改资料", icon: "square.and.pencil", tint: .blue)
                            }
                            .buttonStyle(.plain)

                            Divider().padding(.leading, 46)

                            NavigationLink {
                                PasswordChangeView()
                            } label: {
                                ModuleLinkRow(title: "修改密码", icon: "lock.rotation", tint: .orange)
                            }
                            .buttonStyle(.plain)

                            Divider().padding(.leading, 46)

                            Button {
                                editingServer = serverRoot
                                showSettings = true
                            } label: {
                                ModuleLinkRow(title: "服务器地址", icon: "network", tint: .gray)
                            }
                            .buttonStyle(.plain)
                        }
                    }

                    ForEach(AdminCategory.allCases) { category in
                        let modules = AdminModule.allCases.filter {
                            $0 != .contractProduct && $0 != .shippingDocs && $0.category == category && $0.isVisible(auth)
                        }
                        if !modules.isEmpty {
                            SectionCard(category.rawValue, icon: category.icon) {
                                LazyVGrid(
                                    columns: [
                                        GridItem(.flexible(), spacing: 12),
                                        GridItem(.flexible(), spacing: 12)
                                    ],
                                    spacing: 12
                                ) {
                                    ForEach(modules) { module in
                                        NavigationLink {
                                            AdminListView(module: module)
                                        } label: {
                                            ModuleTile(module: module)
                                        }
                                        .buttonStyle(.plain)
                                    }
                                }
                            }
                        }
                    }

                    SectionCard("关于", icon: "info.circle") {
                        VStack(spacing: 10) {
                            HStack {
                                Text("App")
                                Spacer()
                                Text("科诺")
                                    .foregroundColor(.secondary)
                            }
                            Divider()
                            HStack {
                                Text("版本")
                                Spacer()
                                Text(version)
                                    .foregroundColor(.secondary)
                            }
                        }
                        .font(.subheadline)
                    }

                    Button(role: .destructive) {
                        auth.logout()
                    } label: {
                        HStack {
                            Spacer()
                            Label("退出登录", systemImage: "rectangle.portrait.and.arrow.right")
                                .font(.subheadline.weight(.semibold))
                            Spacer()
                        }
                        .padding(.vertical, 14)
                        .background(Color(.secondarySystemGroupedBackground))
                        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
                    }
                }
                .padding(.horizontal, 16)
                .padding(.vertical, 16)
            }
            .background(PageBackground().ignoresSafeArea())
            .onAppear { Task { await loadMe() } }
            .navigationTitle("我的")
            .sheet(isPresented: $showSettings) {
                SettingsView {
                    if editingServer != serverRoot {
                        auth.logout()
                    }
                }
            }
        }
        .navigationViewStyle(.stack)
    }

    private func loadMe() async {
        if let json = try? await APIClient.shared.adminJSON(path: "user/me/"),
           let obj = json as? [String: Any] {
            me = obj
        }
    }

    private var displayName: String {
        auth.user?.name ?? auth.user?.username ?? "未登录"
    }

    private var version: String {
        Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "1.0"
    }
}

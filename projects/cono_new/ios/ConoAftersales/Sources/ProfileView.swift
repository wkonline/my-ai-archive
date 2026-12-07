import SwiftUI

struct ProfileView: View {
    @EnvironmentObject private var auth: AuthStore
    @AppStorage("serverRoot") private var serverRoot = "http://192.168.1.202:8001"

    @State private var showSettings = false
    @State private var editingServer = ""

    var body: some View {
        NavigationView {
            List {
                Section {
                    HStack(spacing: 14) {
                        ZStack {
                            Circle()
                                .fill(Color.blue.opacity(0.12))
                                .frame(width: 52, height: 52)
                            Text(initial)
                                .font(.title3)
                                .fontWeight(.semibold)
                                .foregroundColor(.blue)
                        }
                        VStack(alignment: .leading, spacing: 3) {
                            Text(auth.user?.name ?? auth.user?.username ?? "未登录")
                                .font(.headline)
                            Text(auth.user?.roleDisplay ?? auth.user?.role ?? "")
                                .font(.caption)
                                .foregroundColor(.secondary)
                        }
                    }
                    .padding(.vertical, 4)
                }

                Section("服务器") {
                    HStack {
                        Text("地址")
                        Spacer()
                        Text(serverRoot)
                            .font(.footnote)
                            .foregroundColor(.secondary)
                            .lineLimit(1)
                    }
                    Button("修改服务器地址") {
                        editingServer = serverRoot
                        showSettings = true
                    }
                }

                Section("账号") {
                    NavigationLink("修改资料") {
                        ProfileEditView()
                    }
                    NavigationLink("修改密码") {
                        PasswordChangeView()
                    }
                    Button(role: .destructive) {
                        auth.logout()
                    } label: {
                        Text("退出登录")
                    }
                }

                ForEach(AdminCategory.allCases) { category in
                    let modules = AdminModule.allCases.filter {
                        $0 != .contractProduct && $0.category == category && $0.isVisible(auth)
                    }
                    if !modules.isEmpty {
                        Section(category.rawValue) {
                            ForEach(modules) { module in
                                NavigationLink {
                                    AdminListView(module: module)
                                } label: {
                                    Label(module.title, systemImage: module.icon)
                                }
                            }
                        }
                    }
                }

                Section("关于") {
                    HStack {
                        Text("App")
                        Spacer()
                        Text("科诺")
                            .foregroundColor(.secondary)
                    }
                    HStack {
                        Text("版本")
                        Spacer()
                        Text(Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "1.0")
                            .foregroundColor(.secondary)
                    }
                }
            }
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

    private var initial: String {
        let name = auth.user?.name ?? auth.user?.username ?? "U"
        return String(name.prefix(1))
    }
}

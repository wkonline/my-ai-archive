import SwiftUI

struct BackupView: View {
    @State private var backups: [AdminRecord] = []
    @State private var isLoading = false
    @State private var isCreating = false
    @State private var isRestoring = false
    @State private var message: String?
    @State private var isError = false
    @State private var restoreRecord: AdminRecord?
    @State private var dbInfo: [String: Any]?
    @State private var testingTarget: String?
    @State private var switching = false
    @State private var showSwitch = false
    @State private var switchTarget = "standby"
    @State private var rootPassword = ""
    @State private var forceSwitch = false

    var body: some View {
        List {
            if let message {
                Section {
                    Text(message)
                        .font(.subheadline)
                        .foregroundColor(isError ? .red : .green)
                }
            }

            if let info = dbInfo {
                Section("数据库状态") {
                    InfoRow(title: "当前", value: endpointText(info["current"]))
                    InfoRow(title: "原主库", value: endpointText(info["primary"]))
                    InfoRow(title: "NAS/备用", value: endpointText(info["standby"]))
                    InfoRow(title: "备份数", value: "\(info["backup_count"] as? Int ?? 0)")
                    InfoRow(title: "最近备份", value: (info["latest_backup"] as? [String: Any])?["name"] as? String)

                    HStack(spacing: 8) {
                        testButton("当前", target: "current", icon: "server.rack", tint: .blue)
                        testButton("NAS", target: "nas", icon: "externaldrive.connected.to.line.below", tint: .teal)
                        testButton("原主库", target: "primary", icon: "externaldrive", tint: .indigo)
                    }

                    if (info["can_switch"] as? Bool) == true {
                        HStack(spacing: 10) {
                            BackupActionButton(
                                title: "切换到 NAS",
                                subtitle: "备用库提升为主库",
                                icon: "arrow.triangle.2.circlepath",
                                tint: .purple,
                                filled: true
                            ) {
                                switchTarget = "standby"
                                rootPassword = ""
                                forceSwitch = false
                                showSwitch = true
                            }
                            BackupActionButton(
                                title: "切回原主库",
                                subtitle: "恢复 201 主库",
                                icon: "arrow.uturn.backward.circle",
                                tint: .teal
                            ) {
                                switchTarget = "primary"
                                rootPassword = ""
                                forceSwitch = false
                                showSwitch = true
                            }
                        }
                    }
                }
            }

            Section("快捷操作") {
                HStack(spacing: 10) {
                    BackupActionButton(
                        title: "新建备份",
                        subtitle: isCreating ? "正在创建…" : "立即创建数据库备份",
                        icon: "plus.circle.fill",
                        tint: .green,
                        filled: true
                    ) {
                        Task { await create() }
                    }
                    .disabled(isCreating)

                    BackupActionButton(
                        title: "刷新状态",
                        subtitle: "重新读取数据库信息",
                        icon: "arrow.clockwise.circle",
                        tint: .blue
                    ) {
                        Task { await load() }
                    }
                    .disabled(isLoading)
                }
            }

            if backups.isEmpty && !isLoading {
                Section {
                    EmptyStateView(
                        icon: "externaldrive",
                        title: "暂无备份",
                        message: "点击右上角 + 创建第一条备份"
                    )
                    .listRowBackground(Color.clear)
                }
            } else {
                Section("备份文件") {
                    ForEach(backups) { record in
                        VStack(alignment: .leading, spacing: 4) {
                            Text(record.string("name"))
                                .font(.subheadline.weight(.semibold))
                                .lineLimit(1)
                            Text("\(record.string("size")) · \(record.string("created"))")
                                .font(.caption)
                                .foregroundColor(.secondary)
                        }
                        .padding(.vertical, 4)
                        .swipeActions(edge: .trailing, allowsFullSwipe: false) {
                            Button(role: .destructive) {
                                Task { await delete(record) }
                            } label: {
                                Label("删除", systemImage: "trash")
                            }
                            Button {
                                restoreRecord = record
                            } label: {
                                Label("恢复", systemImage: "arrow.counterclockwise")
                            }
                            .tint(.orange)
                        }
                    }
                }
            }
        }
        .listStyle(.insetGrouped)
        .centeredNavTitle("数据库管理")
        .toolbar {
            ToolbarItem(placement: .navigationBarTrailing) {
                Button {
                    Task { await create() }
                } label: {
                    if isCreating {
                        ProgressView()
                    } else {
                        Image(systemName: "plus.circle.fill")
                    }
                }
                .tint(.green)
                .disabled(isCreating)
            }
        }
        .refreshable { await load() }
        .task { await load() }
        .sheet(isPresented: $showSwitch) {
            NavigationView {
                Form {
                    Section("切换目标") {
                        Text(switchTarget == "primary" ? "切回原主库 201" : "切换到 NAS 备用库")
                        Text(switchTarget == "primary"
                             ? "切换后请恢复最近备份，补齐 NAS 上产生的新数据。"
                             : "会把 NAS 从库提升为可写主库，请确认原主库已停止写入。")
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                    Section("NAS MySQL root 密码") {
                        SecureField("root 密码", text: $rootPassword)
                    }
                    if switchTarget != "primary" {
                        Section {
                            Toggle("强制切换（已恢复备份但未配置复制时）", isOn: $forceSwitch)
                        }
                    }
                }
                .navigationTitle("切换数据库")
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button("取消") { showSwitch = false }
                    }
                    ToolbarItem(placement: .confirmationAction) {
                        Button("确认切换") {
                            Task { await switchDatabase() }
                        }
                        .disabled(switching || rootPassword.isEmpty)
                    }
                }
            }
        }
        .confirmationDialog(
            "确定恢复这个备份吗？会覆盖当前数据。",
            isPresented: Binding(
                get: { restoreRecord != nil },
                set: { if !$0 { restoreRecord = nil } }
            ),
            titleVisibility: .visible
        ) {
            Button("恢复", role: .destructive) {
                Task { await restore() }
            }
            Button("取消", role: .cancel) {
                restoreRecord = nil
            }
        }
        .overlay {
            if isRestoring {
                ProgressView("正在恢复…")
                    .padding(24)
                    .background(Color(.systemBackground).opacity(0.95))
                    .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
            }
        }
    }

    private func load() async {
        isLoading = true
        if let json = try? await APIClient.shared.adminJSON(path: "backup/list/") {
            let list = (json as? [[String: Any]]) ?? []
            backups = list.enumerated().map {
                AdminRecord(values: $0.element, fallback: $0.offset)
            }
        }
        if let json = try? await APIClient.shared.adminJSON(path: "database/info/"),
           let dict = json as? [String: Any] {
            dbInfo = dict
        }
        isLoading = false
    }

    private func endpointText(_ value: Any?) -> String? {
        guard let dict = value as? [String: Any] else { return nil }
        let host = dict["host"] as? String ?? ""
        let port = dict["port"].map { "\($0)" } ?? ""
        let name = dict["name"] as? String ?? ""
        return [host, port].filter { !$0.isEmpty }.joined(separator: ":") +
            (name.isEmpty ? "" : " / \(name)")
    }

    private func testButton(_ title: String, target: String, icon: String, tint: Color) -> some View {
        BackupTestChip(
            title: testingTarget == target ? "测试中…" : "测试\(title)",
            icon: icon,
            tint: tint,
            loading: testingTarget == target,
            disabled: testingTarget != nil
        ) {
            Task { await testDatabase(target: target) }
        }
    }

    private func testDatabase(target: String) async {
        testingTarget = target
        defer { testingTarget = nil }
        do {
            let json = try await APIClient.shared.adminSend(
                path: "database/test/", method: "POST", payload: ["target": target])
            if let dict = json as? [String: Any], (dict["ok"] as? Bool) == true {
                message = "连接正常：\(dict["host"] as? String ?? ""):\(dict["port"] ?? "")"
                isError = false
            } else {
                message = (json as? [String: Any])?["detail"] as? String ?? "连接失败"
                isError = true
            }
        } catch {
            message = error.localizedDescription
            isError = true
        }
    }

    private func switchDatabase() async {
        switching = true
        defer { switching = false }
        do {
            let json = try await APIClient.shared.adminSend(
                path: "database/switch/",
                method: "POST",
                payload: [
                    "target": switchTarget,
                    "root_password": rootPassword,
                    "force": switchTarget == "primary" ? false : forceSwitch
                ])
            showSwitch = false
            message = (json as? [String: Any])?["message"] as? String ?? "数据库已切换"
            isError = false
            await load()
        } catch {
            message = error.localizedDescription
            isError = true
        }
    }

    private func create() async {
        guard !isCreating else { return }
        isCreating = true
        defer { isCreating = false }
        do {
            _ = try await APIClient.shared.adminSend(
                path: "backup/create/", method: "POST", payload: [:])
            message = "备份已创建"
            isError = false
            await load()
        } catch {
            message = error.localizedDescription
            isError = true
        }
    }

    private func delete(_ record: AdminRecord) async {
        do {
            _ = try await APIClient.shared.adminSend(
                path: "backup/delete/", method: "DELETE",
                payload: ["name": record.string("name")])
            await load()
        } catch {
            message = error.localizedDescription
            isError = true
        }
    }

    private func restore() async {
        guard let record = restoreRecord else { return }
        let name = record.string("name")
        restoreRecord = nil
        isRestoring = true
        defer { isRestoring = false }
        do {
            let json = try await APIClient.shared.adminSend(
                path: "backup/restore/", method: "POST", payload: ["name": name])
            if let dict = json as? [String: Any],
               let jobID = dict["job_id"] as? String {
                await pollRestore(jobID: jobID)
            } else {
                message = "恢复已启动"
                isError = false
            }
        } catch {
            message = error.localizedDescription
            isError = true
        }
    }

    private func pollRestore(jobID: String) async {
        for _ in 0..<20 {
            try? await Task.sleep(nanoseconds: 1_500_000_000)
            if let json = try? await APIClient.shared.adminJSON(
                path: "backup/restore/status/",
                query: [URLQueryItem(name: "job_id", value: jobID)]),
               let dict = json as? [String: Any] {
                let status = dict["status"] as? String ?? ""
                if status == "done" || status == "success" || status == "finished" {
                    message = "恢复完成"
                    isError = false
                    return
                }
                if status == "error" || status == "failed" {
                    message = "恢复失败：\((dict["detail"] as? String) ?? "未知错误")"
                    isError = true
                    return
                }
            }
        }
        message = "恢复耗时较长，请稍后刷新查看"
        isError = false
    }
}


private struct BackupActionButton: View {
    let title: String
    let subtitle: String
    let icon: String
    let tint: Color
    var filled = false
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            HStack(spacing: 9) {
                Image(systemName: icon)
                    .font(.system(size: 15, weight: .semibold))
                    .frame(width: 30, height: 30)
                    .background(filled ? Color.white.opacity(0.18) : tint.opacity(0.13))
                    .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))
                VStack(alignment: .leading, spacing: 2) {
                    Text(title)
                        .font(.caption.weight(.semibold))
                        .lineLimit(1)
                    Text(subtitle)
                        .font(.system(size: 9))
                        .opacity(0.78)
                        .lineLimit(1)
                }
                Spacer(minLength: 0)
            }
            .foregroundColor(filled ? .white : tint)
            .padding(.horizontal, 10)
            .padding(.vertical, 9)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(filled ? tint : tint.opacity(0.10))
            .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
            .overlay(
                RoundedRectangle(cornerRadius: 12, style: .continuous)
                    .strokeBorder(tint.opacity(filled ? 0 : 0.22), lineWidth: 1)
            )
        }
        .buttonStyle(.plain)
    }
}

private struct BackupTestChip: View {
    let title: String
    let icon: String
    let tint: Color
    let loading: Bool
    let disabled: Bool
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            HStack(spacing: 5) {
                if loading {
                    ProgressView()
                        .controlSize(.mini)
                        .tint(tint)
                } else {
                    Image(systemName: icon)
                        .font(.system(size: 10, weight: .semibold))
                }
                Text(title)
                    .font(.caption2.weight(.semibold))
                    .lineLimit(1)
            }
            .foregroundColor(tint)
            .padding(.horizontal, 9)
            .padding(.vertical, 7)
            .frame(maxWidth: .infinity)
            .background(tint.opacity(0.12))
            .clipShape(Capsule())
            .overlay(Capsule().strokeBorder(tint.opacity(0.18), lineWidth: 1))
        }
        .buttonStyle(.plain)
        .disabled(disabled)
        .opacity(disabled && !loading ? 0.45 : 1)
    }
}

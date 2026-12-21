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

                    HStack(spacing: 12) {
                        testButton("当前", target: "current")
                        testButton("NAS", target: "nas")
                        testButton("原主库", target: "primary")
                    }

                    if (info["can_switch"] as? Bool) == true {
                        HStack(spacing: 12) {
                            Button("切换到 NAS") {
                                switchTarget = "standby"
                                rootPassword = ""
                                forceSwitch = false
                                showSwitch = true
                            }
                            .buttonStyle(.borderedProminent)

                            Button("切回原主库") {
                                switchTarget = "primary"
                                rootPassword = ""
                                forceSwitch = false
                                showSwitch = true
                            }
                            .buttonStyle(.bordered)
                        }
                    }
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

    private func testButton(_ title: String, target: String) -> some View {
        Button(testingTarget == target ? "测试中…" : title) {
            Task { await testDatabase(target: target) }
        }
        .buttonStyle(.bordered)
        .disabled(testingTarget != nil)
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

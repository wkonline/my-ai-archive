import SwiftUI

struct BackupView: View {
    @State private var backups: [AdminRecord] = []
    @State private var isLoading = false
    @State private var isCreating = false
    @State private var isRestoring = false
    @State private var message: String?
    @State private var isError = false
    @State private var restoreRecord: AdminRecord?

    var body: some View {
        List {
            if let message {
                Section {
                    Text(message)
                        .font(.subheadline)
                        .foregroundColor(isError ? .red : .green)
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
        .navigationTitle("数据备份")
        .navigationBarTitleDisplayMode(.inline)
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
        isLoading = false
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

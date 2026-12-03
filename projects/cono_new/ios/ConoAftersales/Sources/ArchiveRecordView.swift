import SwiftUI

struct ArchiveRecordView: View {
    @EnvironmentObject private var auth: AuthStore
    @Environment(\.presentationMode) private var presentationMode

    let archiveID: Int
    let onChanged: () -> Void

    @State private var record: ArchiveRecord?
    @State private var logs: [ArchiveLog] = []
    @State private var transitions: [ArchiveTransition] = []
    @State private var isLoading = true
    @State private var errorMessage: String?
    @State private var isWorking = false

    var body: some View {
        List {
            if let record {
                Section("档案信息") {
                    InfoRow(title: "产品序列号", value: record.serialNumber)
                    InfoRow(title: "产品名称", value: record.productcategoryName)
                    InfoRow(title: "产品型号", value: record.productModel)
                    InfoRow(title: "当前状态", value: record.statusText)
                    InfoRow(title: "所在位置", value: record.locationText)
                    InfoRow(title: "经手人", value: record.handlerName)
                    InfoRow(title: "入库日期", value: record.stockDate)
                    if let superseded = record.supersededBySerial, !superseded.isEmpty {
                        InfoRow(title: "接替序列号", value: superseded)
                    }
                }

                if record.status == 3, auth.can("flow_archive_stock") {
                    Section {
                        Button {
                            Task { await markStocked() }
                        } label: {
                            Label(isWorking ? "处理中…" : "维修完成，回到公司库存",
                                  systemImage: "checkmark.circle")
                        }
                        .disabled(isWorking)
                    }
                }

                Section("状态变更") {
                    if logs.isEmpty {
                        Text("暂无状态变更记录")
                            .font(.caption)
                            .foregroundColor(.secondary)
                    } else {
                        ForEach(logs) { log in
                            VStack(alignment: .leading, spacing: 4) {
                                HStack {
                                    Text(log.remark?.isEmpty == false ? log.remark! : "状态变更")
                                        .font(.subheadline)
                                    Spacer()
                                    Text(log.date ?? "")
                                        .font(.caption2)
                                        .foregroundColor(.secondary)
                                }
                                Text("操作人：\(log.operatorName ?? "-")")
                                    .font(.caption2)
                                    .foregroundColor(.secondary)
                            }
                            .padding(.vertical, 2)
                        }
                    }
                }

                Section("序列号转换") {
                    if transitions.isEmpty {
                        Text("暂无换板记录")
                            .font(.caption)
                            .foregroundColor(.secondary)
                    } else {
                        ForEach(transitions) { item in
                            VStack(alignment: .leading, spacing: 4) {
                                Text("\(item.oldSerial ?? "-") → \(item.newSerial ?? "-")")
                                    .font(.subheadline)
                                Text("\(item.date ?? "") · \(item.operatorName ?? "-")")
                                    .font(.caption2)
                                    .foregroundColor(.secondary)
                            }
                            .padding(.vertical, 2)
                        }
                    }
                }
            } else if isLoading {
                HStack {
                    Spacer()
                    ProgressView("加载中…")
                    Spacer()
                }
                .padding(.vertical, 40)
            } else {
                VStack(spacing: 10) {
                    Image(systemName: "exclamationmark.triangle")
                        .font(.system(size: 30))
                        .foregroundColor(.orange)
                    Text(errorMessage ?? "加载失败")
                        .font(.subheadline)
                        .foregroundColor(.secondary)
                        .multilineTextAlignment(.center)
                    Button("重试") {
                        Task { await load() }
                    }
                }
                .frame(maxWidth: .infinity)
                .padding(.vertical, 40)
            }
        }
        .listStyle(.insetGrouped)
        .navigationTitle(record?.serialNumber ?? "产品档案")
        .navigationBarTitleDisplayMode(.inline)
        .onAppear {
            if record == nil {
                Task { await load() }
            }
        }
        .alert("提示", isPresented: Binding(
            get: { errorMessage != nil && record != nil },
            set: { if !$0 { errorMessage = nil } }
        )) {
            Button("好", role: .cancel) {}
        } message: {
            Text(errorMessage ?? "")
        }
    }

    private func load() async {
        isLoading = true
        do {
            async let archive = APIClient.shared.productArchive(id: archiveID)
            async let logRows = APIClient.shared.productArchiveLogs(id: archiveID)
            async let transitionRows = APIClient.shared.productArchiveTransitions(id: archiveID)
            record = try await archive
            logs = (try? await logRows) ?? []
            transitions = (try? await transitionRows) ?? []
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private func markStocked() async {
        isWorking = true
        do {
            record = try await APIClient.shared.stockProductArchive(id: archiveID)
            onChanged()
            await load()
        } catch {
            errorMessage = error.localizedDescription
        }
        isWorking = false
    }
}

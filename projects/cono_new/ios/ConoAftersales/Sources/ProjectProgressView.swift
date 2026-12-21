import SwiftUI

struct ProjectProgressView: View {
    @StateObject private var store = ProjectProgressStore()

    var body: some View {
        List {
            if store.isLoading && store.records.isEmpty {
                Section {
                    HStack {
                        Spacer()
                        ProgressView("加载项目进度…")
                        Spacer()
                    }
                    .padding(.vertical, 30)
                }
            } else if store.records.isEmpty {
                Section {
                    EmptyStateView(
                        icon: "chart.bar",
                        title: "暂无项目进度",
                        message: "当前年度还没有未发货项目"
                    )
                    .listRowBackground(Color.clear)
                }
            } else {
                Section {
                    ForEach(store.records) { record in
                        NavigationLink {
                            ProjectProgressDetailView(record: record)
                        } label: {
                            ProjectProgressRow(record: record)
                        }
                    }
                } footer: {
                    Text("共 \(store.total) 个项目")
                        .frame(maxWidth: .infinity)
                }
            }
        }
        .listStyle(.insetGrouped)
        .centeredNavTitle("项目进度")
        .refreshable {
            await store.load()
        }
        .task {
            if store.records.isEmpty {
                await store.load()
            }
        }
        .alert("加载失败", isPresented: Binding(
            get: { store.errorMessage != nil },
            set: { if !$0 { store.errorMessage = nil } }
        )) {
            Button("重试") {
                Task { await store.load() }
            }
            Button("好", role: .cancel) {}
        } message: {
            Text(store.errorMessage ?? "")
        }
    }
}

private struct ProjectProgressRow: View {
    let record: ProjectProgressRecord

    private var statusColor: Color {
        switch record.progressStatus {
        case "completed": return .green
        case "blocked": return .red
        case "shipping": return .orange
        case "packaging": return .purple
        case "production": return .blue
        case "purchase": return .teal
        case "preparation": return .indigo
        default: return .gray
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(alignment: .firstTextBaseline) {
                Text(record.projectNumber)
                    .font(.headline)
                    .lineLimit(1)
                Spacer()
                StatusBadge(text: record.progressStatusDisplay, color: statusColor)
            }

            HStack {
                Text(record.customerName.isEmpty ? "-" : record.customerName)
                    .font(.subheadline)
                    .foregroundColor(.secondary)
                    .lineLimit(1)
                Spacer()
                Text("\(record.productCount) 个产品")
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            HStack(spacing: 10) {
                ProgressView(value: Double(record.progressPercent), total: 100)
                    .tint(statusColor)
                Text("\(record.progressPercent)%")
                    .font(.caption)
                    .fontWeight(.semibold)
                    .foregroundColor(statusColor)
                    .frame(width: 42, alignment: .trailing)
            }

            HStack {
                Text(record.deliveryDate.map { "交期 \($0)" } ?? "未设置交期")
                    .font(.caption)
                    .foregroundColor(.secondary)
                Spacer()
                if record.isOverdue {
                    Text("已逾期")
                        .font(.caption2)
                        .fontWeight(.semibold)
                        .foregroundColor(.red)
                } else if let days = record.daysToDelivery {
                    Text(days >= 0 ? "剩 \(days) 天" : "已逾期 \(-days) 天")
                        .font(.caption2)
                        .foregroundColor(days < 7 ? .orange : .secondary)
                }
            }

            if !record.missingItems.isEmpty {
                Text("缺：" + record.missingItems.joined(separator: "、"))
                    .font(.caption2)
                    .foregroundColor(.orange)
                    .lineLimit(2)
            }
        }
        .padding(.vertical, 5)
    }
}

private struct ProjectProgressDetailView: View {
    let record: ProjectProgressRecord

    var body: some View {
        List {
            Section("项目") {
                InfoRow(title: "项目编号", value: record.projectNumber)
                InfoRow(title: "客户", value: record.customerName)
                InfoRow(title: "当前阶段", value: record.currentPhaseDisplay ?? record.progressStatusDisplay)
                InfoRow(title: "完成度", value: "\(record.progressPercent)%")
                InfoRow(title: "交期", value: record.deliveryDate)
                InfoRow(title: "产品数", value: "\(record.productCount)")
            }

            Section("缺资料") {
                if record.missingItems.isEmpty {
                    Text("资料齐全")
                        .font(.subheadline)
                        .foregroundColor(.green)
                } else {
                    ForEach(record.missingItems, id: \.self) { item in
                        Label(item, systemImage: "exclamationmark.circle")
                            .font(.subheadline)
                            .foregroundColor(.orange)
                    }
                }
            }

            Section("阶段") {
                ForEach(record.phases) { phase in
                    VStack(alignment: .leading, spacing: 8) {
                        HStack {
                            Text(phase.label)
                                .font(.subheadline.weight(.semibold))
                            Spacer()
                            StatusBadge(
                                text: phase.done ? "已完成" : "进行中",
                                color: phase.done ? .green : .blue
                            )
                        }
                        if phase.stages.isEmpty {
                            Text("产品级节点，请在项目进度列表查看完成情况")
                                .font(.caption)
                                .foregroundColor(.secondary)
                        } else {
                            ForEach(phase.stages) { stage in
                                HStack(alignment: .top, spacing: 8) {
                                    Image(systemName: stage.done ? "checkmark.circle.fill" : "circle")
                                        .foregroundColor(stage.done ? .green : .secondary)
                                        .font(.caption)
                                        .padding(.top, 2)
                                    VStack(alignment: .leading, spacing: 2) {
                                        Text(stage.label)
                                            .font(.caption)
                                        if let note = stage.note, !note.isEmpty {
                                            Text(note)
                                                .font(.caption2)
                                                .foregroundColor(.secondary)
                                        }
                                    }
                                    Spacer()
                                    if let date = stage.date {
                                        Text(String(date.prefix(10)))
                                            .font(.caption2)
                                            .foregroundColor(.secondary)
                                    }
                                }
                            }
                        }
                    }
                    .padding(.vertical, 3)
                }
            }
        }
        .listStyle(.insetGrouped)
        .centeredNavTitle("进度详情")
    }
}

import SwiftUI

struct ProjectProgressView: View {
    @StateObject private var store = ProjectProgressStore()

    private var averageProgress: Int {
        guard !store.records.isEmpty else { return 0 }
        return store.records.reduce(0) { $0 + $1.progressPercent } / store.records.count
    }

    private var overdueCount: Int {
        store.records.filter(\.isOverdue).count
    }

    var body: some View {
        ScrollView {
            LazyVStack(spacing: 14) {
                if store.isLoading && store.records.isEmpty {
                    ProgressView("加载项目进度…")
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 60)
                } else if store.records.isEmpty {
                    EmptyStateView(
                        icon: "chart.bar",
                        title: "暂无项目进度",
                        message: "当前年度还没有未发货项目"
                    )
                } else {
                    ProjectProgressSummary(
                        count: store.records.count,
                        average: averageProgress,
                        overdue: overdueCount
                    )

                    ForEach(store.records) { record in
                        NavigationLink {
                            ProjectProgressDetailView(record: record)
                        } label: {
                            ProjectProgressCard(record: record)
                        }
                        .buttonStyle(.plain)
                    }

                    Text("共 \(store.total) 个项目")
                        .font(.caption)
                        .foregroundColor(.secondary)
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 8)
                }
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 12)
        }
        .background(PageBackground().ignoresSafeArea())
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

private struct ProjectProgressSummary: View {
    let count: Int
    let average: Int
    let overdue: Int

    var body: some View {
        HStack(spacing: 10) {
            ProjectProgressMetric(
                value: "\(count)",
                label: "项目",
                icon: "folder.fill",
                tint: .blue
            )
            ProjectProgressMetric(
                value: "\(average)%",
                label: "平均进度",
                icon: "chart.bar.fill",
                tint: .teal
            )
            ProjectProgressMetric(
                value: "\(overdue)",
                label: "逾期",
                icon: "clock.badge.exclamationmark",
                tint: overdue > 0 ? .red : .green
            )
        }
    }
}

private struct ProjectProgressMetric: View {
    let value: String
    let label: String
    let icon: String
    let tint: Color

    var body: some View {
        VStack(alignment: .leading, spacing: 7) {
            Image(systemName: icon)
                .font(.caption.weight(.semibold))
                .foregroundColor(tint)
            Text(value)
                .font(.title3.weight(.bold))
                .foregroundColor(.primary)
                .lineLimit(1)
            Text(label)
                .font(.caption2)
                .foregroundColor(.secondary)
                .lineLimit(1)
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(AppTheme.card)
        .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
        .overlay(
            RoundedRectangle(cornerRadius: 14, style: .continuous)
                .strokeBorder(Color.primary.opacity(0.045), lineWidth: 1)
        )
    }
}

private struct ProjectProgressCard: View {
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

    private var deliveryText: String {
        guard let date = record.deliveryDate, !date.isEmpty else { return "未设置交期" }
        return "交期 \(date)"
    }

    private var deliveryBadge: String {
        if record.isOverdue { return "已逾期" }
        guard let days = record.daysToDelivery else { return "未设置" }
        return days >= 0 ? "剩 \(days) 天" : "已逾期 \(-days) 天"
    }

    private var deliveryTint: Color {
        if record.isOverdue { return .red }
        if let days = record.daysToDelivery, days < 7 { return .orange }
        return Color.gray
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(alignment: .top, spacing: 10) {
                VStack(alignment: .leading, spacing: 3) {
                    Text(record.projectNumber)
                        .font(.headline)
                        .lineLimit(1)
                    Text(record.customerName.isEmpty ? "-" : record.customerName)
                        .font(.caption)
                        .foregroundColor(.secondary)
                        .lineLimit(1)
                }
                Spacer(minLength: 8)
                StatusBadge(text: record.progressStatusDisplay, color: statusColor)
            }

            HStack(spacing: 6) {
                ProjectProgressChip(icon: "shippingbox", text: "\(record.productCount) 个产品")
                if let phase = record.currentPhaseDisplay, !phase.isEmpty {
                    ProjectProgressChip(icon: "flag.fill", text: phase)
                }
            }

            VStack(spacing: 6) {
                HStack {
                    Text("完成度")
                        .font(.caption2)
                        .foregroundColor(.secondary)
                    Spacer()
                    Text("\(record.progressPercent)%")
                        .font(.caption.weight(.semibold))
                        .foregroundColor(statusColor)
                }
                ProgressView(value: Double(record.progressPercent), total: 100)
                    .tint(statusColor)
                    .scaleEffect(x: 1, y: 1.35, anchor: .center)
            }

            HStack(spacing: 6) {
                Image(systemName: "calendar")
                    .font(.caption2)
                Text(deliveryText)
                    .font(.caption2)
                Spacer()
                Text(deliveryBadge)
                    .font(.caption2.weight(.semibold))
                    .foregroundColor(deliveryTint)
                    .padding(.horizontal, 7)
                    .padding(.vertical, 3)
                    .background(deliveryTint.opacity(0.10))
                    .clipShape(Capsule())
            }
            .foregroundColor(.secondary)

            if !record.missingItems.isEmpty {
                HStack(spacing: 6) {
                    Image(systemName: "exclamationmark.triangle.fill")
                        .font(.caption2)
                        .foregroundColor(.orange)
                    Text("缺 \(record.missingItems.count) 项资料")
                        .font(.caption2.weight(.semibold))
                        .foregroundColor(.orange)
                    Text(record.missingItems.prefix(2).joined(separator: "、"))
                        .font(.caption2)
                        .foregroundColor(.secondary)
                        .lineLimit(1)
                }
            }

            if !record.phases.isEmpty {
                ProjectPhaseStrip(phases: record.phases)
            }
        }
        .padding(14)
        .background(AppTheme.card)
        .clipShape(RoundedRectangle(cornerRadius: AppTheme.corner, style: .continuous))
        .overlay(
            RoundedRectangle(cornerRadius: AppTheme.corner, style: .continuous)
                .strokeBorder(Color.primary.opacity(0.045), lineWidth: 1)
        )
    }
}

private struct ProjectProgressChip: View {
    let icon: String
    let text: String

    var body: some View {
        Label(text, systemImage: icon)
            .font(.caption2)
            .foregroundColor(.secondary)
            .lineLimit(1)
            .padding(.horizontal, 7)
            .padding(.vertical, 4)
            .background(Color.primary.opacity(0.045))
            .clipShape(Capsule())
    }
}

private struct ProjectPhaseStrip: View {
    let phases: [ProjectProgressPhase]

    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 6) {
                ForEach(phases) { phase in
                    HStack(spacing: 4) {
                        Circle()
                            .fill(phase.done ? Color.green : Color.blue.opacity(0.35))
                            .frame(width: 5, height: 5)
                        Text(phase.label)
                            .font(.system(size: 9, weight: .medium))
                            .foregroundColor(phase.done ? .green : .secondary)
                            .lineLimit(1)
                    }
                    .padding(.horizontal, 7)
                    .padding(.vertical, 4)
                    .background((phase.done ? Color.green : Color.blue).opacity(0.08))
                    .clipShape(Capsule())
                }
            }
        }
    }
}

private struct ProjectProgressDetailView: View {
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
        List {
            Section {
                HStack(spacing: 16) {
                    ZStack {
                        Circle()
                            .stroke(statusColor.opacity(0.12), lineWidth: 8)
                        Circle()
                            .trim(from: 0, to: CGFloat(record.progressPercent) / 100)
                            .stroke(statusColor, style: StrokeStyle(lineWidth: 8, lineCap: .round))
                            .rotationEffect(.degrees(-90))
                        VStack(spacing: 1) {
                            Text("\(record.progressPercent)%")
                                .font(.headline.weight(.bold))
                            Text("完成")
                                .font(.caption2)
                                .foregroundColor(.secondary)
                        }
                    }
                    .frame(width: 84, height: 84)

                    VStack(alignment: .leading, spacing: 5) {
                        Text(record.projectNumber)
                            .font(.headline)
                        Text(record.customerName.isEmpty ? "-" : record.customerName)
                            .font(.caption)
                            .foregroundColor(.secondary)
                        StatusBadge(text: record.progressStatusDisplay, color: statusColor)
                    }
                    Spacer(minLength: 0)
                }
                .padding(.vertical, 4)
            }

            Section("关键信息") {
                InfoRow(title: "当前阶段", value: record.currentPhaseDisplay ?? record.progressStatusDisplay)
                InfoRow(title: "交期", value: record.deliveryDate)
                InfoRow(title: "产品数", value: "\(record.productCount)")
                InfoRow(
                    title: "距交期",
                    value: record.isOverdue
                        ? "已逾期"
                        : record.daysToDelivery.map { $0 >= 0 ? "剩 \($0) 天" : "已逾期 \(-$0) 天" } ?? "-"
                )
            }

            Section("缺资料") {
                if record.missingItems.isEmpty {
                    Label("资料齐全", systemImage: "checkmark.circle.fill")
                        .font(.subheadline)
                        .foregroundColor(.green)
                } else {
                    ForEach(record.missingItems, id: \.self) { item in
                        Label(item, systemImage: "exclamationmark.circle.fill")
                            .font(.subheadline)
                            .foregroundColor(.orange)
                    }
                }
            }

            Section("阶段进度") {
                ForEach(Array(record.phases.enumerated()), id: \.element.id) { index, phase in
                    ProjectPhaseTimelineRow(
                        phase: phase,
                        isLast: index == record.phases.count - 1
                    )
                }
            }
        }
        .listStyle(.insetGrouped)
        .centeredNavTitle("进度详情")
    }
}

private struct ProjectPhaseTimelineRow: View {
    let phase: ProjectProgressPhase
    let isLast: Bool

    var body: some View {
        HStack(alignment: .top, spacing: 10) {
            VStack(spacing: 0) {
                Circle()
                    .fill(phase.done ? Color.green : Color.blue)
                    .frame(width: 10, height: 10)
                if !isLast {
                    Rectangle()
                        .fill(Color.secondary.opacity(0.18))
                        .frame(width: 1)
                        .frame(maxHeight: .infinity)
                }
            }
            .padding(.top, 5)

            VStack(alignment: .leading, spacing: 7) {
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
            .padding(.bottom, isLast ? 0 : 8)
        }
        .padding(.vertical, 2)
    }
}

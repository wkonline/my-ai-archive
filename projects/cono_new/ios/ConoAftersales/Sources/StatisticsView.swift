import SwiftUI

struct StatisticsView: View {
    @State private var dashboard: HomeDashboard?
    @State private var contractCharts: ContractCharts?
    @State private var isLoading = false
    @State private var errorMessage: String?

    private let palette: [Color] = [
        .blue, .green, .orange, .purple, .pink, .teal, .indigo, .red
    ]

    var body: some View {
        NavigationView {
            ScrollView {
                VStack(spacing: 16) {
                    GradientPageHeader(
                        title: "统计",
                        subtitle: "经营数据一览",
                        icon: "chart.pie.fill",
                        badges: ["chart.bar.fill", "person.2.fill", "yensign.circle.fill"]
                    )
                    if isLoading && dashboard == nil {
                        ProgressView("加载统计…")
                            .padding(.vertical, 60)
                    } else if let dashboard {
                        if let metrics = dashboard.metrics {
                            LazyVGrid(
                                columns: [GridItem(.flexible()), GridItem(.flexible())],
                                spacing: 10
                            ) {
                                MetricTile(
                                    title: "本年度合同额",
                                    value: "¥\(Money.compact(metrics.yearContractAmount))",
                                    color: .blue
                                )
                                MetricTile(
                                    title: "本季度回款金额",
                                    value: "¥\(Money.compact(metrics.quarterCollectionAmount))",
                                    color: .green
                                )
                                MetricTile(
                                    title: "本月发货件数",
                                    value: "\(metrics.monthDeliveryQty) 件",
                                    color: .orange
                                )
                            }
                        }

                        annualCard(dashboard.charts)
                        customerShareCard(dashboard.charts)
                        salerShareCard(contractCharts, fallbackYear: dashboard.year)
                    } else {
                        Text(errorMessage ?? "暂无统计数据")
                            .foregroundColor(.secondary)
                            .padding(.vertical, 60)
                    }
                }
                .padding(16)
            }
            .background(Color(.systemGroupedBackground))
            .navigationTitle("统计")
            .refreshable {
                await load()
            }
            .onAppear {
                if dashboard == nil {
                    Task { await load() }
                }
            }
        }
        .navigationViewStyle(.stack)
    }

    @ViewBuilder
    private func annualCard(_ charts: HomeCharts) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: 8) {
                Image(systemName: "chart.bar.xaxis")
                    .foregroundColor(.blue)
                Text("企业年度业绩")
                    .font(.headline)
                Spacer()
            }

            if charts.yearLabels.isEmpty || charts.yearValues.isEmpty {
                Text("暂无可用的年度业绩数据。")
                    .font(.subheadline)
                    .foregroundColor(.secondary)
                    .frame(maxWidth: .infinity, alignment: .leading)
            } else {
                let maxValue = max(charts.yearValues.max() ?? 0, 1)
                VStack(spacing: 8) {
                    ForEach(Array(charts.yearLabels.enumerated()), id: \.offset) { index, label in
                        let value = index < charts.yearValues.count ? charts.yearValues[index] : 0
                        HStack(spacing: 8) {
                            Text(label)
                                .font(.caption)
                                .foregroundColor(.secondary)
                                .frame(width: 38, alignment: .leading)
                            GeometryReader { geo in
                                ZStack(alignment: .leading) {
                                    Capsule()
                                        .fill(Color.blue.opacity(0.10))
                                    Capsule()
                                        .fill(Color.blue)
                                        .frame(width: max(4, geo.size.width * value / maxValue))
                                }
                            }
                            .frame(height: 10)
                            Text("¥\(Money.compact(value))")
                                .font(.caption2)
                                .foregroundColor(.secondary)
                                .frame(width: 66, alignment: .trailing)
                        }
                    }
                }
            }

            Text("按合同日期统计合同金额，2013 年起。")
                .font(.caption2)
                .foregroundColor(.secondary)
        }
        .padding(14)
        .background(Color(.secondarySystemGroupedBackground))
        .clipShape(RoundedRectangle(cornerRadius: 14))
    }

    @ViewBuilder
    private func customerShareCard(_ charts: HomeCharts) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: 8) {
                Image(systemName: "chart.pie")
                    .foregroundColor(.orange)
                Text("客户销售占比")
                    .font(.headline)
                Spacer()
                Text("本年度 TOP5")
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            let total = charts.pieValues.reduce(0, +)
            if charts.pieLabels.isEmpty || charts.pieValues.isEmpty || total <= 0 {
                Text("暂无可用的客户销售数据。")
                    .font(.subheadline)
                    .foregroundColor(.secondary)
                    .frame(maxWidth: .infinity, alignment: .leading)
            } else {
                VStack(spacing: 10) {
                    ForEach(Array(charts.pieLabels.enumerated()), id: \.offset) { index, label in
                        let value = index < charts.pieValues.count ? charts.pieValues[index] : 0
                        let ratio = total > 0 ? value / total : 0
                        HStack(spacing: 10) {
                            Circle()
                                .fill(palette[index % palette.count])
                                .frame(width: 9, height: 9)
                            Text(label)
                                .font(.subheadline)
                                .lineLimit(1)
                            Spacer()
                            Text(String(format: "%.1f%%", ratio * 100))
                                .font(.caption)
                                .fontWeight(.medium)
                                .foregroundColor(palette[index % palette.count])
                            Text("¥\(Money.compact(value))")
                                .font(.caption2)
                                .foregroundColor(.secondary)
                                .frame(width: 62, alignment: .trailing)
                        }
                        GeometryReader { geo in
                            ZStack(alignment: .leading) {
                                Capsule()
                                    .fill(Color.gray.opacity(0.12))
                                Capsule()
                                    .fill(palette[index % palette.count])
                                    .frame(width: max(3, geo.size.width * ratio))
                            }
                        }
                        .frame(height: 6)
                    }
                }
                HStack {
                    Text("本年度合计")
                        .font(.caption)
                        .foregroundColor(.secondary)
                    Spacer()
                    Text("¥\(Money.string(total, decimals: true))")
                        .font(.subheadline)
                        .fontWeight(.semibold)
                }
                .padding(.top, 4)
            }
        }
        .padding(14)
        .background(Color(.secondarySystemGroupedBackground))
        .clipShape(RoundedRectangle(cornerRadius: 14))
    }

    @ViewBuilder
    private func salerShareCard(_ charts: ContractCharts?, fallbackYear: Int?) -> some View {
        let displayYear = charts?.year ?? fallbackYear ?? Calendar.current.component(.year, from: Date())
        let points = charts?.salesman ?? []
        let labels = points.map(\.name)
        let values = points.map(\.value)
        let total = values.reduce(0, +)
        let slices = values.enumerated().map { index, value in
            SharePieSlice(
                value: value,
                color: palette[index % palette.count]
            )
        }

        VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: 8) {
                Image(systemName: "person.2.circle")
                    .foregroundColor(.purple)
                Text("\(displayYear)年度业务员销售业绩占比")
                    .font(.headline)
                    .lineLimit(2)
                Spacer()
                Text("占比")
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            if labels.isEmpty || values.isEmpty || total <= 0 {
                Text("暂无可用的业务员销售数据。")
                    .font(.subheadline)
                    .foregroundColor(.secondary)
                    .frame(maxWidth: .infinity, alignment: .leading)
            } else {
                SharePieChart(slices: slices, total: total)
                    .frame(height: 170)
                    .padding(.vertical, 4)

                VStack(spacing: 10) {
                    ForEach(Array(labels.enumerated()), id: \.offset) { index, label in
                        let value = index < values.count ? values[index] : 0
                        let ratio = total > 0 ? value / total : 0
                        HStack(spacing: 10) {
                            Circle()
                                .fill(palette[index % palette.count])
                                .frame(width: 9, height: 9)
                            Text(label)
                                .font(.subheadline)
                                .lineLimit(1)
                            Spacer()
                            Text(String(format: "%.1f%%", ratio * 100))
                                .font(.caption)
                                .fontWeight(.medium)
                                .foregroundColor(palette[index % palette.count])
                            Text("¥\(Money.compact(value))")
                                .font(.caption2)
                                .foregroundColor(.secondary)
                                .frame(width: 62, alignment: .trailing)
                        }
                        GeometryReader { geo in
                            ZStack(alignment: .leading) {
                                Capsule()
                                    .fill(Color.gray.opacity(0.12))
                                Capsule()
                                    .fill(palette[index % palette.count])
                                    .frame(width: max(3, geo.size.width * ratio))
                            }
                        }
                        .frame(height: 6)
                    }
                }
                HStack {
                    Text("本年度合计")
                        .font(.caption)
                        .foregroundColor(.secondary)
                    Spacer()
                    Text("¥\(Money.string(total, decimals: true))")
                        .font(.subheadline)
                        .fontWeight(.semibold)
                }
                .padding(.top, 4)
            }
        }
        .padding(14)
        .background(Color(.secondarySystemGroupedBackground))
        .clipShape(RoundedRectangle(cornerRadius: 14))
    }

    private func load() async {
        isLoading = true
        do {
            dashboard = try await APIClient.shared.homeDashboard()
            contractCharts = try? await APIClient.shared.contractCharts()
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }
}

private struct SharePieSlice {
    let value: Double
    let color: Color
}

private struct SharePieChart: View {
    let slices: [SharePieSlice]
    let total: Double

    var body: some View {
        Canvas { context, size in
            guard total > 0 else { return }
            let radius = min(size.width, size.height) / 2
            let center = CGPoint(x: size.width / 2, y: size.height / 2)
            var startDegrees = -90.0

            for slice in slices where slice.value > 0 {
                let sweep = slice.value / total * 360
                var path = Path()
                path.move(to: center)
                path.addArc(
                    center: center,
                    radius: radius,
                    startAngle: .degrees(startDegrees),
                    endAngle: .degrees(startDegrees + sweep),
                    clockwise: false
                )
                path.closeSubpath()
                context.fill(path, with: .color(slice.color))
                startDegrees += sweep
            }
        }
        .accessibilityLabel("销售占比饼状图")
    }
}

private struct MetricTile: View {
    let title: String
    let value: String
    let color: Color

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title)
                .font(.caption2)
                .foregroundColor(.secondary)
            Text(value)
                .font(.subheadline)
                .fontWeight(.semibold)
                .foregroundColor(color)
                .lineLimit(1)
                .minimumScaleFactor(0.7)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(10)
        .background(color.opacity(0.08))
        .clipShape(RoundedRectangle(cornerRadius: 10))
    }
}

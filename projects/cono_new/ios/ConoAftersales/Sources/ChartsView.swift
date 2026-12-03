import SwiftUI

struct ChartsView: View {
    @EnvironmentObject private var auth: AuthStore

    @State private var serviceCharts: ServiceCharts?
    @State private var detailCharts: ServiceDetailCharts?
    @State private var isLoading = false
    @State private var hasLoaded = false
    @State private var errorMessage: String?

    private var hasAccess: Bool {
        auth.can("service_list") || auth.can("servicedetail_list")
    }

    var body: some View {
        NavigationView {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    if !hasAccess {
                        Text("当前账号没有查看统计数据的权限。")
                            .font(.subheadline)
                            .foregroundColor(.secondary)
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 40)
                    } else if isLoading && serviceCharts == nil && detailCharts == nil {
                        HStack {
                            Spacer()
                            ProgressView("加载中…")
                            Spacer()
                        }
                        .padding(.vertical, 60)
                    } else {
                        if let serviceCharts, auth.can("service_list") {
                            sectionHeader("售后服务")
                            ChartCard(
                                title: "本年度每月售后数量",
                                subtitle: "合计 \(serviceCharts.chartMonthValues.reduce(0, +)) 条"
                            ) {
                                MonthlyBarChart(
                                    labels: serviceCharts.chartMonths,
                                    values: serviceCharts.chartMonthValues,
                                    color: .blue
                                )
                            }
                            ChartCard(
                                title: "近三年售后数量",
                                subtitle: "按年度合计"
                            ) {
                                YearBarChart(series: serviceCharts.chartThreeYears, color: .blue)
                            }
                            ChartCard(
                                title: "本年度客户前五",
                                subtitle: "按售后单量"
                            ) {
                                HorizontalBarChart(
                                    labels: serviceCharts.chartCustomerLabels,
                                    values: serviceCharts.chartCustomerValues,
                                    color: .blue
                                )
                            }
                        }

                        if let detailCharts, auth.can("servicedetail_list") {
                            sectionHeader("维修记录")
                            ChartCard(
                                title: "本年度每月维修数量",
                                subtitle: "合计 \(detailCharts.chartMonthValues.reduce(0, +)) 条"
                            ) {
                                MonthlyBarChart(
                                    labels: detailCharts.chartMonths,
                                    values: detailCharts.chartMonthValues,
                                    color: .orange
                                )
                            }
                            ChartCard(
                                title: "近三年维修数量",
                                subtitle: "按年度合计"
                            ) {
                                YearBarChart(series: detailCharts.chartThreeYears, color: .orange)
                            }
                            ChartCard(
                                title: "本月维修人员占比",
                                subtitle: "按维修记录数量"
                            ) {
                                HorizontalBarChart(
                                    labels: detailCharts.chartRepairmanLabels,
                                    values: detailCharts.chartRepairmanValues,
                                    color: .orange
                                )
                            }
                        }

                        if let errorMessage {
                            VStack(spacing: 8) {
                                Text(errorMessage)
                                    .font(.footnote)
                                    .foregroundColor(.red)
                                    .multilineTextAlignment(.center)
                                Button("重新加载") {
                                    Task { await load() }
                                }
                            }
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 20)
                        }
                    }
                }
                .padding(16)
            }
            .background(Color(.systemGroupedBackground).ignoresSafeArea())
            .navigationTitle("统计")
            .toolbar {
                ToolbarItem(placement: .navigationBarTrailing) {
                    Button {
                        Task { await load() }
                    } label: {
                        if isLoading {
                            ProgressView()
                        } else {
                            Image(systemName: "arrow.clockwise")
                        }
                    }
                    .disabled(isLoading)
                }
            }
            .onAppear {
                guard !hasLoaded else { return }
                hasLoaded = true
                Task { await load() }
            }
        }
        .navigationViewStyle(.stack)
    }

    private func sectionHeader(_ title: String) -> some View {
        Text(title)
            .font(.title3)
            .fontWeight(.semibold)
            .padding(.top, 4)
    }

    private func load() async {
        guard !isLoading else { return }
        isLoading = true
        errorMessage = nil

        if auth.can("service_list") {
            do {
                serviceCharts = try await APIClient.shared.serviceCharts()
            } catch {
                errorMessage = error.localizedDescription
            }
        }

        if auth.can("servicedetail_list") {
            do {
                detailCharts = try await APIClient.shared.serviceDetailCharts()
            } catch {
                errorMessage = error.localizedDescription
            }
        }

        isLoading = false
    }
}

private struct ChartCard<Content: View>: View {
    let title: String
    let subtitle: String?
    let content: Content

    init(title: String, subtitle: String? = nil, @ViewBuilder content: () -> Content) {
        self.title = title
        self.subtitle = subtitle
        self.content = content()
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            VStack(alignment: .leading, spacing: 2) {
                Text(title)
                    .font(.headline)
                if let subtitle {
                    Text(subtitle)
                        .font(.caption)
                        .foregroundColor(.secondary)
                }
            }
            content
        }
        .padding(14)
        .background(
            RoundedRectangle(cornerRadius: 14)
                .fill(Color(.systemBackground))
        )
        .overlay(
            RoundedRectangle(cornerRadius: 14)
                .stroke(Color(.separator).opacity(0.35), lineWidth: 0.5)
        )
    }
}

private struct MonthlyBarChart: View {
    let labels: [String]
    let values: [Int]
    let color: Color

    var body: some View {
        let maxValue = max(values.max() ?? 0, 1)
        HStack(alignment: .bottom, spacing: 4) {
            ForEach(Array(values.indices), id: \.self) { index in
                VStack(spacing: 4) {
                    Text(values[index] == 0 ? "" : "\(values[index])")
                        .font(.system(size: 8))
                        .foregroundColor(.secondary)
                    RoundedRectangle(cornerRadius: 2)
                        .fill(color.opacity(values[index] == 0 ? 0.2 : 1))
                        .frame(height: max(2, CGFloat(values[index]) / CGFloat(maxValue) * 100))
                    Text(shortLabel(index))
                        .font(.system(size: 8))
                        .foregroundColor(.secondary)
                }
                .frame(maxWidth: .infinity)
            }
        }
        .frame(height: 150, alignment: .bottom)
    }

    private func shortLabel(_ index: Int) -> String {
        guard labels.indices.contains(index) else { return "" }
        return labels[index].replacingOccurrences(of: "月", with: "")
    }
}

private struct YearBarChart: View {
    let series: [YearValues]
    let color: Color

    var body: some View {
        MonthlyBarChart(
            labels: series.map { "\($0.year)" },
            values: series.map { $0.values.reduce(0, +) },
            color: color
        )
    }
}

private struct HorizontalBarChart: View {
    let labels: [String]
    let values: [Int]
    let color: Color

    var body: some View {
        let maxValue = max(values.max() ?? 0, 1)
        VStack(spacing: 10) {
            if labels.isEmpty {
                Text("暂无数据")
                    .font(.footnote)
                    .foregroundColor(.secondary)
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 20)
            } else {
                ForEach(Array(labels.indices), id: \.self) { index in
                    HStack(spacing: 8) {
                        Text(labels[index])
                            .font(.caption)
                            .lineLimit(1)
                            .frame(width: 78, alignment: .leading)
                        GeometryReader { geometry in
                            ZStack(alignment: .leading) {
                                RoundedRectangle(cornerRadius: 4)
                                    .fill(Color(.secondarySystemBackground))
                                RoundedRectangle(cornerRadius: 4)
                                    .fill(color)
                                    .frame(width: geometry.size.width * CGFloat(values.indices.contains(index) ? values[index] : 0) / CGFloat(maxValue))
                            }
                        }
                        .frame(height: 14)
                        Text(values.indices.contains(index) ? "\(values[index])" : "-")
                            .font(.caption2)
                            .foregroundColor(.secondary)
                            .frame(width: 28, alignment: .trailing)
                    }
                }
            }
        }
    }
}

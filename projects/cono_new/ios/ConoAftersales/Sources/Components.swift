import SwiftUI

struct ModuleTabItem: Identifiable {
    let id: String
    let title: String
    let icon: String
    let color: Color
}

/// A compact, scrollable secondary navigation bar used inside each main tab.
struct ModuleTabBar: View {
    let items: [ModuleTabItem]
    @Binding var selection: String

    var body: some View {
        ScrollViewReader { proxy in
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 8) {
                    ForEach(items) { item in
                        Button {
                            withAnimation(.easeInOut(duration: 0.2)) {
                                selection = item.id
                            }
                        } label: {
                            Label(item.title, systemImage: item.icon)
                                .font(.subheadline.weight(selection == item.id ? .semibold : .medium))
                                .foregroundColor(selection == item.id ? .white : item.color)
                                .padding(.horizontal, 13)
                                .padding(.vertical, 9)
                                .background(selection == item.id ? item.color : item.color.opacity(0.1))
                                .clipShape(Capsule())
                        }
                        .buttonStyle(.plain)
                        .id(item.id)
                    }
                }
                .padding(.horizontal, 16)
                .padding(.vertical, 8)
            }
            .onChange(of: selection) { value in
                withAnimation(.easeInOut(duration: 0.2)) {
                    proxy.scrollTo(value, anchor: .center)
                }
            }
        }
        .background(Color(.systemBackground))
        .overlay(alignment: .bottom) {
            Divider()
        }
    }
}

struct StatusBadge: View {
    let text: String
    let color: Color

    var body: some View {
        Text(text)
            .font(.caption2)
            .fontWeight(.medium)
            .padding(.horizontal, 7)
            .padding(.vertical, 3)
            .foregroundColor(color)
            .background(color.opacity(0.12))
            .clipShape(Capsule())
    }
}

struct InfoRow: View {
    let title: String
    let value: String?

    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            Text(title)
                .foregroundColor(.secondary)
                .frame(width: 82, alignment: .leading)
            Text(value?.isEmpty == false ? value! : "-")
                .frame(maxWidth: .infinity, alignment: .leading)
        }
        .font(.subheadline)
    }
}

struct ServiceRowView: View {
    let service: Service

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(alignment: .firstTextBaseline) {
                Text(service.serviceNumber)
                    .font(.headline)
                Spacer()
                Text(service.date)
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            Text(service.customerName ?? "未知客户")
                .font(.subheadline)
                .foregroundColor(.primary)

            HStack(spacing: 6) {
                Text(service.productcategoryName ?? "-")
                Text("·")
                Text(service.productModel ?? "-")
                if let productNumber = service.productNumber, !productNumber.isEmpty {
                    Text("·")
                    Text(productNumber)
                }
            }
            .font(.caption)
            .foregroundColor(.secondary)
            .lineLimit(1)

            HStack(spacing: 6) {
                StatusBadge(
                    text: service.warrantyDisplay ?? "质保",
                    color: service.warranty == 2 ? .green : .orange
                )
                StatusBadge(
                    text: service.warrantyEndDisplay ?? "状态",
                    color: service.warrantyEnd == 2 ? .green : .orange
                )
                StatusBadge(
                    text: service.returnStatusDisplay ?? "返件",
                    color: service.returnStatus == 2 ? .blue : .gray
                )
                Spacer()
                if let repairman = service.repairmanName, !repairman.isEmpty {
                    Text(repairman)
                        .font(.caption2)
                        .foregroundColor(.secondary)
                }
            }
        }
        .padding(.vertical, 5)
    }
}

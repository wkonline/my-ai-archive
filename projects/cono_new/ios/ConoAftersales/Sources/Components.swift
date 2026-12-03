import SwiftUI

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

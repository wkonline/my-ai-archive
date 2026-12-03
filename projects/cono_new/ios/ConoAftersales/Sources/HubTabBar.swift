import SwiftUI

struct HubTab: Identifiable, Equatable {
    let id: String
    let title: String
    let icon: String
}

struct HubTabBar: View {
    @Binding var selection: String
    let tabs: [HubTab]

    var body: some View {
        ScrollViewReader { proxy in
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 8) {
                    ForEach(tabs) { tab in
                        Button {
                            withAnimation(.easeInOut(duration: 0.18)) {
                                selection = tab.id
                            }
                        } label: {
                            HStack(spacing: 5) {
                                Image(systemName: tab.icon)
                                    .font(.caption)
                                Text(tab.title)
                                    .font(.subheadline.weight(.semibold))
                                    .lineLimit(1)
                            }
                            .padding(.horizontal, 13)
                            .padding(.vertical, 8)
                            .foregroundColor(selection == tab.id ? .white : .primary)
                            .background(
                                Capsule().fill(
                                    selection == tab.id
                                        ? Color.accentColor
                                        : Color(.secondarySystemBackground)
                                )
                            )
                        }
                        .buttonStyle(.plain)
                        .id(tab.id)
                    }
                }
                .padding(.horizontal, 12)
                .padding(.vertical, 8)
            }
            .onChange(of: selection) { value in
                withAnimation(.easeInOut(duration: 0.18)) {
                    proxy.scrollTo(value, anchor: .center)
                }
            }
        }
        .background(Color(.systemGroupedBackground))
    }
}

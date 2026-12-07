import SwiftUI

enum AppTheme {
    static let accent = Color(red: 0.04, green: 0.45, blue: 0.95)
    static let accentSoft = Color(red: 0.04, green: 0.45, blue: 0.95).opacity(0.12)
    static let gradient = LinearGradient(
        colors: [Color(red: 0.05, green: 0.36, blue: 0.92),
                 Color(red: 0.10, green: 0.62, blue: 0.98)],
        startPoint: .topLeading,
        endPoint: .bottomTrailing
    )
    static let page = Color(.systemGroupedBackground)
    static let card = Color(.secondarySystemGroupedBackground)
    static let corner: CGFloat = 18
}

struct SectionCard<Content: View>: View {
    private let title: String?
    private let icon: String?
    private let content: Content

    init(_ title: String? = nil, icon: String? = nil, @ViewBuilder content: () -> Content) {
        self.title = title
        self.icon = icon
        self.content = content()
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if let title {
                HStack(spacing: 7) {
                    if let icon {
                        Image(systemName: icon)
                            .font(.caption.weight(.semibold))
                            .foregroundColor(AppTheme.accent)
                    }
                    Text(title)
                        .font(.footnote.weight(.semibold))
                        .foregroundColor(.secondary)
                    Spacer()
                }
                .padding(.horizontal, 16)
                .padding(.top, 14)
            }
            content
                .padding(.horizontal, 16)
                .padding(.vertical, 12)
        }
        .background(AppTheme.card)
        .clipShape(RoundedRectangle(cornerRadius: AppTheme.corner, style: .continuous))
        .overlay(
            RoundedRectangle(cornerRadius: AppTheme.corner, style: .continuous)
                .strokeBorder(Color.primary.opacity(0.045), lineWidth: 1)
        )
    }
}

struct ModuleLinkRow: View {
    let title: String
    let icon: String
    var tint: Color = AppTheme.accent

    var body: some View {
        HStack(spacing: 12) {
            ZStack {
                RoundedRectangle(cornerRadius: 10, style: .continuous)
                    .fill(tint.opacity(0.13))
                    .frame(width: 34, height: 34)
                Image(systemName: icon)
                    .font(.system(size: 15, weight: .semibold))
                    .foregroundColor(tint)
            }
            Text(title)
                .font(.subheadline.weight(.medium))
                .foregroundColor(.primary)
            Spacer()
            Image(systemName: "chevron.right")
                .font(.caption.weight(.semibold))
                .foregroundColor(Color.secondary.opacity(0.55))
        }
        .padding(.vertical, 7)
        .contentShape(Rectangle())
    }
}

struct ModuleTile: View {
    let module: AdminModule

    var body: some View {
        VStack(alignment: .leading, spacing: 9) {
            ZStack {
                RoundedRectangle(cornerRadius: 12, style: .continuous)
                    .fill(module.tint.opacity(0.13))
                    .frame(width: 38, height: 38)
                Image(systemName: module.icon)
                    .font(.system(size: 17, weight: .semibold))
                    .foregroundColor(module.tint)
            }
            Text(module.title)
                .font(.subheadline.weight(.semibold))
                .foregroundColor(.primary)
                .lineLimit(1)
            Text(module.subtitle)
                .font(.caption2)
                .foregroundColor(.secondary)
                .lineLimit(1)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(12)
        .background(Color(.tertiarySystemGroupedBackground))
        .clipShape(RoundedRectangle(cornerRadius: 15, style: .continuous))
        .overlay(
            RoundedRectangle(cornerRadius: 15, style: .continuous)
                .strokeBorder(Color.primary.opacity(0.045), lineWidth: 1)
        )
    }
}

struct EmptyStateView: View {
    let icon: String
    let title: String
    var message: String?

    var body: some View {
        VStack(spacing: 10) {
            ZStack {
                Circle()
                    .fill(AppTheme.accentSoft)
                    .frame(width: 64, height: 64)
                Image(systemName: icon)
                    .font(.system(size: 26, weight: .medium))
                    .foregroundColor(AppTheme.accent)
            }
            Text(title)
                .font(.subheadline.weight(.semibold))
            if let message {
                Text(message)
                    .font(.caption)
                    .foregroundColor(.secondary)
                    .multilineTextAlignment(.center)
            }
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 36)
    }
}

struct PrimaryButtonStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.headline)
            .foregroundColor(.white)
            .frame(maxWidth: .infinity)
            .padding(.vertical, 13)
            .background(AppTheme.gradient)
            .clipShape(RoundedRectangle(cornerRadius: 13, style: .continuous))
            .opacity(configuration.isPressed ? 0.85 : 1)
    }
}

struct GradientPageHeader: View {
    let title: String
    let subtitle: String
    let icon: String
    var badges: [String] = []

    var body: some View {
        HStack(alignment: .center, spacing: 14) {
            ZStack {
                Circle()
                    .fill(Color.white.opacity(0.2))
                    .frame(width: 54, height: 54)
                Image(systemName: icon)
                    .font(.system(size: 24, weight: .semibold))
                    .foregroundColor(.white)
            }
            VStack(alignment: .leading, spacing: 4) {
                Text(title)
                    .font(.title2.weight(.bold))
                    .foregroundColor(.white)
                Text(subtitle)
                    .font(.caption)
                    .foregroundColor(.white.opacity(0.85))
                    .lineLimit(1)
            }
            Spacer(minLength: 8)
            HStack(spacing: 8) {
                ForEach(Array(badges.prefix(3)), id: \.self) { badge in
                    Image(systemName: badge)
                        .font(.system(size: 13, weight: .semibold))
                        .foregroundColor(.white)
                        .frame(width: 30, height: 30)
                        .background(Color.white.opacity(0.16))
                        .clipShape(Circle())
                }
            }
        }
        .padding(.horizontal, 18)
        .padding(.vertical, 18)
        .background(
            ZStack {
                AppTheme.gradient
                Circle()
                    .fill(Color.white.opacity(0.08))
                    .frame(width: 130, height: 130)
                    .offset(x: 120, y: -55)
                Circle()
                    .fill(Color.white.opacity(0.06))
                    .frame(width: 80, height: 80)
                    .offset(x: -150, y: 45)
            }
        )
        .clipShape(RoundedRectangle(cornerRadius: 22, style: .continuous))
        .shadow(color: AppTheme.accent.opacity(0.22), radius: 12, x: 0, y: 6)
    }
}

struct ProfileHeaderCard: View {
    let name: String
    let role: String
    let department: String
    let server: String

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack(spacing: 14) {
                ZStack {
                    Circle()
                        .fill(Color.white.opacity(0.22))
                        .frame(width: 58, height: 58)
                    Text(String(name.prefix(1)))
                        .font(.title2.weight(.bold))
                        .foregroundColor(.white)
                }
                VStack(alignment: .leading, spacing: 4) {
                    Text(name)
                        .font(.title3.weight(.bold))
                        .foregroundColor(.white)
                    Text(role.isEmpty ? "科诺售后服务" : role)
                        .font(.caption.weight(.medium))
                        .foregroundColor(.white.opacity(0.85))
                    if !department.isEmpty {
                        Text(department)
                            .font(.caption2)
                            .foregroundColor(.white.opacity(0.75))
                    }
                }
                Spacer()
            }
            HStack(spacing: 6) {
                Image(systemName: "network")
                    .font(.caption2)
                Text(server)
                    .font(.caption2)
                    .lineLimit(1)
            }
            .foregroundColor(.white.opacity(0.8))
            HStack(spacing: 8) {
                ForEach(["person.badge.key.fill", "building.2.fill", "iphone"], id: \.self) { icon in
                    Image(systemName: icon)
                        .font(.system(size: 12, weight: .semibold))
                        .foregroundColor(.white)
                        .frame(width: 26, height: 26)
                        .background(Color.white.opacity(0.16))
                        .clipShape(Circle())
                }
            }
        }
        .padding(18)
        .background(AppTheme.gradient)
        .clipShape(RoundedRectangle(cornerRadius: 22, style: .continuous))
        .shadow(color: AppTheme.accent.opacity(0.25), radius: 14, x: 0, y: 8)
    }
}

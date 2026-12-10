import SwiftUI
import UIKit

struct AnnouncementDetailView: View {
    let announcement: Announcement
    @ObservedObject private var store = AnnouncementStore.shared

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                HStack(spacing: 6) {
                    Text(announcement.kindText)
                        .font(.caption)
                        .padding(.horizontal, 7)
                        .padding(.vertical, 2)
                        .background(AppTheme.accentSoft)
                        .foregroundColor(AppTheme.accent)
                        .cornerRadius(4)
                    if announcement.isTop {
                        Text("置顶")
                            .font(.caption)
                            .padding(.horizontal, 7)
                            .padding(.vertical, 2)
                            .background(Color.red.opacity(0.12))
                            .foregroundColor(.red)
                            .cornerRadius(4)
                    }
                }

                Text(announcement.title)
                    .font(.title3.weight(.semibold))
                    .fixedSize(horizontal: false, vertical: true)

                Text("\(announcement.publisherName ?? "") · \(announcement.shortTime)")
                    .font(.caption)
                    .foregroundColor(.secondary)

                Divider()

                Text(announcement.content ?? "")
                    .font(.body)
                    .lineSpacing(6)
                    .textSelection(.enabled)
                    .frame(maxWidth: .infinity, alignment: .leading)

                if !announcement.attachments.isEmpty {
                    Divider()
                    VStack(alignment: .leading, spacing: 8) {
                        Text("附件")
                            .font(.subheadline.weight(.semibold))
                        ForEach(announcement.attachments) { attachment in
                            AttachmentRow(attachment: attachment)
                        }
                    }
                }
            }
            .padding(16)
        }
        .navigationTitle("公告详情")
        .navigationBarTitleDisplayMode(.inline)
        .task {
            await store.markRead(announcement)
        }
    }
}

private struct AttachmentRow: View {
    let attachment: AnnouncementAttachment

    var body: some View {
        Button {
            if let url = APIClient.shared.absoluteURL(attachment.downloadUrl) {
                UIApplication.shared.open(url)
            }
        } label: {
            HStack(spacing: 10) {
                Image(systemName: "paperclip")
                    .foregroundColor(AppTheme.accent)
                VStack(alignment: .leading, spacing: 2) {
                    Text(attachment.displayName)
                        .font(.subheadline)
                        .foregroundColor(.primary)
                        .lineLimit(2)
                    Text(attachment.sizeText)
                        .font(.caption2)
                        .foregroundColor(.secondary)
                }
                Spacer()
                Image(systemName: "arrow.down.circle")
                    .foregroundColor(AppTheme.accent)
            }
            .padding(.vertical, 4)
        }
        .buttonStyle(.plain)
    }
}

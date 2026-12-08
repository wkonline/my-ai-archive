import SwiftUI

struct SystemSettingFormView: View {
    @State private var siteTitle = ""
    @State private var pageSize = "50"
    @State private var isLoading = true
    @State private var isSaving = false
    @State private var message: String?
    @State private var isError = false

    var body: some View {
        Form {
            Section {
                TextField("网站标题", text: $siteTitle)
                TextField("列表每页条数", text: $pageSize)
                    .keyboardType(.numberPad)
            } footer: {
                Text("每页条数范围 1–200，保存后对所有列表生效。")
            }

            if let message {
                Section {
                    Text(message)
                        .font(.subheadline)
                        .foregroundColor(isError ? .red : .green)
                }
            }

            Section {
                Button {
                    Task { await save() }
                } label: {
                    HStack {
                        Spacer()
                        if isSaving {
                            ProgressView()
                        } else {
                            Text("保存设置")
                        }
                        Spacer()
                    }
                }
                .disabled(isSaving)
            }
        }
        .task { await load() }
        .overlay {
            if isLoading {
                ProgressView("加载中…")
                    .padding(20)
                    .background(Color(.systemBackground).opacity(0.9))
                    .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
            }
        }
    }

    private func load() async {
        guard isLoading else { return }
        if let json = try? await APIClient.shared.adminJSON(path: "system-setting/"),
           let dict = Self.firstSetting(from: json) {
            siteTitle = dict["site_title"] as? String ?? ""
            if let size = dict["page_size"] as? Int {
                pageSize = String(size)
            } else if let size = dict["page_size"] as? NSNumber {
                pageSize = size.stringValue
            }
        }
        isLoading = false
    }

    private static func firstSetting(from json: Any) -> [String: Any]? {
        if let dict = json as? [String: Any] {
            if let results = dict["results"] as? [[String: Any]] {
                return results.first
            }
            if dict["site_title"] != nil || dict["page_size"] != nil {
                return dict
            }
        }
        if let list = json as? [[String: Any]] {
            return list.first
        }
        return nil
    }

    private func save() async {
        guard !isSaving else { return }
        isSaving = true
        defer { isSaving = false }
        let size = min(max(Int(pageSize) ?? 50, 1), 200)
        do {
            _ = try await APIClient.shared.adminSend(
                path: "system-setting/1/",
                method: "PATCH",
                payload: ["site_title": siteTitle, "page_size": size]
            )
            message = "设置已保存"
            isError = false
        } catch {
            message = error.localizedDescription
            isError = true
        }
    }
}

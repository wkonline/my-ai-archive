import Foundation

struct PermissionItem: Identifiable {
    let id: String
    let label: String
    let url: String?
}

struct PermissionGroup: Identifiable {
    let id = UUID()
    let name: String
    let items: [PermissionItem]
}

enum PermissionParser {
    static func groups(_ raw: Any?, labelKey: String) -> [PermissionGroup] {
        guard let groups = raw as? [[String: Any]] else { return [] }
        return groups.compactMap { group -> PermissionGroup? in
            let name = group["name"] as? String ?? ""
            let items = (group["items"] as? [[String: Any]] ?? []).compactMap { item -> PermissionItem? in
                if labelKey == "title" {
                    guard let title = item["title"] as? String, !title.isEmpty else { return nil }
                    return PermissionItem(id: title, label: title, url: item["url"] as? String)
                }
                guard let code = item["code"] as? String, !code.isEmpty else { return nil }
                let label = item["label"] as? String ?? code
                return PermissionItem(id: code, label: label, url: nil)
            }
            guard !items.isEmpty else { return nil }
            return PermissionGroup(name: name, items: items)
        }
    }
}

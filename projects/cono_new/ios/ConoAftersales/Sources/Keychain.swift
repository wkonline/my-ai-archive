import Foundation
import Security

enum Keychain {
    private static let service = "com.cono.aftersales"

    static func set(_ value: String, for key: String) {
        let data = Data(value.utf8)
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: key
        ]
        SecItemDelete(query as CFDictionary)
        var attributes = query
        attributes[kSecValueData as String] = data
        attributes[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlock
        SecItemAdd(attributes as CFDictionary, nil)
    }

    static func get(_ key: String) -> String? {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: key,
            kSecReturnData as String: true,
            kSecMatchLimit as String: kSecMatchLimitOne
        ]
        var result: AnyObject?
        guard SecItemCopyMatching(query as CFDictionary, &result) == errSecSuccess,
              let data = result as? Data else {
            return nil
        }
        return String(data: data, encoding: .utf8)
    }

    static func delete(_ key: String) {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: key
        ]
        SecItemDelete(query as CFDictionary)
    }
}

@MainActor
final class TokenStore {
    static let shared = TokenStore()

    private let accessKey = "access_token"
    private let refreshKey = "refresh_token"
    private let userKey = "current_user"
    private let expiresKey = "token_expires_at"

    var accessToken: String? {
        Keychain.get(accessKey)
    }

    var refreshToken: String? {
        Keychain.get(refreshKey)
    }

    var user: UserInfo? {
        guard let raw = Keychain.get(userKey), let data = raw.data(using: .utf8) else {
            return nil
        }
        return try? JSONDecoder().decode(UserInfo.self, from: data)
    }

    func save(_ response: LoginResponse) {
        Keychain.set(response.access, for: accessKey)
        Keychain.set(response.refresh, for: refreshKey)
        if let expiresAt = response.expiresAt {
            Keychain.set(String(expiresAt), for: expiresKey)
        }
        if let data = try? JSONEncoder().encode(response.user),
           let raw = String(data: data, encoding: .utf8) {
            Keychain.set(raw, for: userKey)
        }
    }

    func saveAccess(_ access: String) {
        Keychain.set(access, for: accessKey)
    }

    func clear() {
        Keychain.delete(accessKey)
        Keychain.delete(refreshKey)
        Keychain.delete(userKey)
        Keychain.delete(expiresKey)
    }
}

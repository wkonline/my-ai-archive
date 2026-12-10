import Foundation

@MainActor
final class AuthStore: ObservableObject {
    @Published private(set) var user: UserInfo?
    @Published private(set) var isLoggedIn: Bool = false
    @Published var errorMessage: String?

    private var authObserver: NSObjectProtocol?

    init() {
        if let user = TokenStore.shared.user, TokenStore.shared.accessToken != nil {
            self.user = user
            self.isLoggedIn = true
        }
        authObserver = NotificationCenter.default.addObserver(
            forName: .conoAuthExpired,
            object: nil,
            queue: .main
        ) { [weak self] _ in
            Task { @MainActor in
                self?.logout()
            }
        }
    }

    deinit {
        if let authObserver {
            NotificationCenter.default.removeObserver(authObserver)
        }
    }

    var permissions: Set<String> {
        Set(user?.permissions ?? [])
    }

    func can(_ code: String) -> Bool {
        guard let user else { return false }
        if user.role == "admin" {
            return true
        }
        return permissions.contains(code)
    }

    func canAny(_ codes: [String]) -> Bool {
        guard let user else { return false }
        if user.role == "admin" {
            return true
        }
        return codes.contains { permissions.contains($0) }
    }

    func login(username: String, password: String, captchaKey: String, captchaCode: String) async {
        errorMessage = nil
        do {
            let response = try await APIClient.shared.login(
                username: username,
                password: password,
                captchaKey: captchaKey,
                captchaCode: captchaCode
            )
            TokenStore.shared.save(response)
            user = response.user
            isLoggedIn = true
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    func logout() {
        AnnouncementStore.shared.reset()
        TokenStore.shared.clear()
        user = nil
        isLoggedIn = false
    }
}

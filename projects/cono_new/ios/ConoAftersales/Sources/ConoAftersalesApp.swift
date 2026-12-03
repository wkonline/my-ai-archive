import SwiftUI

@main
struct ConoAftersalesApp: App {
    @StateObject private var auth = AuthStore()

    var body: some Scene {
        WindowGroup {
            Group {
                if auth.isLoggedIn {
                    ServiceListView()
                } else {
                    LoginView()
                }
            }
            .environmentObject(auth)
        }
    }
}

import Foundation

@MainActor
final class ProjectProgressStore: ObservableObject {
    @Published var records: [ProjectProgressRecord] = []
    @Published var total = 0
    @Published var isLoading = false
    @Published var errorMessage: String?

    func load() async {
        guard !isLoading else { return }
        isLoading = true
        do {
            let response = try await APIClient.shared.projectProgress()
            records = response.results
            total = response.count
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }
}

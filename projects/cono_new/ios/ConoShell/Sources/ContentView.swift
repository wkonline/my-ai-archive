import SwiftUI
import WebKit

final class WebViewModel: ObservableObject {
    weak var webView: WKWebView?
    @Published var canGoBack = false
    @Published var canGoForward = false

    func goBack() { webView?.goBack() }
    func goForward() { webView?.goForward() }
    func reload() { webView?.reload() }
}

struct ContentView: View {
    @AppStorage("serverURL") private var serverURL = "http://192.168.1.202:8001/"
    @StateObject private var model = WebViewModel()
    @State private var showSettings = false
    @State private var reloadToken = UUID()

    private var normalizedURL: URL? {
        var value = serverURL.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !value.isEmpty else { return nil }
        if !value.lowercased().hasPrefix("http://") && !value.lowercased().hasPrefix("https://") {
            value = "http://" + value
        }
        return URL(string: value)
    }

    var body: some View {
        NavigationView {
            Group {
                if let url = normalizedURL {
                    WebView(url: url, model: model)
                        .id(serverURL + reloadToken.uuidString)
                } else {
                    Text("请在设置中填写服务器地址")
                        .foregroundColor(.secondary)
                }
            }
            .navigationTitle("科诺售后")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItemGroup(placement: .bottomBar) {
                    Button { model.goBack() } label: {
                        Image(systemName: "chevron.left")
                    }
                    .disabled(!model.canGoBack)

                    Button { model.goForward() } label: {
                        Image(systemName: "chevron.right")
                    }
                    .disabled(!model.canGoForward)

                    Spacer()

                    Button { model.reload() } label: {
                        Image(systemName: "arrow.clockwise")
                    }

                    Button { showSettings = true } label: {
                        Image(systemName: "gearshape")
                    }
                }
            }
            .sheet(isPresented: $showSettings) {
                SettingsView(serverURL: $serverURL) {
                    showSettings = false
                    reloadToken = UUID()
                }
            }
        }
        .navigationViewStyle(.stack)
    }
}

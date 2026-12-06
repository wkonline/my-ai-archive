import SwiftUI
import WebKit

final class ChatWebModel: ObservableObject {
    weak var webView: WKWebView?
    @Published var canGoBack = false
    @Published var loading = false
    func back() { webView?.goBack() }
    func reload() { webView?.reload() }
}

struct ChatSite: UIViewRepresentable {
    @ObservedObject var model: ChatWebModel
    func makeCoordinator() -> Coordinator { Coordinator(model: model) }
    func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .default()
        let view = WKWebView(frame: .zero, configuration: config)
        view.allowsBackForwardNavigationGestures = true
        view.scrollView.contentInsetAdjustmentBehavior = .never
        view.navigationDelegate = context.coordinator
        model.webView = view
        view.load(URLRequest(url: URL(string: "https://chatgpt.com/")!))
        return view
    }
    func updateUIView(_ uiView: WKWebView, context: Context) {}
    final class Coordinator: NSObject, WKNavigationDelegate {
        let model: ChatWebModel
        init(model: ChatWebModel) { self.model = model }
        func webView(_ webView: WKWebView, didStartProvisionalNavigation navigation: WKNavigation!) {
            DispatchQueue.main.async { self.model.loading = true; self.model.canGoBack = webView.canGoBack }
        }
        func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
            DispatchQueue.main.async { self.model.loading = false; self.model.canGoBack = webView.canGoBack }
        }
        func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
            DispatchQueue.main.async { self.model.loading = false }
        }
    }
}

struct ChatView: View {
    @StateObject private var model = ChatWebModel()
    @State private var showSettings = false
    @State private var showSafari = false
    var body: some View {
        NavigationView {
            VStack(spacing: 0) {
                ChatSite(model: model).overlay(alignment: .top) {
                    if model.loading { ProgressView().progressViewStyle(LinearProgressViewStyle(tint: Color(red: 0.12, green: 0.65, blue: 0.48))).frame(maxWidth: .infinity).background(Color(UIColor.systemBackground).opacity(0.8)) }
                }
                HStack {
                    Button { model.back() } label: { Image(systemName: "chevron.left") }.disabled(!model.canGoBack)
                    Spacer()
                    Text("chatgpt.com").font(.footnote).foregroundColor(.secondary)
                    Spacer()
                    Button { model.reload() } label: { Image(systemName: "arrow.clockwise") }
                    Button { showSafari = true } label: { Image(systemName: "safari") }.padding(.leading, 12)
                }.padding(.horizontal, 20).padding(.vertical, 12).background(Color(UIColor.secondarySystemBackground))
            }
            .navigationTitle("ChatGPT")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .navigationBarTrailing) { Button { showSettings = true } label: { Image(systemName: "gearshape") } } }
            .sheet(isPresented: $showSettings) { settings }
            .sheet(isPresented: $showSafari) { SafariInfoView() }
        }.navigationViewStyle(.stack).accentColor(Color(red: 0.12, green: 0.65, blue: 0.48))
    }
    private var settings: some View {
        NavigationView {
            Form {
                Section(header: Text("ChatGPT 网页版")) {
                    HStack { Text("网址"); Spacer(); Text("https://chatgpt.com").foregroundColor(.secondary).font(.footnote) }
                    Button("重新载入") { model.reload(); showSettings = false }
                }
                Section { Text("在应用内使用 ChatGPT 官方网页版。登录状态由网站保存在本机 WebKit 数据中。") .font(.footnote).foregroundColor(.secondary) }
            }.navigationTitle("设置").navigationBarTitleDisplayMode(.inline).toolbar { ToolbarItem(placement: .confirmationAction) { Button("完成") { showSettings = false } } }
        }.navigationViewStyle(.stack)
    }
}

struct SafariInfoView: View {
    @Environment(\.presentationMode) private var presentationMode
    var body: some View {
        NavigationView {
            SafariSiteView().edgesIgnoringSafeArea(.bottom).navigationTitle("ChatGPT").navigationBarTitleDisplayMode(.inline)
                .toolbar { ToolbarItem(placement: .confirmationAction) { Button("完成") { presentationMode.wrappedValue.dismiss() } } }
        }.navigationViewStyle(.stack)
    }
}
struct SafariSiteView: UIViewRepresentable {
    func makeUIView(context: Context) -> WKWebView { let v = WKWebView(); v.load(URLRequest(url: URL(string: "https://chatgpt.com/")!)); return v }
    func updateUIView(_ uiView: WKWebView, context: Context) {}
}

import SwiftUI

struct SettingsView: View {
    @Environment(\.dismiss) private var dismiss
    @AppStorage("serverRoot") private var serverRoot = "http://192.168.1.202:8001"
    @State private var text = ""

    let onSaved: () -> Void

    var body: some View {
        NavigationView {
            Form {
                Section {
                    TextField("http://192.168.1.202:8001", text: $text)
                        .keyboardType(.URL)
                        .autocapitalization(.none)
                        .disableAutocorrection(true)
                } header: {
                    Text("服务器地址")
                } footer: {
                    Text("填写服务器根地址，不要带 /api。例如 http://192.168.1.202:8001")
                }
            }
            .navigationTitle("服务器设置")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("取消") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("保存") {
                        let value = text.trimmingCharacters(in: .whitespacesAndNewlines)
                        serverRoot = value.isEmpty ? "http://192.168.1.202:8001" : value
                        onSaved()
                        dismiss()
                    }
                }
            }
            .onAppear { text = serverRoot }
        }
    }
}

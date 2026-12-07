import SwiftUI

struct PasswordChangeView: View {
    @EnvironmentObject private var auth: AuthStore
    @Environment(\.dismiss) private var dismiss

    @State private var oldPassword = ""
    @State private var newPassword = ""
    @State private var confirmPassword = ""
    @State private var isSaving = false
    @State private var errorMessage: String?
    @State private var showSuccess = false

    private var canSubmit: Bool {
        !isSaving && !oldPassword.isEmpty && newPassword.count >= 6 && newPassword == confirmPassword
    }

    var body: some View {
        Form {
            Section {
                SecureField("当前密码", text: $oldPassword)
                SecureField("新密码（至少 6 位）", text: $newPassword)
                SecureField("确认新密码", text: $confirmPassword)
            }

            if !newPassword.isEmpty && newPassword.count < 6 {
                Text("新密码至少 6 位")
                    .font(.caption)
                    .foregroundColor(.orange)
            }
            if !confirmPassword.isEmpty && newPassword != confirmPassword {
                Text("两次输入的密码不一致")
                    .font(.caption)
                    .foregroundColor(.red)
            }
            if let errorMessage {
                Text(errorMessage)
                    .font(.subheadline)
                    .foregroundColor(.red)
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
                            Text("确认修改")
                        }
                        Spacer()
                    }
                }
                .disabled(!canSubmit)
            }
        }
        .navigationTitle("修改密码")
        .navigationBarTitleDisplayMode(.inline)
        .alert("密码修改成功，请重新登录", isPresented: $showSuccess) {
            Button("好") {
                auth.logout()
                dismiss()
            }
        }
    }

    private func save() async {
        guard canSubmit else { return }
        isSaving = true
        errorMessage = nil
        do {
            _ = try await APIClient.shared.adminSend(
                path: "auth/change-password/",
                method: "POST",
                payload: [
                    "old_password": oldPassword,
                    "new_password": newPassword,
                    "confirm_password": confirmPassword
                ]
            )
            showSuccess = true
        } catch {
            errorMessage = error.localizedDescription
        }
        isSaving = false
    }
}

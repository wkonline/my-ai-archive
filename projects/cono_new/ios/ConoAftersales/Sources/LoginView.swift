import SwiftUI
import UIKit

struct LoginView: View {
    @EnvironmentObject private var auth: AuthStore
    @AppStorage("serverRoot") private var serverRoot = "http://192.168.1.202:8001"

    @State private var username = ""
    @State private var password = ""
    @State private var captchaCode = ""
    @State private var captcha: CaptchaResponse?
    @State private var captchaImage: UIImage?
    @State private var isLoading = false
    @State private var isCaptchaLoading = false
    @State private var showSettings = false
    @State private var localError: String?

    var body: some View {
        NavigationView {
            ScrollView {
                VStack(spacing: 22) {
                    Spacer(minLength: 40)

                    VStack(spacing: 10) {
                        ZStack {
                            Circle()
                                .fill(Color.blue)
                                .frame(width: 76, height: 76)
                            Image(systemName: "wrench.and.screwdriver.fill")
                                .font(.system(size: 32, weight: .semibold))
                                .foregroundColor(.white)
                        }
                        Text("科诺售后")
                            .font(.system(size: 28, weight: .bold))
                        Text("售后服务管理")
                            .font(.subheadline)
                            .foregroundColor(.secondary)
                    }

                    VStack(spacing: 14) {
                        field {
                            TextField("用户名", text: $username)
                                .textContentType(.username)
                                .autocapitalization(.none)
                                .disableAutocorrection(true)
                        }

                        field {
                            SecureField("密码", text: $password)
                                .textContentType(.password)
                        }

                        HStack(spacing: 10) {
                            field {
                                TextField("验证码", text: $captchaCode)
                                    .autocapitalization(.allCharacters)
                                    .disableAutocorrection(true)
                            }

                            Button(action: loadCaptcha) {
                                ZStack {
                                    RoundedRectangle(cornerRadius: 10)
                                        .fill(Color(.secondarySystemBackground))
                                    if let captchaImage {
                                        Image(uiImage: captchaImage)
                                            .resizable()
                                            .scaledToFit()
                                            .padding(4)
                                    } else if isCaptchaLoading {
                                        ProgressView()
                                    } else {
                                        Text("刷新")
                                            .font(.footnote)
                                            .foregroundColor(.blue)
                                    }
                                }
                                .frame(width: 108, height: 46)
                            }
                            .buttonStyle(.plain)
                        }
                    }

                    if let error = localError ?? auth.errorMessage {
                        Text(error)
                            .font(.footnote)
                            .foregroundColor(.red)
                            .multilineTextAlignment(.center)
                            .frame(maxWidth: .infinity, alignment: .leading)
                    }

                    Button(action: login) {
                        ZStack {
                            RoundedRectangle(cornerRadius: 12)
                                .fill(canSubmit ? Color.blue : Color.gray.opacity(0.4))
                            if isLoading {
                                ProgressView()
                                    .tint(.white)
                            } else {
                                Text("登录")
                                    .font(.headline)
                                    .foregroundColor(.white)
                            }
                        }
                        .frame(height: 50)
                    }
                    .disabled(!canSubmit || isLoading)

                    Button {
                        showSettings = true
                    } label: {
                        HStack(spacing: 4) {
                            Image(systemName: "gear")
                            Text(serverRoot)
                                .lineLimit(1)
                        }
                        .font(.caption)
                        .foregroundColor(.secondary)
                    }
                    .buttonStyle(.plain)

                    Spacer(minLength: 20)
                }
                .padding(.horizontal, 24)
            }
            .background(Color(.systemGroupedBackground).ignoresSafeArea())
            .navigationBarHidden(true)
            .sheet(isPresented: $showSettings, onDismiss: {
                localError = nil
                loadCaptcha()
            }) {
                SettingsView(onSaved: {})
            }
            .onAppear(perform: loadCaptcha)
        }
        .navigationViewStyle(.stack)
    }

    private var canSubmit: Bool {
        !username.trimmingCharacters(in: .whitespaces).isEmpty &&
        !password.isEmpty &&
        !captchaCode.trimmingCharacters(in: .whitespaces).isEmpty &&
        captcha != nil
    }

    private func field<Content: View>(@ViewBuilder content: () -> Content) -> some View {
        content()
            .padding(.horizontal, 14)
            .frame(maxWidth: .infinity, alignment: .leading)
            .frame(height: 46)
            .background(
                RoundedRectangle(cornerRadius: 10)
                    .fill(Color(.systemBackground))
            )
            .overlay(
                RoundedRectangle(cornerRadius: 10)
                    .stroke(Color(.separator).opacity(0.6), lineWidth: 0.5)
            )
    }

    private func loadCaptcha() {
        isCaptchaLoading = true
        captchaImage = nil
        Task {
            do {
                let response = try await APIClient.shared.captcha()
                captcha = response
                captchaImage = response.image.dataURLImage
                localError = nil
            } catch {
                captcha = nil
                localError = error.localizedDescription
            }
            isCaptchaLoading = false
        }
    }

    private func login() {
        guard let captcha else {
            localError = "验证码加载失败，请点击验证码刷新。"
            return
        }
        localError = nil
        auth.errorMessage = nil
        isLoading = true
        Task {
            await auth.login(
                username: username.trimmingCharacters(in: .whitespaces),
                password: password,
                captchaKey: captcha.key,
                captchaCode: captchaCode.trimmingCharacters(in: .whitespaces)
            )
            isLoading = false
            if !auth.isLoggedIn {
                captchaCode = ""
                loadCaptcha()
            }
        }
    }
}

extension String {
    var dataURLImage: UIImage? {
        guard let marker = range(of: "base64,") else { return nil }
        let encoded = String(self[marker.upperBound...])
        guard let data = Data(base64Encoded: encoded) else { return nil }
        return UIImage(data: data)
    }
}

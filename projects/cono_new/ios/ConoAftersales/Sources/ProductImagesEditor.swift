import SwiftUI
import UIKit

struct ProductImagesEditor: View {
    let productID: String
    var canEdit: Bool = true

    @State private var images: [ProductImageItem] = []
    @State private var isLoading = false
    @State private var isUploading = false
    @State private var errorMessage: String?
    @State private var showSourceDialog = false
    @State private var photoSource: PhotoSource?
    @State private var pendingDelete: ProductImageItem?
    @State private var preview: PreviewSelection?

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if isLoading && images.isEmpty {
                HStack(spacing: 8) {
                    ProgressView()
                    Text("加载图片…")
                        .font(.caption)
                        .foregroundColor(.secondary)
                }
            } else if images.isEmpty {
                Text(canEdit ? "还没有产品图片，点下方按钮添加" : "还没有产品图片")
                    .font(.caption)
                    .foregroundColor(.secondary)
            } else {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 10) {
                        ForEach(Array(images.enumerated()), id: \.element.id) { index, item in
                            imageCell(item, index: index)
                        }
                    }
                    .padding(.vertical, 2)
                }
            }

            if canEdit {
                Button {
                    showSourceDialog = true
                } label: {
                    if isUploading {
                        HStack(spacing: 6) {
                            ProgressView()
                            Text("上传中…")
                        }
                    } else {
                        Label("添加图片", systemImage: "plus.circle.fill")
                    }
                }
                .disabled(isUploading)
            }

            if let errorMessage {
                Text(errorMessage)
                    .font(.caption)
                    .foregroundColor(.red)
            }
        }
        .task { await load() }
        .fullScreenCover(item: $preview) { selection in
            ProductImagePreview(images: images, initialIndex: selection.id)
        }
        .confirmationDialog("添加产品图片", isPresented: $showSourceDialog, titleVisibility: .visible) {
            if UIImagePickerController.isSourceTypeAvailable(.camera) {
                Button("拍照") { photoSource = .camera }
            }
            Button("从相册选择") { photoSource = .library }
            Button("取消", role: .cancel) {}
        }
        .confirmationDialog("删除这张图片？", isPresented: Binding(
            get: { pendingDelete != nil },
            set: { if !$0 { pendingDelete = nil } }
        ), titleVisibility: .visible) {
            Button("删除", role: .destructive) {
                if let item = pendingDelete {
                    Task { await delete(item) }
                }
            }
            Button("取消", role: .cancel) {}
        }
        .sheet(item: $photoSource) { source in
            switch source {
            case .library:
                PhotoPicker { image in
                    photoSource = nil
                    guard let image else { return }
                    Task.detached { @MainActor in await upload(image) }
                }
            case .camera:
                CameraPicker { image in
                    photoSource = nil
                    guard let image else { return }
                    Task.detached { @MainActor in await upload(image) }
                }
            }
        }
    }

    private func imageCell(_ item: ProductImageItem, index: Int) -> some View {
        ZStack(alignment: .topTrailing) {
            Button {
                preview = PreviewSelection(id: index)
            } label: {
                AsyncImage(url: APIClient.shared.absoluteURL(item.url)) { phase in
                    if case .success(let image) = phase {
                        image.resizable().scaledToFill()
                    } else {
                        Color(.secondarySystemBackground)
                    }
                }
                .frame(width: 92, height: 92)
                .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
            }
            .buttonStyle(.plain)

            if canEdit {
                Button {
                    pendingDelete = item
                } label: {
                    Image(systemName: "xmark.circle.fill")
                        .font(.system(size: 18))
                        .foregroundColor(.white)
                        .background(Circle().fill(Color.black.opacity(0.45)))
                }
                .offset(x: 6, y: -6)
            }
        }
    }

    private func load() async {
        guard !isLoading else { return }
        isLoading = true
        defer { isLoading = false }
        do {
            let json = try await APIClient.shared.adminJSON(path: "product/\(productID)/")
            if let dict = json as? [String: Any],
               let list = dict["images"] as? [[String: Any]] {
                images = list.compactMap { ProductImageItem(dict: $0) }
            }
        } catch APIError.cancelled {
            // 页面切换或任务取消时不要显示“网络连接失败”
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    private func upload(_ image: UIImage) async {
        guard !isUploading else { return }
        isUploading = true
        errorMessage = nil
        defer { isUploading = false }
        let resized = image.resized(maxDimension: 1600)
        guard let data = resized.jpegData(compressionQuality: 0.82) else {
            errorMessage = "图片处理失败"
            return
        }
        do {
            let payload = try await APIClient.shared.uploadProductImage(productID: productID, data: data)
            if let item = ProductImageItem(dict: payload) {
                images.append(item)
                images.sort { $0.sort == $1.sort ? $0.id < $1.id : $0.sort < $1.sort }
            } else {
                await load()
            }
        } catch APIError.cancelled {
            errorMessage = "上传已取消，请重试"
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    private func delete(_ item: ProductImageItem) async {
        do {
            try await APIClient.shared.deleteProductImage(productID: productID, imageID: item.id)
            images.removeAll { $0.id == item.id }
            pendingDelete = nil
        } catch APIError.cancelled {
        } catch {
            errorMessage = error.localizedDescription
        }
    }
}

private struct PreviewSelection: Identifiable {
    let id: Int
}

private struct ProductImagePreview: View {
    let images: [ProductImageItem]
    @State private var index: Int
    @Environment(\.dismiss) private var dismiss

    init(images: [ProductImageItem], initialIndex: Int) {
        self.images = images
        _index = State(initialValue: max(0, min(initialIndex, images.count - 1)))
    }

    var body: some View {
        ZStack(alignment: .topTrailing) {
            Color.black.ignoresSafeArea()

            TabView(selection: $index) {
                ForEach(Array(images.enumerated()), id: \.element.id) { i, item in
                    AsyncImage(url: APIClient.shared.absoluteURL(item.url)) { phase in
                        switch phase {
                        case .success(let image):
                            image.resizable().scaledToFit()
                        case .failure:
                            Image(systemName: "photo")
                                .font(.system(size: 40))
                                .foregroundColor(.white.opacity(0.5))
                        default:
                            ProgressView().tint(.white)
                        }
                    }
                    .tag(i)
                    .padding()
                }
            }
            .tabViewStyle(.page(indexDisplayMode: .automatic))

            Button {
                dismiss()
            } label: {
                Image(systemName: "xmark.circle.fill")
                    .font(.system(size: 28))
                    .foregroundColor(.white.opacity(0.9))
                    .padding()
            }
        }
    }
}

private enum PhotoSource: String, Identifiable {
    case library, camera
    var id: String { rawValue }
}

private extension UIImage {
    func resized(maxDimension: CGFloat) -> UIImage {
        let maxSide = max(size.width, size.height)
        guard maxSide > maxDimension else { return self }
        let scale = maxDimension / maxSide
        let newSize = CGSize(width: size.width * scale, height: size.height * scale)
        return UIGraphicsImageRenderer(size: newSize).image { _ in
            draw(in: CGRect(origin: .zero, size: newSize))
        }
    }
}

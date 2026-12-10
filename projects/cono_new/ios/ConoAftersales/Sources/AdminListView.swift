import SwiftUI
import UIKit

struct AdminListView: View {
    let module: AdminModule
    @StateObject private var store: AdminListStore

    @State private var showCreate = false
    @State private var editRecord: AdminRecord?
    @State private var deleteError: String?

    init(module: AdminModule) {
        self.module = module
        _store = StateObject(wrappedValue: AdminListStore(module: module))
    }

    var body: some View {
        Group {
            switch module {
            case .company:
                CompanyInfoView()
            case .accounts:
                AccountsView()
            case .systemSetting:
                SystemSettingFormView()
            case .backup:
                BackupView()
            default:
                content
                    .centeredNavTitle(module.title)
            }
        }
    }

    private var content: some View {
        List {
            if let errorMessage = store.errorMessage {
                Section {
                    Text(errorMessage)
                        .font(.subheadline)
                        .foregroundColor(.red)
                }
            }

            if store.records.isEmpty && !store.isLoading {
                Section {
                    EmptyStateView(
                        icon: module.icon,
                        title: "暂无\(module.title)",
                        message: module.canCreate ? "点击右上角 + 新增一条记录" : "这里还没有数据"
                    )
                    .listRowBackground(Color.clear)
                }
            } else {
                Section {
                    ForEach(store.records) { record in
                        NavigationLink {
                            AdminRecordDetailView(module: module, record: record) {
                                Task { await store.search() }
                            }
                        } label: {
                            AdminRowView(module: module, record: record)
                        }
                        .swipeActions(edge: .trailing, allowsFullSwipe: false) {
                            if module.canDelete {
                                Button(role: .destructive) {
                                    Task { await delete(record) }
                                } label: {
                                    Label("删除", systemImage: "trash")
                                }
                            }
                            if module.canEdit {
                                Button {
                                    editRecord = record
                                } label: {
                                    Label("编辑", systemImage: "pencil")
                                }
                                .tint(.blue)
                            }
                        }
                    }
                }

                if store.records.count < store.total {
                    Section {
                        Button {
                            Task { await store.loadMore() }
                        } label: {
                            HStack {
                                Spacer()
                                if store.isLoading {
                                    ProgressView()
                                } else {
                                    Text("加载更多（\(store.records.count)/\(store.total)）")
                                }
                                Spacer()
                            }
                        }
                    }
                }
            }
        }
        .listStyle(.insetGrouped)
        .searchable(text: $store.keyword, prompt: module.searchPrompt)
        .onSubmit(of: .search) {
            Task { await store.search() }
        }
        .refreshable {
            await store.search()
        }
        .toolbar {
            ToolbarItem(placement: .navigationBarTrailing) {
                if module.canCreate {
                    Button {
                        showCreate = true
                    } label: {
                        Image(systemName: "plus.circle.fill")
                    }
                }
            }
        }
        .sheet(isPresented: $showCreate) {
            NavigationView {
                AdminFormView(module: module, record: nil) {
                    Task { await store.search() }
                }
            }
        }
        .sheet(item: $editRecord) { record in
            NavigationView {
                AdminFormView(module: module, record: record) {
                    Task { await store.search() }
                }
            }
        }
        .alert("删除失败", isPresented: Binding(
            get: { deleteError != nil },
            set: { if !$0 { deleteError = nil } }
        )) {
            Button("好", role: .cancel) {}
        } message: {
            Text(deleteError ?? "")
        }
        .task {
            await store.loadIfNeeded()
        }
    }

    private func delete(_ record: AdminRecord) async {
        guard let endpoint = module.endpoint, let id = record.apiID else { return }
        do {
            try await APIClient.shared.adminDelete(path: endpoint + "\(id)/")
            await store.search()
        } catch {
            deleteError = error.localizedDescription
        }
    }
}

struct AdminRowView: View {
    let module: AdminModule
    let record: AdminRecord

    var body: some View {
        HStack(spacing: 12) {
            ZStack {
                RoundedRectangle(cornerRadius: 10, style: .continuous)
                    .fill(module.tint.opacity(0.13))
                    .frame(width: 38, height: 38)
                Image(systemName: module.icon)
                    .font(.system(size: 15, weight: .semibold))
                    .foregroundColor(module.tint)
            }
            VStack(alignment: .leading, spacing: 4) {
                Text(primaryText)
                    .font(.subheadline.weight(.semibold))
                    .lineLimit(1)
                if !subtitle.isEmpty {
                    Text(subtitle)
                        .font(.caption)
                        .foregroundColor(.secondary)
                        .lineLimit(2)
                }
            }
            Spacer(minLength: 4)
        }
        .padding(.vertical, 5)
    }

    private var primaryText: String {
        if let first = module.columns.first {
            let value = record.string(first.key)
            if value != "-" { return value }
        }
        if let name = record.values["name"] as? String, !name.isEmpty { return name }
        if let title = record.values["title"] as? String, !title.isEmpty { return title }
        if let username = record.values["username"] as? String, !username.isEmpty { return username }
        return module.title
    }

    private var subtitle: String {
        module.columns.dropFirst().compactMap { column -> String? in
            let value = displayValue(column)
            guard value != "-" else { return nil }
            return "\(column.title)：\(value)"
        }
        .joined(separator: "  ")
    }

    private func displayValue(_ column: AdminColumn) -> String {
        let raw = record.values[column.key]
        if column.key == "permissions", let list = raw as? [Any] {
            return "\(list.count) 项"
        }
        if column.key == "menus", let list = raw as? [Any] {
            return "\(list.count) 个栏目"
        }
        return AdminValueFormatter.string(raw)
    }
}

struct AdminRecordDetailView: View {
    let module: AdminModule
    let record: AdminRecord
    var onChanged: (() -> Void)?

    @Environment(\.dismiss) private var dismiss
    @State private var showEdit = false
    @State private var showDelete = false
    @State private var showPermission = false
    @State private var showResetResult = false
    @State private var resetResult: ResetPasswordResult?
    @State private var errorMessage: String?

    var body: some View {
        List {
            Section {
                HStack(spacing: 14) {
                    ZStack {
                        RoundedRectangle(cornerRadius: 14, style: .continuous)
                            .fill(module.tint.opacity(0.13))
                            .frame(width: 52, height: 52)
                        Image(systemName: module.icon)
                            .font(.system(size: 22, weight: .semibold))
                            .foregroundColor(module.tint)
                    }
                    VStack(alignment: .leading, spacing: 4) {
                        Text(primaryText)
                            .font(.headline)
                        Text(module.title)
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                }
                .padding(.vertical, 4)
            }

            Section {
                ForEach(module.detailKeys(for: record), id: \.self) { key in
                    if let value = record.values[key], !(value is NSNull) {
                        VStack(alignment: .leading, spacing: 4) {
                            Text(detailLabel(for: key))
                                .font(.caption)
                                .foregroundColor(.secondary)
                            detailValue(key: key, value: value)
                                .font(.subheadline)
                        }
                        .padding(.vertical, 3)
                    }
                }
            }

            if module == .product,
               let rawImages = record.values["images"] as? [[String: Any]],
               !rawImages.isEmpty {
                Section {
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 10) {
                            ForEach(rawImages.compactMap { ProductImageItem(dict: $0) }) { item in
                                AsyncImage(url: APIClient.shared.absoluteURL(item.url)) { phase in
                                    if case .success(let image) = phase {
                                        image.resizable().scaledToFill()
                                    } else {
                                        Color(.secondarySystemBackground)
                                    }
                                }
                                .frame(width: 96, height: 96)
                                .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
                            }
                        }
                    }
                } header: {
                    Text("产品图片")
                }
            }

            if let errorMessage {
                Section {
                    Text(errorMessage)
                        .font(.subheadline)
                        .foregroundColor(.red)
                }
            }

            if module.canDelete {
                Section {
                    Button(role: .destructive) {
                        showDelete = true
                    } label: {
                        HStack {
                            Spacer()
                            Label("删除这条记录", systemImage: "trash")
                            Spacer()
                        }
                    }
                }
            }
        }
        .listStyle(.insetGrouped)
        .centeredNavTitle(module.title)
        .toolbar {
            ToolbarItem(placement: .navigationBarTrailing) {
                if hasActions {
                    Menu {
                        if module.canEdit {
                            Button { showEdit = true } label: {
                                Label("编辑", systemImage: "pencil")
                            }
                        }
                        if module == .user {
                            Button { Task { await resetPassword() } } label: {
                                Label("重置密码", systemImage: "key")
                            }
                        }
                        if module == .user || module == .role {
                            Button { showPermission = true } label: {
                                Label("权限配置", systemImage: "lock.shield")
                            }
                        }
                        if module == .announcement {
                            Button { Task { await toggleActive() } } label: {
                                Label(isActive ? "下架" : "发布",
                                      systemImage: isActive ? "eye.slash" : "paperplane")
                            }
                        }
                        if module.canDelete {
                            Button(role: .destructive) { showDelete = true } label: {
                                Label("删除", systemImage: "trash")
                            }
                        }
                    } label: {
                        Image(systemName: "ellipsis.circle")
                    }
                }
            }
        }
        .sheet(isPresented: $showEdit) {
            NavigationView {
                AdminFormView(module: module, record: record) {
                    onChanged?()
                    dismiss()
                }
            }
        }
        .sheet(isPresented: $showPermission) {
            NavigationView {
                if module == .user {
                    UserPermissionView(
                        userID: record.apiID ?? "",
                        username: record.string("username")
                    )
                } else {
                    RolePermissionView(
                        roleID: record.apiID ?? "",
                        roleKey: record.string("key"),
                        roleName: record.string("name")
                    )
                }
            }
        }
        .confirmationDialog("确定删除这条记录吗？", isPresented: $showDelete, titleVisibility: .visible) {
            Button("删除", role: .destructive) {
                Task { await delete() }
            }
            Button("取消", role: .cancel) {}
        }
        .alert("密码已重置", isPresented: $showResetResult) {
            Button("复制") {
                let text = "账号：\(resetResult?.username ?? "")\n密码：\(resetResult?.password ?? "")"
                UIPasteboard.general.string = text
            }
            Button("好", role: .cancel) {}
        } message: {
            Text("登录账号：\(resetResult?.username ?? "")\n新密码：\(resetResult?.password ?? "")")
        }
    }

    private var isActive: Bool {
        (record.values["is_active"] as? Bool) ?? false
    }

    private var hasActions: Bool {
        module.canEdit || module == .user || module == .role ||
            module == .announcement || module.canDelete
    }

    private var primaryText: String {
        if let first = module.columns.first {
            let value = record.string(first.key)
            if value != "-" { return value }
        }
        if let name = record.values["name"] as? String, !name.isEmpty { return name }
        if let title = record.values["title"] as? String, !title.isEmpty { return title }
        if let username = record.values["username"] as? String, !username.isEmpty { return username }
        return module.title
    }

    private func delete() async {
        guard let endpoint = module.endpoint, let id = record.apiID else { return }
        do {
            try await APIClient.shared.adminDelete(path: endpoint + "\(id)/")
            onChanged?()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    private func resetPassword() async {
        guard let id = record.apiID else { return }
        do {
            let json = try await APIClient.shared.adminSend(
                path: "user/\(id)/reset-password/", method: "POST", payload: [:])
            if let dict = json as? [String: Any],
               let username = dict["username"] as? String,
               let password = dict["password"] as? String {
                resetResult = ResetPasswordResult(username: username, password: password)
                showResetResult = true
            }
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    private func toggleActive() async {
        guard let id = record.apiID else { return }
        do {
            _ = try await APIClient.shared.adminSend(
                path: "announcement/\(id)/", method: "PATCH",
                payload: ["is_active": !isActive])
            onChanged?()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    @ViewBuilder
    private func detailValue(key: String, value: Any) -> some View {
        if key == "permissions", let list = value as? [Any] {
            Text("\(list.count) 项")
        } else if key == "menus", let list = value as? [Any] {
            Text("\(list.count) 个栏目")
        } else {
            Text(AdminValueFormatter.string(value))
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    private func detailLabel(for key: String) -> String {
        if module == .company && key == "company_name" { return "公司名称" }
        return AdminFieldLabels.label(key)
    }
}

struct ResetPasswordResult {
    let username: String
    let password: String
}

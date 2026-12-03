import SwiftUI

struct ServiceListView: View {
    @EnvironmentObject private var auth: AuthStore
    @StateObject private var store = ServiceListStore()

    @State private var showFilters = false
    @State private var showForm = false
    @State private var showSettings = false
    @State private var searchTask: Task<Void, Never>?
    @State private var exportURL: URL?
    @State private var showShare = false
    @State private var isExporting = false
    @State private var exportError: String?

    var body: some View {
        NavigationView {
            List {
                if store.isLoading && store.services.isEmpty {
                    HStack {
                        Spacer()
                        ProgressView("加载中…")
                        Spacer()
                    }
                    .padding(.vertical, 30)
                } else if store.services.isEmpty {
                    VStack(spacing: 10) {
                        Image(systemName: "doc.text.magnifyingglass")
                            .font(.system(size: 34))
                            .foregroundColor(.secondary)
                        Text(store.filters.isActive ? "没有符合条件的记录" : "暂无售后记录")
                            .foregroundColor(.secondary)
                    }
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 50)
                } else {
                    Section {
                        ForEach(store.services) { service in
                            NavigationLink {
                                ServiceDetailView(serviceID: service.id) {
                                    Task { await store.load() }
                                }
                            } label: {
                                ServiceRowView(service: service)
                            }
                            .onAppear {
                                Task { await store.loadMoreIfNeeded(current: service) }
                            }
                        }
                    } header: {
                        EmptyView()
                    } footer: {
                        if store.isLoading && !store.services.isEmpty {
                            HStack {
                                Spacer()
                                ProgressView()
                                Spacer()
                            }
                        } else if !store.hasMore && !store.services.isEmpty {
                            Text("共 \(store.total) 条")
                                .frame(maxWidth: .infinity)
                        }
                    }
                }
            }
            .listStyle(.insetGrouped)
            .navigationTitle("售后服务")
            .searchable(
                text: $store.filters.keyword,
                placement: .navigationBarDrawer(displayMode: .always),
                prompt: "型号 / 产品名称"
            )
            .onSubmit(of: .search) {
                Task { await store.load() }
            }
            .onChange(of: store.filters.keyword) { _ in
                searchTask?.cancel()
                searchTask = Task {
                    try? await Task.sleep(nanoseconds: 350_000_000)
                    if !Task.isCancelled {
                        await store.load()
                    }
                }
            }
            .refreshable {
                await store.load()
            }
            .toolbar {
                ToolbarItem(placement: .navigationBarLeading) {
                    Menu {
                        Button {
                            showSettings = true
                        } label: {
                            Label("服务器设置", systemImage: "gear")
                        }
                        Button(role: .destructive) {
                            auth.logout()
                        } label: {
                            Label("退出登录", systemImage: "power")
                        }
                    } label: {
                        Image(systemName: "person.crop.circle")
                    }
                }

                ToolbarItem(placement: .navigationBarTrailing) {
                    HStack(spacing: 16) {
                        Button {
                            showFilters = true
                        } label: {
                            ZStack(alignment: .topTrailing) {
                                Image(systemName: "line.3.horizontal.decrease.circle")
                                if store.filters.isActive {
                                    Circle()
                                        .fill(Color.red)
                                        .frame(width: 7, height: 7)
                                        .offset(x: 2, y: -2)
                                }
                            }
                        }

                        if auth.can("service_add") {
                            Button {
                                showForm = true
                            } label: {
                                Image(systemName: "plus")
                            }
                        }

                        if auth.can("service_download_excel") {
                            Menu {
                                Button {
                                    export()
                                } label: {
                                    Label("导出 Excel", systemImage: "square.and.arrow.up")
                                }
                            } label: {
                                if isExporting {
                                    ProgressView()
                                } else {
                                    Image(systemName: "ellipsis.circle")
                                }
                            }
                        }
                    }
                }
            }
            .sheet(isPresented: $showFilters) {
                ServiceFilterView(filters: store.filters) { filters in
                    store.filters = filters
                    Task { await store.load() }
                }
            }
            .sheet(isPresented: $showForm) {
                ServiceFormView(mode: .create) {
                    Task { await store.load() }
                }
            }
            .sheet(isPresented: $showSettings) {
                SettingsView {
                    Task { await store.load() }
                }
            }
            .sheet(isPresented: $showShare) {
                if let exportURL {
                    ShareSheet(items: [exportURL])
                }
            }
            .alert("提示", isPresented: Binding(
                get: { store.errorMessage != nil || exportError != nil },
                set: {
                    if !$0 {
                        store.errorMessage = nil
                        exportError = nil
                    }
                }
            )) {
                Button("好", role: .cancel) {}
            } message: {
                Text(store.errorMessage ?? exportError ?? "")
            }
            .onAppear {
                if store.services.isEmpty {
                    Task { await store.load() }
                }
            }
        }
        .navigationViewStyle(.stack)
    }

    private func export() {
        guard !isExporting else { return }
        isExporting = true
        Task {
            do {
                let data = try await APIClient.shared.exportServices(filters: store.filters)
                let filename = FileExport.excelFilename(prefix: "service_data")
                exportURL = try FileExport.write(data, filename: filename)
                showShare = true
            } catch {
                exportError = error.localizedDescription
            }
            isExporting = false
        }
    }
}

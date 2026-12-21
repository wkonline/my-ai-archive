import SwiftUI

private struct PowerModelOption: Identifiable {
    let id: String
    let code: String
    let name: String
    let unit: String
    let allowCustom: Bool

    var label: String {
        let suffix = unit.isEmpty ? "" : " \(unit)"
        return "\(name)\(suffix)"
    }
}

struct PowerModelView: View {
    @State private var isLoading = true
    @State private var errorMessage: String?
    @State private var message: String?
    @State private var isSaving = false

    @State private var powerTypes: [PowerModelOption] = []
    @State private var ratings: [PowerModelOption] = []
    @State private var topologies: [PowerModelOption] = []
    @State private var controlModes: [PowerModelOption] = []
    @State private var outputParameters: [PowerModelOption] = []
    @State private var regulationModes: [PowerModelOption] = []
    @State private var industries: [PowerModelOption] = []
    @State private var attachments: [PowerModelOption] = []
    @State private var versionNo = ""

    @State private var powerType = ""
    @State private var multiCount = "1"
    @State private var rating = ""
    @State private var topology = ""
    @State private var controlMode = ""
    @State private var outputValue = ""
    @State private var regulationMode = ""
    @State private var industry = ""
    @State private var attachment = ""
    @State private var remark = ""

    @State private var previewCode = ""
    @State private var previewSegments: [[String: Any]] = []
    @State private var previewErrors: [String] = []

    private var outputUnit: String {
        outputParameters.first?.unit ?? ""
    }

    var body: some View {
        Form {
            if isLoading {
                Section {
                    HStack {
                        Spacer()
                        ProgressView("加载选型配置…")
                        Spacer()
                    }
                }
            } else if let errorMessage {
                Section {
                    Text(errorMessage)
                        .foregroundColor(.red)
                    Button("重新加载") {
                        Task { await load() }
                    }
                }
            } else {
                Section("基础参数") {
                    Picker("电源类型", selection: $powerType) {
                        Text("请选择").tag("")
                        ForEach(powerTypes) { item in
                            Text(item.label).tag(item.code)
                        }
                    }
                    TextField("一拖多数量", text: $multiCount)
                        .keyboardType(.numberPad)
                    TextField("额定功率", text: $rating)
                        .keyboardType(.numbersAndPunctuation)
                    if !ratings.isEmpty {
                        Text("常用：" + ratings.prefix(8).map(\.code).joined(separator: "、"))
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                    Text("一拖一填 1；多功率用 / 分隔，如 100/150")
                        .font(.caption)
                        .foregroundColor(.secondary)
                }

                Section("结构与控制") {
                    Picker("拓扑结构", selection: $topology) {
                        Text("请选择").tag("")
                        ForEach(topologies) { item in
                            Text(item.label).tag(item.code)
                        }
                    }
                    Picker("控制方式", selection: $controlMode) {
                        Text("请选择").tag("")
                        ForEach(controlModes) { item in
                            Text(item.label).tag(item.code)
                        }
                    }
                    TextField(outputUnit.isEmpty ? "最高工作频率/最大电流" : "最高工作频率/最大电流（\(outputUnit)）",
                              text: $outputValue)
                        .keyboardType(.numberPad)
                    Picker("调功方式", selection: $regulationMode) {
                        Text("请选择").tag("")
                        ForEach(regulationModes) { item in
                            Text(item.label).tag(item.code)
                        }
                    }
                }

                Section("行业附件") {
                    Picker("应用行业", selection: $industry) {
                        Text("请选择").tag("")
                        ForEach(industries) { item in
                            Text(item.label).tag(item.code)
                        }
                    }
                    Picker("附件编码", selection: $attachment) {
                        Text("请先选择行业").tag("")
                        ForEach(attachments) { item in
                            Text("\(item.code) \(item.name)").tag(item.code)
                        }
                    }
                    .disabled(industry.isEmpty)
                }

                Section("型号预览") {
                    if previewCode.isEmpty {
                        Text("填写参数后点击「生成预览」")
                            .foregroundColor(.secondary)
                    } else {
                        Text(previewCode)
                            .font(.title3.weight(.bold))
                            .foregroundColor(.blue)
                        if !versionNo.isEmpty {
                            Text("规则版本：\(versionNo)")
                                .font(.caption)
                                .foregroundColor(.secondary)
                        }
                        ForEach(Array(previewSegments.enumerated()), id: \.offset) { _, segment in
                            HStack {
                                Text(segment["field_name"] as? String ?? "-")
                                    .font(.caption)
                                Spacer()
                                Text(segment["code"] as? String ?? "")
                                    .font(.caption.weight(.semibold))
                                Text(segment["display"] as? String ?? "")
                                    .font(.caption2)
                                    .foregroundColor(.secondary)
                            }
                        }
                    }
                    if !previewErrors.isEmpty {
                        ForEach(previewErrors, id: \.self) { item in
                            Text(item)
                                .font(.caption)
                                .foregroundColor(.red)
                        }
                    }
                    Button {
                        Task { _ = await fetchPreview() }
                    } label: {
                        Label("生成预览", systemImage: "wand.and.stars")
                    }
                    .disabled(isSaving)
                }

                Section("保存") {
                    TextEditor(text: $remark)
                        .frame(minHeight: 60)
                        .overlay(alignment: .topLeading) {
                            if remark.isEmpty {
                                Text("备注（选填）")
                                    .foregroundColor(.secondary)
                                    .padding(.top, 8)
                                    .padding(.leading, 4)
                                    .allowsHitTesting(false)
                            }
                        }
                    Button {
                        Task { await save() }
                    } label: {
                        if isSaving {
                            ProgressView()
                        } else {
                            Text("保存型号记录")
                        }
                    }
                    .disabled(isSaving)
                }

                if let message {
                    Section {
                        Text(message)
                            .foregroundColor(.green)
                    }
                }
            }
        }
        .centeredNavTitle("电源型号选型")
        .toolbar {
            ToolbarItem(placement: .navigationBarTrailing) {
                NavigationLink {
                    PowerModelHistoryView()
                } label: {
                    Text("历史")
                }
            }
        }
        .task { await load() }
        .onChange(of: industry) { _ in
            Task { await loadAttachments() }
        }
    }

    private func load() async {
        isLoading = true
        errorMessage = nil
        do {
            let json = try await APIClient.shared.adminJSON(path: "power-model/bootstrap/")
            guard let dict = json as? [String: Any] else {
                throw APIError.decoding("选型配置格式不正确")
            }
            powerTypes = parseOptions(dict["power_types"])
            ratings = parseOptions(dict["ratings"])
            topologies = parseOptions(dict["topologies"])
            controlModes = parseOptions(dict["control_modes"])
            outputParameters = parseOptions(dict["output_parameters"])
            regulationModes = parseOptions(dict["regulation_modes"])
            industries = parseOptions(dict["industries"])
            if let version = dict["version"] as? [String: Any] {
                versionNo = version["version_no"] as? String ?? ""
            }
            if powerTypes.isEmpty || industries.isEmpty {
                errorMessage = "电源型号基础配置不完整，请联系管理员检查规则配置。"
            }
            if industry.isEmpty {
                industry = industries.first?.code ?? ""
            }
            if powerType.isEmpty {
                powerType = powerTypes.first?.code ?? ""
            }
            if topology.isEmpty {
                topology = topologies.first?.code ?? ""
            }
            if controlMode.isEmpty {
                controlMode = controlModes.first?.code ?? ""
            }
            if regulationMode.isEmpty {
                regulationMode = regulationModes.first?.code ?? ""
            }
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private func loadAttachments() async {
        attachments = []
        attachment = ""
        guard !industry.isEmpty else { return }
        let query = [
            URLQueryItem(name: "industry", value: industry),
            URLQueryItem(name: "active", value: "1"),
            URLQueryItem(name: "page_size", value: "500")
        ]
        do {
            let json = try await APIClient.shared.adminJSON(
                path: "power-model/config/attachments/", query: query)
            let list: [[String: Any]]
            if let array = json as? [[String: Any]] {
                list = array
            } else if let dict = json as? [String: Any],
                      let results = dict["results"] as? [[String: Any]] {
                list = results
            } else {
                list = []
            }
            attachments = list.compactMap { item in
                let code = item["code"] as? String ?? ""
                guard !code.isEmpty else { return nil }
                return PowerModelOption(
                    id: code, code: code,
                    name: item["name"] as? String ?? code,
                    unit: "", allowCustom: false)
            }
            attachment = attachments.first?.code ?? ""
        } catch {
            message = "附件编码加载失败：\(error.localizedDescription)"
        }
    }

    private func payload() -> [String: Any] {
        [
            "power_type": powerType,
            "multi_count": Int(multiCount) ?? 1,
            "rating": rating,
            "topology": topology,
            "control_mode": controlMode,
            "output_value": outputValue,
            "regulation_mode": regulationMode,
            "industry": industry,
            "attachment": attachment
        ]
    }

    @discardableResult
    private func fetchPreview() async -> String? {
        previewErrors = []
        do {
            let json = try await APIClient.shared.adminSend(
                path: "power-model/preview/", method: "POST", payload: payload())
            guard let dict = json as? [String: Any] else { return nil }
            let code = dict["model_code"] as? String ?? ""
            previewCode = code
            previewSegments = dict["segments"] as? [[String: Any]] ?? []
            if let version = dict["rule_version"] as? [String: Any],
               let no = version["version_no"] as? String {
                versionNo = no
            }
            if code.isEmpty {
                previewErrors = ["型号参数校验未通过"]
            }
            return code.isEmpty ? nil : code
        } catch {
            previewCode = ""
            previewSegments = []
            previewErrors = [error.localizedDescription]
            return nil
        }
    }

    private func save() async {
        guard !isSaving else { return }
        isSaving = true
        message = nil
        defer { isSaving = false }
        guard await fetchPreview() != nil else { return }
        var body = payload()
        body["remark"] = remark
        do {
            _ = try await APIClient.shared.adminSend(
                path: "power-model/records/", method: "POST", payload: body)
            message = "型号已保存：\(previewCode)"
        } catch APIError.http(let status, let text) where status == 409 {
            message = text.isEmpty ? "该型号已存在，不能重复保存" : text
        } catch {
            message = error.localizedDescription
        }
    }

    private func parseOptions(_ value: Any?) -> [PowerModelOption] {
        guard let list = value as? [[String: Any]] else { return [] }
        return list.compactMap { item in
            let code = item["code"] as? String ?? ""
            let name = item["name"] as? String ?? code
            guard !code.isEmpty || !name.isEmpty else { return nil }
            let key = code.isEmpty ? name : code
            return PowerModelOption(
                id: key,
                code: key,
                name: name,
                unit: item["unit"] as? String ?? "",
                allowCustom: item["allow_custom"] as? Bool ?? false)
        }
    }
}

struct PowerModelHistoryView: View {
    @State private var records: [[String: Any]] = []
    @State private var isLoading = true
    @State private var errorMessage: String?
    @State private var selected: [String: Any]?

    var body: some View {
        List {
            if isLoading {
                HStack {
                    Spacer()
                    ProgressView("加载历史…")
                    Spacer()
                }
            } else if let errorMessage {
                Section {
                    Text(errorMessage).foregroundColor(.red)
                    Button("重新加载") { Task { await load() } }
                }
            } else if records.isEmpty {
                Section {
                    EmptyStateView(
                        icon: "bolt.fill",
                        title: "暂无型号记录",
                        message: "保存选型后在这里查看历史"
                    )
                    .listRowBackground(Color.clear)
                }
            } else {
                Section("型号记录") {
                    ForEach(Array(records.enumerated()), id: \.offset) { _, record in
                        Button {
                            selected = record
                        } label: {
                            VStack(alignment: .leading, spacing: 4) {
                                Text(record["model_code"] as? String ?? "-")
                                    .font(.subheadline.weight(.semibold))
                                Text([
                                    record["industry_code"] as? String ?? "",
                                    record["created_by_name"] as? String ?? "",
                                    record["created_at"] as? String ?? ""
                                ].filter { !$0.isEmpty }.joined(separator: " · "))
                                .font(.caption)
                                .foregroundColor(.secondary)
                            }
                        }
                        .buttonStyle(.plain)
                    }
                }
            }
        }
        .centeredNavTitle("电源型号历史")
        .refreshable { await load() }
        .task { await load() }
        .sheet(item: Binding(
            get: { selected.map { PowerModelHistoryItem(value: $0) } },
            set: { if $0 == nil { selected = nil } }
        )) { item in
            NavigationView {
                PowerModelHistoryDetail(record: item.value)
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) {
                            Button("关闭") { selected = nil }
                        }
                    }
            }
        }
    }

    private func load() async {
        isLoading = true
        errorMessage = nil
        do {
            let json = try await APIClient.shared.adminJSON(
                path: "power-model/records/",
                query: [URLQueryItem(name: "page_size", value: "100")])
            if let dict = json as? [String: Any],
               let results = dict["results"] as? [[String: Any]] {
                records = results
            } else if let list = json as? [[String: Any]] {
                records = list
            } else {
                records = []
            }
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }
}

private struct PowerModelHistoryItem: Identifiable {
    let value: [String: Any]
    var id: String { "\(value["id"] ?? value["model_code"] ?? UUID())" }
}

private struct PowerModelHistoryDetail: View {
    let record: [String: Any]

    var body: some View {
        List {
            Section("型号") {
                InfoRow(title: "完整型号", value: record["model_code"] as? String)
                InfoRow(title: "行业", value: record["industry_code"] as? String)
                InfoRow(title: "规则版本", value: record["rule_version_no"] as? String)
                InfoRow(title: "创建人", value: record["created_by_name"] as? String)
                InfoRow(title: "创建时间", value: record["created_at"] as? String)
                InfoRow(title: "备注", value: record["remark"] as? String)
            }
        }
        .centeredNavTitle("型号详情")
    }
}

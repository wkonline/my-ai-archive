import Foundation

extension Notification.Name {
    static let conoAuthExpired = Notification.Name("conoAuthExpired")
}

enum APIError: LocalizedError {
    case invalidURL
    case unauthorized
    case cancelled
    case http(Int, String)
    case decoding(String)
    case network(String)
    case message(String)

    var errorDescription: String? {
        switch self {
        case .invalidURL:
            return "服务器地址无效，请在设置中检查。"
        case .unauthorized:
            return "登录已过期，请重新登录。"
        case .cancelled:
            return "请求已取消。"
        case let .http(_, message):
            return message
        case let .decoding(message):
            return message.isEmpty ? "服务器返回的数据格式不正确。" : "服务器返回的数据格式不正确：\(message)"
        case let .network(message):
            return "网络连接失败：\(message)"
        case let .message(message):
            return message
        }
    }
}

@MainActor
final class APIClient {
    static let shared = APIClient()

    private let decoder: JSONDecoder = {
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        return decoder
    }()

    private let rawDecoder: JSONDecoder = {
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .useDefaultKeys
        return decoder
    }()

    private let encoder = JSONEncoder()

    private func baseURL() throws -> URL {
        var raw = UserDefaults.standard.string(forKey: "serverRoot") ?? "http://192.168.1.202:8001"
        raw = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        if !raw.contains("://") {
            raw = "http://" + raw
        }
        while raw.hasSuffix("/") {
            raw.removeLast()
        }
        if raw.hasSuffix("/api") {
            raw.removeLast(4)
        }
        while raw.hasSuffix("/") {
            raw.removeLast()
        }
        guard let url = URL(string: raw + "/api") else {
            throw APIError.invalidURL
        }
        return url
    }

    private func makeURL(path: String, query: [URLQueryItem]) throws -> URL {
        // URLSession drops Authorization on redirects (even same-origin), and Django's
        // APPEND_SLASH 301s paths without a trailing slash, so normalize it here.
        let normalizedPath = path.hasSuffix("/") ? path : path + "/"
        var url = try baseURL().appendingPathComponent(normalizedPath)
        if !query.isEmpty {
            var components = URLComponents(url: url, resolvingAgainstBaseURL: false)
            components?.queryItems = query
            guard let finalURL = components?.url else {
                throw APIError.invalidURL
            }
            url = finalURL
        }
        return url
    }

    private func makeRequest(
        path: String,
        method: String,
        query: [URLQueryItem],
        body: Data?,
        token: String?
    ) throws -> URLRequest {
        var request = URLRequest(url: try makeURL(path: path, query: query))
        request.httpMethod = method
        request.timeoutInterval = 20
        if let body {
            request.httpBody = body
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        }
        if let token {
            request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        }
        return request
    }

    private func perform(_ request: URLRequest) async throws -> (Data, HTTPURLResponse) {
        do {
            let (data, response) = try await URLSession.shared.data(for: request)
            guard let http = response as? HTTPURLResponse else {
                throw APIError.network("没有收到服务器响应")
            }
            return (data, http)
        } catch let error as APIError {
            throw error
        } catch is CancellationError {
            throw APIError.cancelled
        } catch let error as URLError where error.code == .cancelled {
            throw APIError.cancelled
        } catch {
            throw APIError.network(error.localizedDescription)
        }
    }

    private func notifyUnauthorized() {
        NotificationCenter.default.post(name: .conoAuthExpired, object: nil)
    }

    private func refreshAccess(_ refreshToken: String) async throws -> String {
        struct RefreshRequest: Encodable {
            let refresh: String
        }
        struct RefreshResponse: Decodable {
            let access: String
        }

        let body = try encoder.encode(RefreshRequest(refresh: refreshToken))
        let request = try makeRequest(
            path: "auth/refresh/",
            method: "POST",
            query: [],
            body: body,
            token: nil
        )
        let (data, http) = try await perform(request)
        guard (200..<300).contains(http.statusCode) else {
            throw APIError.unauthorized
        }
        return try decoder.decode(RefreshResponse.self, from: data).access
    }

    private func dataRequest(
        path: String,
        method: String = "GET",
        query: [URLQueryItem] = [],
        body: Data? = nil,
        authenticated: Bool = true
    ) async throws -> Data {
        var token = authenticated ? TokenStore.shared.accessToken : nil
        if authenticated && token == nil {
            notifyUnauthorized()
            throw APIError.unauthorized
        }

        var (data, http) = try await perform(
            makeRequest(path: path, method: method, query: query, body: body, token: token)
        )

        if http.statusCode == 401 && authenticated, let refreshToken = TokenStore.shared.refreshToken {
            if let newAccess = try? await refreshAccess(refreshToken) {
                TokenStore.shared.saveAccess(newAccess)
                token = newAccess
                (data, http) = try await perform(
                    makeRequest(path: path, method: method, query: query, body: body, token: token)
                )
            } else {
                notifyUnauthorized()
                throw APIError.unauthorized
            }
        }

        guard (200..<300).contains(http.statusCode) else {
            if http.statusCode == 401 {
                notifyUnauthorized()
            }
            throw APIError.http(http.statusCode, errorMessage(from: data, status: http.statusCode))
        }
        return data
    }

    private func execute<T: Decodable>(
        path: String,
        method: String = "GET",
        query: [URLQueryItem] = [],
        body: Data? = nil,
        authenticated: Bool = true
    ) async throws -> T {
        let data = try await dataRequest(
            path: path,
            method: method,
            query: query,
            body: body,
            authenticated: authenticated
        )
        do {
            return try decoder.decode(T.self, from: data)
        } catch {
            throw APIError.decoding(decodingDescription(error))
        }
    }

    private func rawExecute<T: Decodable>(
        path: String,
        method: String = "GET",
        query: [URLQueryItem] = [],
        body: Data? = nil
    ) async throws -> T {
        let data = try await dataRequest(path: path, method: method, query: query, body: body)
        do {
            return try rawDecoder.decode(T.self, from: data)
        } catch {
            throw APIError.decoding(decodingDescription(error))
        }
    }

    private func decodingDescription(_ error: Error) -> String {
        guard let decoding = error as? DecodingError else {
            return error.localizedDescription
        }
        switch decoding {
        case let .keyNotFound(key, context):
            return "缺少字段 \(key.stringValue)（\(codingPath(context.codingPath))）"
        case let .typeMismatch(_, context):
            return "字段类型不匹配（\(codingPath(context.codingPath))）"
        case let .valueNotFound(_, context):
            return "字段值为空（\(codingPath(context.codingPath))）"
        case let .dataCorrupted(context):
            return "数据损坏（\(codingPath(context.codingPath))）"
        @unknown default:
            return error.localizedDescription
        }
    }

    private func codingPath(_ path: [CodingKey]) -> String {
        let joined = path.map(\.stringValue).joined(separator: ".")
        return joined.isEmpty ? "根对象" : joined
    }

    private func errorMessage(from data: Data, status: Int) -> String {
        if let object = try? JSONSerialization.jsonObject(with: data) as? [String: Any] {
            if let detail = object["detail"] as? String, !detail.isEmpty {
                return detail
            }
            for (_, value) in object {
                if let text = value as? String, !text.isEmpty {
                    return text
                }
                if let list = value as? [String], let first = list.first, !first.isEmpty {
                    return first
                }
            }
        }
        return "请求失败（HTTP \(status)）"
    }

    func captcha() async throws -> CaptchaResponse {
        try await execute(path: "auth/captcha/", authenticated: false)
    }

    func absoluteURL(_ path: String) -> URL? {
        guard !path.isEmpty else { return nil }
        if path.hasPrefix("http://") || path.hasPrefix("https://") {
            return URL(string: path)
                ?? URL(string: path.addingPercentEncoding(withAllowedCharacters: .urlFragmentAllowed) ?? path)
        }
        var raw = UserDefaults.standard.string(forKey: "serverRoot") ?? "http://192.168.1.202:8001"
        raw = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        if !raw.contains("://") {
            raw = "http://" + raw
        }
        while raw.hasSuffix("/") {
            raw.removeLast()
        }
        if raw.hasSuffix("/api") {
            raw.removeLast(4)
        }
        while raw.hasSuffix("/") {
            raw.removeLast()
        }
        var normalized = path
        if !normalized.hasPrefix("/") {
            normalized = "/" + normalized
        }
        if let decoded = normalized.removingPercentEncoding {
            normalized = decoded
        }
        let encoded = normalized.addingPercentEncoding(withAllowedCharacters: .urlPathAllowed) ?? normalized
        return URL(string: raw + encoded)
    }

    func systemAvatars() async throws -> [String] {
        guard let url = absoluteURL("/QQimage/manifest.json") else { return [] }
        let (data, _) = try await URLSession.shared.data(from: url)
        let list = try JSONDecoder().decode([String].self, from: data)
        return list.map { $0.hasPrefix("/") ? $0 : "/" + $0 }
    }

    func uploadAvatar(_ data: Data, fileName: String = "avatar.jpg", mime: String = "image/jpeg") async throws -> [String: Any] {
        guard let token = TokenStore.shared.accessToken else {
            notifyUnauthorized()
            throw APIError.unauthorized
        }
        var request = URLRequest(url: try makeURL(path: "user/avatar/", query: []))
        request.httpMethod = "POST"
        request.timeoutInterval = 60
        request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        let boundary = "Boundary-\(UUID().uuidString)"
        request.setValue("multipart/form-data; boundary=\(boundary)", forHTTPHeaderField: "Content-Type")
        var body = Data()
        body.append(Data("--\(boundary)\r\n".utf8))
        body.append(Data("Content-Disposition: form-data; name=\"file\"; filename=\"\(fileName)\"\r\n".utf8))
        body.append(Data("Content-Type: \(mime)\r\n\r\n".utf8))
        body.append(data)
        body.append(Data("\r\n--\(boundary)--\r\n".utf8))
        request.httpBody = body
        let (responseData, http) = try await perform(request)
        guard (200..<300).contains(http.statusCode) else {
            if http.statusCode == 401 {
                notifyUnauthorized()
            }
            throw APIError.http(http.statusCode, errorMessage(from: responseData, status: http.statusCode))
        }
        return (try? JSONSerialization.jsonObject(with: responseData)) as? [String: Any] ?? [:]
    }

    func uploadProductImage(productID: String, data: Data, fileName: String = "product.jpg", mime: String = "image/jpeg") async throws -> [String: Any] {
        guard let token = TokenStore.shared.accessToken else {
            notifyUnauthorized()
            throw APIError.unauthorized
        }
        var request = URLRequest(url: try makeURL(path: "product/\(productID)/images/", query: []))
        request.httpMethod = "POST"
        request.timeoutInterval = 60
        request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        let boundary = "Boundary-\(UUID().uuidString)"
        request.setValue("multipart/form-data; boundary=\(boundary)", forHTTPHeaderField: "Content-Type")
        var body = Data()
        body.append(Data("--\(boundary)\r\n".utf8))
        body.append(Data("Content-Disposition: form-data; name=\"file\"; filename=\"\(fileName)\"\r\n".utf8))
        body.append(Data("Content-Type: \(mime)\r\n\r\n".utf8))
        body.append(data)
        body.append(Data("\r\n--\(boundary)--\r\n".utf8))
        request.httpBody = body
        let (responseData, http) = try await perform(request)
        guard (200..<300).contains(http.statusCode) else {
            if http.statusCode == 401 {
                notifyUnauthorized()
            }
            throw APIError.http(http.statusCode, errorMessage(from: responseData, status: http.statusCode))
        }
        return (try? JSONSerialization.jsonObject(with: responseData)) as? [String: Any] ?? [:]
    }

    func deleteProductImage(productID: String, imageID: Int) async throws {
        _ = try await dataRequest(path: "product/\(productID)/images/\(imageID)/", method: "DELETE")
    }

    func login(username: String, password: String, captchaKey: String, captchaCode: String) async throws -> LoginResponse {
        struct LoginRequest: Encodable {
            let username: String
            let password: String
            let captchaKey: String
            let captchaCode: String

            enum CodingKeys: String, CodingKey {
                case username
                case password
                case captchaKey = "captcha_key"
                case captchaCode = "captcha_code"
            }
        }

        let body = try encoder.encode(LoginRequest(
            username: username,
            password: password,
            captchaKey: captchaKey,
            captchaCode: captchaCode
        ))
        return try await execute(
            path: "auth/login/",
            method: "POST",
            body: body,
            authenticated: false
        )
    }

    func services(filters: ServiceFilters, page: Int, pageSize: Int) async throws -> Paginated<Service> {
        var query = [
            URLQueryItem(name: "page", value: String(page)),
            URLQueryItem(name: "page_size", value: String(pageSize))
        ]
        query.append(contentsOf: filters.queryItems)
        return try await execute(path: "service/", query: query)
    }

    func service(id: Int) async throws -> Service {
        try await execute(path: "service/\(id)/")
    }

    func createService(_ payload: ServicePayload) async throws -> Service {
        let body = try encoder.encode(payload)
        return try await execute(path: "service/", method: "POST", body: body)
    }

    func updateService(id: Int, payload: ServicePayload) async throws -> Service {
        let body = try encoder.encode(payload)
        return try await execute(path: "service/\(id)/", method: "PATCH", body: body)
    }

    func deleteService(id: Int) async throws {
        _ = try await dataRequest(path: "service/\(id)/", method: "DELETE")
    }

    func nextNumber() async throws -> String {
        let response: NextNumberResponse = try await execute(path: "service/next-number/")
        return response.serviceNumber
    }

    func customers(query: String = "") async throws -> [Customer] {
        var items: [URLQueryItem] = []
        if !query.isEmpty {
            items.append(URLQueryItem(name: "q", value: query))
        }
        return try await execute(path: "service/customers/", query: items)
    }

    func categories() async throws -> [ProductCategory] {
        let response: Paginated<ProductCategory> = try await execute(
            path: "productcategory/",
            query: [URLQueryItem(name: "page_size", value: "200")]
        )
        return response.results
    }

    func products(categoryID: Int) async throws -> [Product] {
        let response: Paginated<Product> = try await execute(
            path: "product/",
            query: [
                URLQueryItem(name: "productcategory", value: String(categoryID)),
                URLQueryItem(name: "page_size", value: "200")
            ]
        )
        return response.results
    }
    func serviceDetails(filters: ServiceFilters, page: Int, pageSize: Int) async throws -> Paginated<ServiceDetailRecord> {
        var query = [
            URLQueryItem(name: "page", value: String(page)),
            URLQueryItem(name: "page_size", value: String(pageSize))
        ]
        query.append(contentsOf: filters.queryItems)
        return try await rawExecute(path: "servicedetail/", query: query)
    }

    func serviceDetail(id: Int) async throws -> ServiceDetailRecord {
        try await rawExecute(path: "servicedetail/\(id)/")
    }

    func createServiceDetail(_ payload: ServiceDetailPayload) async throws -> ServiceDetailRecord {
        let body = try encoder.encode(payload)
        return try await rawExecute(path: "servicedetail/", method: "POST", body: body)
    }

    func updateServiceDetail(id: Int, payload: ServiceDetailPayload) async throws -> ServiceDetailRecord {
        let body = try encoder.encode(payload)
        return try await rawExecute(path: "servicedetail/\(id)/", method: "PATCH", body: body)
    }

    func deleteServiceDetail(id: Int) async throws {
        _ = try await dataRequest(path: "servicedetail/\(id)/", method: "DELETE")
    }

    func serviceDetailCustomers(query: String = "") async throws -> [Customer] {
        var items: [URLQueryItem] = []
        if !query.isEmpty {
            items.append(URLQueryItem(name: "q", value: query))
        }
        return try await execute(path: "servicedetail/customers/", query: items)
    }

    func serviceDetailServices(customerID: Int) async throws -> [ServiceOption] {
        try await rawExecute(
            path: "servicedetail/services/",
            query: [URLQueryItem(name: "customer_id", value: String(customerID))]
        )
    }

    func serviceDetailCharts() async throws -> ServiceDetailCharts {
        try await execute(path: "servicedetail/charts/")
    }

    func exportServiceDetails(filters: ServiceFilters) async throws -> Data {
        try await dataRequest(path: "servicedetail/export/", query: filters.queryItems)
    }

    func returnProducts(filters: ReturnProductFilters, page: Int, pageSize: Int) async throws -> Paginated<ReturnProductRecord> {
        var query = [
            URLQueryItem(name: "page", value: String(page)),
            URLQueryItem(name: "page_size", value: String(pageSize))
        ]
        query.append(contentsOf: filters.queryItems)
        return try await rawExecute(path: "return-product/", query: query)
    }

    func returnProduct(id: Int) async throws -> ReturnProductRecord {
        try await rawExecute(path: "return-product/\(id)/")
    }

    func createReturnProduct(_ payload: ReturnProductPayload) async throws -> ReturnProductRecord {
        let body = try encoder.encode(payload)
        return try await rawExecute(path: "return-product/", method: "POST", body: body)
    }

    func updateReturnProduct(id: Int, payload: ReturnProductPayload) async throws -> ReturnProductRecord {
        let body = try encoder.encode(payload)
        return try await rawExecute(path: "return-product/\(id)/", method: "PATCH", body: body)
    }

    func deleteReturnProduct(id: Int) async throws {
        _ = try await dataRequest(path: "return-product/\(id)/", method: "DELETE")
    }

    func returnProductCustomers(query: String = "") async throws -> [Customer] {
        var items: [URLQueryItem] = []
        if !query.isEmpty {
            items.append(URLQueryItem(name: "q", value: query))
        }
        return try await execute(path: "return-product/customers/", query: items)
    }

    func returnProductServices(customerID: Int) async throws -> [ServiceOption] {
        try await rawExecute(
            path: "return-product/services/",
            query: [URLQueryItem(name: "customer_id", value: String(customerID))]
        )
    }

    func exportReturnProducts(filters: ReturnProductFilters) async throws -> Data {
        try await dataRequest(path: "return-product/export/", query: filters.queryItems)
    }

    func serviceCharts() async throws -> ServiceCharts {
        try await execute(path: "service/charts/")
    }

    func exportServices(filters: ServiceFilters) async throws -> Data {
        try await dataRequest(path: "service/export/", query: filters.queryItems)
    }

    func customerOptions(query: String = "", pageSize: Int = 200) async throws -> [Customer] {
        var items = [URLQueryItem(name: "page_size", value: String(pageSize))]
        if !query.isEmpty {
            items.append(URLQueryItem(name: "keyword", value: query))
        }
        let response: Paginated<Customer> = try await execute(path: "customer/", query: items)
        return response.results
    }

    func contracts(customerID: Int? = nil, pageSize: Int = 200) async throws -> [ContractOption] {
        var items = [URLQueryItem(name: "page_size", value: String(pageSize))]
        if let customerID {
            items.append(URLQueryItem(name: "customer", value: String(customerID)))
        }
        let response: Paginated<ContractOption> = try await rawExecute(path: "contract/", query: items)
        return response.results
    }

    func plans(filters: PlanFilters, page: Int, pageSize: Int) async throws -> Paginated<PlanRecord> {
        var query = [
            URLQueryItem(name: "page", value: String(page)),
            URLQueryItem(name: "page_size", value: String(pageSize))
        ]
        query.append(contentsOf: filters.queryItems)
        return try await rawExecute(path: "plan/", query: query)
    }

    func plan(id: Int) async throws -> PlanRecord {
        try await rawExecute(path: "plan/\(id)/")
    }

    func createPlan(_ payload: PlanPayload) async throws -> PlanRecord {
        let body = try encoder.encode(payload)
        return try await rawExecute(path: "plan/", method: "POST", body: body)
    }

    func updatePlan(id: Int, payload: PlanPayload) async throws -> PlanRecord {
        let body = try encoder.encode(payload)
        return try await rawExecute(path: "plan/\(id)/", method: "PATCH", body: body)
    }

    func deletePlan(id: Int) async throws {
        _ = try await dataRequest(path: "plan/\(id)/", method: "DELETE")
    }

    func exportPlans(filters: PlanFilters) async throws -> Data {
        try await dataRequest(path: "plan/export/", query: filters.queryItems)
    }

    func pendingContracts(keyword: String = "") async throws -> [PendingContract] {
        var query: [URLQueryItem] = []
        if !keyword.isEmpty {
            query.append(URLQueryItem(name: "keyword", value: keyword))
        }
        let response: PendingContractResponse = try await rawExecute(
            path: "plan/pending-contracts/",
            query: query
        )
        return response.results
    }

    func pendingProducts(projectValue: String) async throws -> [PendingProduct] {
        let query: [URLQueryItem]
        if projectValue.hasPrefix("reserve:") {
            query = [URLQueryItem(name: "reserve", value: String(projectValue.dropFirst("reserve:".count)))]
        } else {
            query = [URLQueryItem(name: "contract", value: projectValue)]
        }
        let response: PendingProductResponse = try await rawExecute(
            path: "plan/pending-products/",
            query: query
        )
        return response.results
    }

    func tasks(filters: TaskFilters, page: Int, pageSize: Int) async throws -> Paginated<TaskRecord> {
        var query = [
            URLQueryItem(name: "page", value: String(page)),
            URLQueryItem(name: "page_size", value: String(pageSize))
        ]
        query.append(contentsOf: filters.queryItems)
        return try await rawExecute(path: "task/", query: query)
    }

    func task(id: Int) async throws -> TaskRecord {
        try await rawExecute(path: "task/\(id)/")
    }

    func createTask(_ payload: TaskPayload) async throws -> TaskRecord {
        let body = try encoder.encode(payload)
        return try await rawExecute(path: "task/", method: "POST", body: body)
    }

    func updateTask(id: Int, payload: TaskPayload) async throws -> TaskRecord {
        let body = try encoder.encode(payload)
        return try await rawExecute(path: "task/\(id)/", method: "PATCH", body: body)
    }

    func deleteTask(id: Int) async throws {
        _ = try await dataRequest(path: "task/\(id)/", method: "DELETE")
    }

    func exportTasks(filters: TaskFilters) async throws -> Data {
        try await dataRequest(path: "task/export/", query: filters.queryItems)
    }

    func deliveries(filters: DeliveryFilters, page: Int, pageSize: Int) async throws -> Paginated<DeliveryRecord> {
        var query = [
            URLQueryItem(name: "page", value: String(page)),
            URLQueryItem(name: "page_size", value: String(pageSize))
        ]
        query.append(contentsOf: filters.queryItems)
        return try await rawExecute(path: "delivery/", query: query)
    }

    func delivery(id: Int) async throws -> DeliveryRecord {
        try await rawExecute(path: "delivery/\(id)/")
    }

    func deleteDelivery(id: Int) async throws {
        _ = try await dataRequest(path: "delivery/\(id)/", method: "DELETE")
    }

    func deliveryContractItems(contractID: Int) async throws -> DeliveryContractData {
        try await rawExecute(
            path: "delivery/contract-items/",
            query: [URLQueryItem(name: "contract", value: String(contractID))]
        )
    }

    func createDeliveryBatch(_ payload: DeliveryBatchPayload) async throws {
        let body = try encoder.encode(payload)
        _ = try await dataRequest(path: "delivery/batch-create/", method: "POST", body: body)
    }

    func updateDelivery(id: Int, payload: DeliveryPayload) async throws -> DeliveryRecord {
        let body = try encoder.encode(payload)
        return try await rawExecute(path: "delivery/\(id)/", method: "PUT", body: body)
    }

    func exportDeliveries(filters: DeliveryFilters) async throws -> Data {
        try await dataRequest(path: "delivery/export/", query: filters.queryItems)
    }

    func projectProgress() async throws -> ProjectProgressResponse {
        try await rawExecute(
            path: "project-progress/",
            query: [URLQueryItem(name: "all", value: "1")]
        )
    }

    func contractRecords(filters: ContractFilters, page: Int, pageSize: Int) async throws -> Paginated<ContractRecord> {
        var query = [
            URLQueryItem(name: "page", value: String(page)),
            URLQueryItem(name: "page_size", value: String(pageSize))
        ]
        query.append(contentsOf: filters.queryItems)
        return try await rawExecute(path: "contract/", query: query)
    }

    func contract(id: Int) async throws -> ContractRecord {
        try await rawExecute(path: "contract/\(id)/")
    }

    func contractStats() async throws -> ContractStats {
        try await rawExecute(path: "contract/stats/")
    }

    func contractCharts() async throws -> ContractCharts {
        try await rawExecute(path: "contract/charts/")
    }

    func contractProducts(contractID: Int) async throws -> [ContractProductRecord] {
        let response: Paginated<ContractProductRecord> = try await rawExecute(
            path: "contract-product/",
            query: [
                URLQueryItem(name: "contract", value: String(contractID)),
                URLQueryItem(name: "page_size", value: "200")
            ]
        )
        return response.results
    }

    func createContract(_ payload: ContractPayload) async throws -> ContractRecord {
        let body = try encoder.encode(payload)
        return try await rawExecute(path: "contract/", method: "POST", body: body)
    }

    func updateContract(id: Int, payload: ContractPayload) async throws -> ContractRecord {
        let body = try encoder.encode(payload)
        return try await rawExecute(path: "contract/\(id)/", method: "PUT", body: body)
    }

    func deleteContract(id: Int) async throws {
        _ = try await dataRequest(path: "contract/\(id)/", method: "DELETE")
    }

    func exportContracts(filters: ContractFilters) async throws -> Data {
        try await dataRequest(path: "contract/export/", query: filters.queryItems)
    }

    func allProducts() async throws -> [Product] {
        let response: Paginated<Product> = try await execute(
            path: "product/",
            query: [URLQueryItem(name: "page_size", value: "200")]
        )
        return response.results
    }

    func collections(filters: CollectionFilters, page: Int, pageSize: Int) async throws -> Paginated<CollectionRecord> {
        var query = [
            URLQueryItem(name: "page", value: String(page)),
            URLQueryItem(name: "page_size", value: String(pageSize))
        ]
        query.append(contentsOf: filters.queryItems)
        return try await rawExecute(path: "collection/", query: query)
    }

    func collection(id: Int) async throws -> CollectionRecord {
        try await rawExecute(path: "collection/\(id)/")
    }

    func collectionCustomers(query: String = "") async throws -> [Customer] {
        var items: [URLQueryItem] = []
        if !query.isEmpty {
            items.append(URLQueryItem(name: "q", value: query))
        }
        return try await execute(path: "collection/customers/", query: items)
    }

    func collectionContracts(customerID: Int) async throws -> [CollectionContractOption] {
        try await rawExecute(
            path: "collection/contracts/",
            query: [URLQueryItem(name: "customer_id", value: String(customerID))]
        )
    }

    func createCollection(_ payload: CollectionPayload) async throws -> CollectionRecord {
        let body = try encoder.encode(payload)
        return try await rawExecute(path: "collection/", method: "POST", body: body)
    }

    func updateCollection(id: Int, payload: CollectionPayload) async throws -> CollectionRecord {
        let body = try encoder.encode(payload)
        return try await rawExecute(path: "collection/\(id)/", method: "PUT", body: body)
    }

    func deleteCollection(id: Int) async throws {
        _ = try await dataRequest(path: "collection/\(id)/", method: "DELETE")
    }

    func exportCollections(filters: CollectionFilters) async throws -> Data {
        try await dataRequest(path: "collection/export/", query: filters.queryItems)
    }

    func invoices(filters: InvoiceFilters, page: Int, pageSize: Int) async throws -> Paginated<InvoiceRecord> {
        var query = [
            URLQueryItem(name: "page", value: String(page)),
            URLQueryItem(name: "page_size", value: String(pageSize))
        ]
        query.append(contentsOf: filters.queryItems)
        return try await rawExecute(path: "invoice/", query: query)
    }

    func invoice(id: Int) async throws -> InvoiceRecord {
        try await rawExecute(path: "invoice/\(id)/")
    }

    func invoiceCustomers(query: String = "") async throws -> [Customer] {
        var items: [URLQueryItem] = []
        if !query.isEmpty {
            items.append(URLQueryItem(name: "q", value: query))
        }
        return try await execute(path: "invoice/customers/", query: items)
    }

    func invoiceContracts(customerID: Int) async throws -> [InvoiceContractOption] {
        try await rawExecute(
            path: "invoice/contracts/",
            query: [URLQueryItem(name: "customer_id", value: String(customerID))]
        )
    }

    func createInvoice(_ payload: InvoicePayload) async throws -> InvoiceRecord {
        let body = try encoder.encode(payload)
        return try await rawExecute(path: "invoice/", method: "POST", body: body)
    }

    func updateInvoice(id: Int, payload: InvoicePayload) async throws -> InvoiceRecord {
        let body = try encoder.encode(payload)
        return try await rawExecute(path: "invoice/\(id)/", method: "PUT", body: body)
    }

    func deleteInvoice(id: Int) async throws {
        _ = try await dataRequest(path: "invoice/\(id)/", method: "DELETE")
    }

    func homeDashboard() async throws -> HomeDashboard {
        try await rawExecute(path: "home/")
    }


    // MARK: - 售后流转：产品档案

    func productArchives(filters: FlowFilters, page: Int, pageSize: Int) async throws -> Paginated<ProductArchiveRecord> {
        var query = [URLQueryItem(name: "page", value: String(page)), URLQueryItem(name: "page_size", value: String(pageSize))]
        if let s = filters.status { query.append(URLQueryItem(name: "status", value: "\(s)")) }
        if !filters.keyword.isEmpty { query.append(URLQueryItem(name: "serial_number", value: filters.keyword)) }
        return try await rawExecute(path: "flow-archive/", query: query)
    }

    func createProductArchive(payload: ProductArchivePayload) async throws -> ProductArchiveRecord {
        let body = try encoder.encode(payload)
        return try await rawExecute(path: "flow-archive/", method: "POST", body: body)
    }

    func updateProductArchive(id: Int, payload: ProductArchivePayload) async throws -> ProductArchiveRecord {
        let body = try encoder.encode(payload)
        return try await rawExecute(path: "flow-archive/\(id)/", method: "PATCH", body: body)
    }

    func toggleArchiveActive(id: Int) async throws {
        _ = try await dataRequest(path: "flow-archive/\(id)/toggle-active/", method: "POST")
    }

    func archiveLogs(archiveId: Int) async throws -> [FlowStatusLogRecord] {
        try await rawExecute(path: "flow-archive/\(archiveId)/logs/")
    }

    func availableArchives() async throws -> [FlowArchiveOption] {
        try await rawExecute(path: "flow-archive/available/")
    }

    func exportProductArchives(filters: FlowFilters) async throws -> Data {
        var query = [URLQueryItem(name: "page_size", value: "200")]
        if let status = filters.status { query.append(URLQueryItem(name: "status", value: "\(status)")) }
        if !filters.keyword.isEmpty { query.append(URLQueryItem(name: "serial_number", value: filters.keyword)) }
        return try await dataRequest(path: "flow-archive/export/", query: query)
    }

    // MARK: - 售后流转：寄出登记

    func flowOuts(filters: FlowFilters, page: Int, pageSize: Int) async throws -> Paginated<FlowOutRecord> {
        var query = [URLQueryItem(name: "page", value: String(page)), URLQueryItem(name: "page_size", value: String(pageSize))]
        if let s = filters.status { query.append(URLQueryItem(name: "status", value: "\(s)")) }
        if let sd = filters.startDate, let ed = filters.endDate {
            query.append(URLQueryItem(name: "start_date", value: DateOnly.string(from: sd)))
            query.append(URLQueryItem(name: "end_date", value: DateOnly.string(from: ed)))
        }
        if !filters.keyword.isEmpty { query.append(URLQueryItem(name: "search", value: filters.keyword)) }
        return try await rawExecute(path: "flow-out/", query: query)
    }

    func nextFlowOutNumber(shipDate: Date? = nil) async throws -> String {
        var query: [URLQueryItem] = []
        if let d = shipDate { query.append(URLQueryItem(name: "ship_date", value: DateOnly.string(from: d))) }
        struct R: Decodable {
            let flowNumber: String

            enum CodingKeys: String, CodingKey {
                case flowNumber = "flow_number"
            }
        }
        let r: R = try await rawExecute(path: "flow-out/next-number/", query: query)
        return r.flowNumber
    }

    func createFlowOut(payload: FlowOutPayload) async throws -> FlowOutRecord {
        let body = try encoder.encode(payload)
        return try await rawExecute(path: "flow-out/", method: "POST", body: body)
    }

    func pendingFlowOuts() async throws -> [FlowPendingOption] {
        try await rawExecute(path: "flow-out/pending/")
    }

    func deleteFlowOut(id: Int) async throws {
        _ = try await dataRequest(path: "flow-out/\(id)/", method: "DELETE")
    }

    func exportFlowOuts(filters: FlowFilters) async throws -> Data {
        var query = [URLQueryItem(name: "page_size", value: "200")]
        if let status = filters.status { query.append(URLQueryItem(name: "status", value: "\(status)")) }
        if let sd = filters.startDate, let ed = filters.endDate {
            query.append(URLQueryItem(name: "start_date", value: DateOnly.string(from: sd)))
            query.append(URLQueryItem(name: "end_date", value: DateOnly.string(from: ed)))
        }
        if !filters.keyword.isEmpty { query.append(URLQueryItem(name: "search", value: filters.keyword)) }
        return try await dataRequest(path: "flow-out/export/", query: query)
    }

    // MARK: - 售后流转：返回登记

    func flowReturns(filters: FlowFilters, page: Int, pageSize: Int) async throws -> Paginated<FlowReturnRecord> {
        var query = [URLQueryItem(name: "page", value: String(page)), URLQueryItem(name: "page_size", value: String(pageSize))]
        if let sd = filters.startDate, let ed = filters.endDate {
            query.append(URLQueryItem(name: "start_date", value: DateOnly.string(from: sd)))
            query.append(URLQueryItem(name: "end_date", value: DateOnly.string(from: ed)))
        }
        if !filters.keyword.isEmpty { query.append(URLQueryItem(name: "search", value: filters.keyword)) }
        return try await rawExecute(path: "flow-return/", query: query)
    }

    func createFlowReturn(payload: FlowReturnPayload) async throws -> FlowReturnRecord {
        let body = try encoder.encode(payload)
        return try await rawExecute(path: "flow-return/", method: "POST", body: body)
    }

    func deleteFlowReturn(id: Int) async throws {
        _ = try await dataRequest(path: "flow-return/\(id)/", method: "DELETE")
    }

    func exportFlowReturns(filters: FlowFilters) async throws -> Data {
        var query = [URLQueryItem(name: "page_size", value: "200")]
        if let sd = filters.startDate, let ed = filters.endDate {
            query.append(URLQueryItem(name: "start_date", value: DateOnly.string(from: sd)))
            query.append(URLQueryItem(name: "end_date", value: DateOnly.string(from: ed)))
        }
        if !filters.keyword.isEmpty { query.append(URLQueryItem(name: "search", value: filters.keyword)) }
        return try await dataRequest(path: "flow-return/export/", query: query)
    }

    func adminJSON(path: String, query: [URLQueryItem] = []) async throws -> Any {
        let data = try await dataRequest(path: path, query: query)
        do {
            return try JSONSerialization.jsonObject(with: data, options: [])
        } catch {
            throw APIError.decoding(error.localizedDescription)
        }
    }

    func adminList(path: String, pageSize: Int = 200) async throws -> [[String: Any]] {
        let json = try await adminJSON(
            path: path,
            query: [URLQueryItem(name: "page_size", value: String(pageSize))]
        )
        if let list = json as? [[String: Any]] { return list }
        if let dict = json as? [String: Any],
           let results = dict["results"] as? [[String: Any]] {
            return results
        }
        return []
    }

    func adminDelete(path: String) async throws {
        _ = try await dataRequest(path: path, method: "DELETE")
    }

    func adminSend(path: String, method: String, payload: [String: Any]) async throws -> Any {
        let body = try JSONSerialization.data(withJSONObject: payload, options: [])
        let data = try await dataRequest(path: path, method: method, body: body)
        if data.isEmpty { return [:] }
        return (try? JSONSerialization.jsonObject(with: data, options: [])) ?? [:]
    }

    // MARK: - 公告

    func announcementUnreadCount() async throws -> Int {
        let response: AnnouncementUnreadResponse = try await execute(path: "announcement/unread-count/")
        return response.unread
    }

    func announcements(pageSize: Int = 100) async throws -> [Announcement] {
        let response: Paginated<Announcement> = try await execute(
            path: "announcement/",
            query: [URLQueryItem(name: "page_size", value: String(pageSize))]
        )
        return response.results
    }

    @discardableResult
    func markAnnouncementRead(id: Int) async throws -> Int {
        let response: AnnouncementUnreadResponse = try await execute(
            path: "announcement/\(id)/read/",
            method: "POST"
        )
        return response.unread
    }

    @discardableResult
    func markAllAnnouncementsRead() async throws -> Int {
        let response: AnnouncementUnreadResponse = try await execute(
            path: "announcement/read-all/",
            method: "POST"
        )
        return response.unread
    }

    // MARK: - 项目资料

    func projectContracts() async throws -> [ProjectContract] {
        let json = try await adminJSON(path: "project-folder/contracts/")
        return (json as? [[String: Any]] ?? []).compactMap(ProjectContract.init(dict:))
    }

    func projectRoot(contractID: Int) async throws -> ProjectFolder? {
        let json = try await adminJSON(
            path: "project-folder/root/",
            query: [URLQueryItem(name: "contract", value: String(contractID))]
        )
        guard let dict = json as? [String: Any] else { return nil }
        return ProjectFolder(dict: dict)
    }

    func projectFolders(contractID: Int, folder: String) async throws -> [ProjectFolder] {
        let json = try await adminJSON(
            path: "project-folder/children/",
            query: [
                URLQueryItem(name: "contract", value: String(contractID)),
                URLQueryItem(name: "folder", value: folder)
            ]
        )
        return (json as? [[String: Any]] ?? []).compactMap(ProjectFolder.init(dict:))
    }

    func projectDocuments(contractID: Int, folder: String) async throws -> [ProjectDocument] {
        let json = try await adminJSON(
            path: "project-document/",
            query: [
                URLQueryItem(name: "contract", value: String(contractID)),
                URLQueryItem(name: "folder", value: folder),
                URLQueryItem(name: "page_size", value: "500")
            ]
        )
        if let list = json as? [[String: Any]] {
            return list.compactMap(ProjectDocument.init(dict:))
        }
        if let dict = json as? [String: Any],
           let list = dict["results"] as? [[String: Any]] {
            return list.compactMap(ProjectDocument.init(dict:))
        }
        return []
    }

    func scanProjectFiles(contractID: Int) async throws {
        _ = try await adminSend(
            path: "project-document/scan/",
            method: "POST",
            payload: ["contract": contractID]
        )
    }

    func createProjectFolder(contractID: Int, parent: String, name: String) async throws -> Any {
        try await adminSend(
            path: "project-folder/",
            method: "POST",
            payload: ["contract": contractID, "parent": parent, "name": name]
        )
    }

    func deleteProjectFolder(id: Int) async throws {
        try await adminDelete(path: "project-folder/\(id)/")
    }

    func deleteProjectDocument(id: Int) async throws {
        try await adminDelete(path: "project-document/\(id)/")
    }

    func downloadProjectDocument(id: Int) async throws -> Data {
        try await dataRequest(path: "project-document/\(id)/download/")
    }

    func uploadProjectFile(
        contractID: Int,
        folder: String,
        data: Data,
        fileName: String,
        mime: String,
        overwrite: Bool = false
    ) async throws -> [String: Any] {
        guard let token = TokenStore.shared.accessToken else {
            notifyUnauthorized()
            throw APIError.unauthorized
        }
        var request = URLRequest(url: try makeURL(path: "project-document/upload/", query: []))
        request.httpMethod = "POST"
        request.timeoutInterval = 120
        request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        let boundary = "Boundary-\(UUID().uuidString)"
        request.setValue("multipart/form-data; boundary=\(boundary)", forHTTPHeaderField: "Content-Type")

        var body = Data()
        func appendField(_ name: String, _ value: String) {
            body.append(Data("--\(boundary)\r\n".utf8))
            body.append(Data("Content-Disposition: form-data; name=\"\(name)\"\r\n\r\n".utf8))
            body.append(Data("\(value)\r\n".utf8))
        }
        appendField("contract", String(contractID))
        appendField("folder", folder)
        appendField("overwrite", overwrite ? "1" : "0")

        let safeName = fileName.replacingOccurrences(of: "\"", with: "_")
        body.append(Data("--\(boundary)\r\n".utf8))
        body.append(Data("Content-Disposition: form-data; name=\"file\"; filename=\"\(safeName)\"\r\n".utf8))
        body.append(Data("Content-Type: \(mime)\r\n\r\n".utf8))
        body.append(data)
        body.append(Data("\r\n--\(boundary)--\r\n".utf8))
        request.httpBody = body

        let (responseData, http) = try await perform(request)
        guard (200..<300).contains(http.statusCode) else {
            if http.statusCode == 401 {
                notifyUnauthorized()
            }
            throw APIError.http(http.statusCode, errorMessage(from: responseData, status: http.statusCode))
        }
        return (try? JSONSerialization.jsonObject(with: responseData)) as? [String: Any] ?? [:]
    }
}

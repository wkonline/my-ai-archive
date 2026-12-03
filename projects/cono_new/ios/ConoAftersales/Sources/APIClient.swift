import Foundation

extension Notification.Name {
    static let conoAuthExpired = Notification.Name("conoAuthExpired")
}

enum APIError: LocalizedError {
    case invalidURL
    case unauthorized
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
        case let .http(_, message):
            return message
        case .decoding:
            return "服务器返回的数据格式不正确。"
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
        var url = try baseURL().appendingPathComponent(path)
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
            throw APIError.decoding(error.localizedDescription)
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
            throw APIError.decoding(error.localizedDescription)
        }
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

}

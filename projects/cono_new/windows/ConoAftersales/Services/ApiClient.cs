using System.Net;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using ConoAftersales.Models;

namespace ConoAftersales.Services;

public sealed class ApiClient
{
    public static ApiClient Shared { get; } = new();

    private readonly HttpClient _http = new() { Timeout = TimeSpan.FromSeconds(40) };

    private readonly JsonSerializerOptions _json = new()
    {
        PropertyNameCaseInsensitive = true,
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull
    };

    public event Action? SessionExpired;

    private static string BaseUrl => SettingsStore.ServerRoot.TrimEnd('/') + "/api/";

    public Task<CaptchaResponse> GetCaptchaAsync() => GetAsync<CaptchaResponse>("auth/captcha/", auth: false);

    public Task<LoginResponse> LoginAsync(string username, string password, string captchaKey, string captchaCode)
    {
        var body = new { username, password, captcha_key = captchaKey, captcha_code = captchaCode };
        return PostAsync<LoginResponse>("auth/login/", body, auth: false);
    }

    public Task<JsonElement> GetJsonAsync(string path, Dictionary<string, string>? query = null) =>
        SendAsync(HttpMethod.Get, path, null, query);

    public Task<T> GetAsync<T>(string path, bool auth = true)
    {
        return GetAsync<T>(path, null, auth);
    }

    public async Task<T> GetAsync<T>(string path, Dictionary<string, string>? query, bool auth = true)
    {
        var element = await SendAsync(HttpMethod.Get, path, null, query, auth);
        return Deserialize<T>(element);
    }

    public async Task<T> PostAsync<T>(string path, object? body, bool auth = true)
    {
        var element = await SendAsync(HttpMethod.Post, path, body, null, auth);
        return Deserialize<T>(element);
    }

    public Task<JsonElement> PostJsonAsync(string path, object? body = null) =>
        SendAsync(HttpMethod.Post, path, body);

    public Task<JsonElement> PutJsonAsync(string path, object? body) =>
        SendAsync(HttpMethod.Put, path, body);

    public Task<JsonElement> PatchJsonAsync(string path, object? body) =>
        SendAsync(HttpMethod.Patch, path, body);

    public Task<JsonElement> DeleteJsonAsync(string path, object? body = null) =>
        SendAsync(HttpMethod.Delete, path, body);

    public async Task<Paginated<JsonElement>> GetPageAsync(
        string endpoint,
        string searchKey,
        string keyword,
        int page,
        int pageSize)
    {
        var query = new Dictionary<string, string>
        {
            ["page"] = page.ToString(),
            ["page_size"] = pageSize.ToString()
        };
        if (!string.IsNullOrWhiteSpace(keyword)) query[searchKey] = keyword;

        var element = await SendAsync(HttpMethod.Get, endpoint, null, query);
        var count = element.TryGetProperty("count", out var countValue) && countValue.TryGetInt32(out var parsed)
            ? parsed
            : 0;
        var results = new List<JsonElement>();
        if (element.TryGetProperty("results", out var resultsValue) && resultsValue.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in resultsValue.EnumerateArray()) results.Add(item.Clone());
        }
        return new Paginated<JsonElement> { Count = count, Results = results };
    }

    public async Task<List<OptionItem>> GetOptionsAsync(OptionSource source)
    {
        var (endpoint, idKey, labelKey) = source switch
        {
            OptionSource.Users => ("user/", "id", "username"),
            OptionSource.Departments => ("department/", "id", "title"),
            OptionSource.Roles => ("auth-role/", "key", "name"),
            OptionSource.Categories => ("productcategory/", "id", "name"),
            OptionSource.Warehouses => ("warehouse/", "id", "name"),
            _ => ("", "", "")
        };
        if (string.IsNullOrEmpty(endpoint)) return new List<OptionItem>();

        var page = await GetPageAsync(endpoint, "search", "", 1, 500);
        var options = new List<OptionItem>();
        foreach (var item in page.Results)
        {
            var id = item.TryGetProperty(idKey, out var idValue)
                ? idValue.ValueKind == JsonValueKind.Number ? idValue.ToString() : idValue.GetString() ?? ""
                : "";
            var label = item.TryGetProperty(labelKey, out var labelValue) ? labelValue.GetString() ?? "" : "";
            if (!string.IsNullOrEmpty(id))
            {
                options.Add(new OptionItem { Id = id, Label = string.IsNullOrWhiteSpace(label) ? id : label });
            }
        }
        return options;
    }

    private async Task<JsonElement> SendAsync(
        HttpMethod method,
        string path,
        object? body,
        Dictionary<string, string>? query = null,
        bool auth = true,
        bool retried = false)
    {
        var url = BaseUrl + path.TrimStart('/');
        if (query is { Count: > 0 })
        {
            var pairs = query.Select(pair =>
                $"{Uri.EscapeDataString(pair.Key)}={Uri.EscapeDataString(pair.Value)}");
            url += (url.Contains('?') ? "&" : "?") + string.Join("&", pairs);
        }

        using var request = new HttpRequestMessage(method, url);
        if (auth && !string.IsNullOrEmpty(TokenStore.AccessToken))
        {
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", TokenStore.AccessToken);
        }
        if (body is not null)
        {
            request.Content = new StringContent(JsonSerializer.Serialize(body, _json), Encoding.UTF8, "application/json");
        }

        HttpResponseMessage response;
        try
        {
            response = await _http.SendAsync(request);
        }
        catch (Exception ex)
        {
            throw new ApiException($"无法连接服务器：{ex.Message}");
        }

        if (response.StatusCode == HttpStatusCode.Unauthorized && auth && !retried)
        {
            if (await TryRefreshAsync())
            {
                return await SendAsync(method, path, body, query, auth, true);
            }
            SessionExpired?.Invoke();
            throw new ApiException("登录已过期，请重新登录", 401);
        }

        var text = await response.Content.ReadAsStringAsync();
        if (!response.IsSuccessStatusCode)
        {
            throw new ApiException(ExtractError(text, response.StatusCode), (int)response.StatusCode);
        }

        if (string.IsNullOrWhiteSpace(text)) return default;
        using var document = JsonDocument.Parse(text);
        return document.RootElement.Clone();
    }

    private async Task<bool> TryRefreshAsync()
    {
        if (string.IsNullOrEmpty(TokenStore.RefreshToken)) return false;
        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Post, BaseUrl + "auth/refresh/")
            {
                Content = new StringContent(
                    JsonSerializer.Serialize(new { refresh = TokenStore.RefreshToken }, _json),
                    Encoding.UTF8,
                    "application/json")
            };
            var response = await _http.SendAsync(request);
            if (!response.IsSuccessStatusCode) return false;

            var text = await response.Content.ReadAsStringAsync();
            using var document = JsonDocument.Parse(text);
            if (!document.RootElement.TryGetProperty("access", out var accessValue)) return false;

            var access = accessValue.GetString() ?? "";
            var refresh = document.RootElement.TryGetProperty("refresh", out var refreshValue)
                ? refreshValue.GetString() ?? TokenStore.RefreshToken!
                : TokenStore.RefreshToken!;
            if (string.IsNullOrEmpty(access)) return false;

            TokenStore.UpdateAccess(access, refresh);
            return true;
        }
        catch
        {
            return false;
        }
    }

    private T Deserialize<T>(JsonElement element)
    {
        if (element.ValueKind == JsonValueKind.Undefined) throw new ApiException("服务器返回为空");
        return element.Deserialize<T>(_json) ?? throw new ApiException("数据解析失败");
    }

    private static string ExtractError(string text, HttpStatusCode status)
    {
        try
        {
            using var document = JsonDocument.Parse(text);
            var root = document.RootElement;
            if (root.ValueKind == JsonValueKind.Object)
            {
                foreach (var key in new[] { "detail", "non_field_errors", "error" })
                {
                    if (!root.TryGetProperty(key, out var value)) continue;
                    if (value.ValueKind == JsonValueKind.Array && value.GetArrayLength() > 0)
                    {
                        return value[0].GetString() ?? value[0].ToString();
                    }
                    if (value.ValueKind == JsonValueKind.String)
                    {
                        return value.GetString() ?? "";
                    }
                }
                foreach (var property in root.EnumerateObject())
                {
                    if (property.Value.ValueKind == JsonValueKind.Array && property.Value.GetArrayLength() > 0)
                    {
                        return $"{property.Name}: {property.Value[0]}";
                    }
                    if (property.Value.ValueKind == JsonValueKind.String)
                    {
                        return $"{property.Name}: {property.Value.GetString()}";
                    }
                }
            }
        }
        catch
        {
        }
        return $"请求失败（{(int)status}）";
    }
}

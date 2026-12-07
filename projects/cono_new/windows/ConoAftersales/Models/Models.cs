using System.Text.Json;
using System.Text.Json.Serialization;

namespace ConoAftersales.Models;

public sealed class CaptchaResponse
{
    [JsonPropertyName("key")] public string Key { get; set; } = "";
    [JsonPropertyName("image")] public string Image { get; set; } = "";
}

public sealed class LoginResponse
{
    [JsonPropertyName("access")] public string Access { get; set; } = "";
    [JsonPropertyName("refresh")] public string Refresh { get; set; } = "";
    [JsonPropertyName("expires_at")] public long? ExpiresAt { get; set; }
    [JsonPropertyName("user")] public UserInfo User { get; set; } = new();
}

public sealed class UserInfo
{
    [JsonPropertyName("id")] public int Id { get; set; }
    [JsonPropertyName("username")] public string Username { get; set; } = "";
    [JsonPropertyName("name")] public string? Name { get; set; }
    [JsonPropertyName("role")] public string Role { get; set; } = "";
    [JsonPropertyName("role_display")] public string? RoleDisplay { get; set; }
    [JsonPropertyName("permissions")] public List<string> Permissions { get; set; } = new();

    [JsonIgnore]
    public string DisplayName => string.IsNullOrWhiteSpace(Name) ? Username : Name!;

    [JsonIgnore]
    public bool IsAdmin => Role == "admin";

    public bool Can(string code) => IsAdmin || Permissions.Contains(code);

    public bool CanAny(params string[] codes) => IsAdmin || codes.Any(Permissions.Contains);
}

public sealed class Paginated<T>
{
    [JsonPropertyName("count")] public int Count { get; set; }
    [JsonPropertyName("results")] public List<T> Results { get; set; } = new();
}

public sealed class AdminRecord
{
    public string Id { get; init; } = "";
    public Dictionary<string, JsonElement> Values { get; init; } = new();

    public string String(string key)
    {
        if (!Values.TryGetValue(key, out var value)) return "";
        return value.ValueKind switch
        {
            JsonValueKind.String => value.GetString() ?? "",
            JsonValueKind.Number => value.ToString(),
            JsonValueKind.True => "是",
            JsonValueKind.False => "否",
            JsonValueKind.Array => FormatArray(value),
            JsonValueKind.Null or JsonValueKind.Undefined => "",
            _ => value.ToString()
        };
    }

    private static string FormatArray(JsonElement value)
    {
        var items = value.EnumerateArray().ToList();
        if (items.Count == 0) return "";
        if (items.All(item => item.ValueKind == JsonValueKind.Object))
        {
            var names = items
                .Select(item => item.TryGetProperty("name", out var name) ? name.GetString() ?? "" : "")
                .Where(name => !string.IsNullOrEmpty(name))
                .ToList();
            if (names.Count > 0) return string.Join("、", names);
        }
        return items.Count.ToString();
    }

    public int Int(string key)
    {
        if (!Values.TryGetValue(key, out var value)) return 0;
        if (value.ValueKind == JsonValueKind.Number && value.TryGetInt32(out var number)) return number;
        return int.TryParse(String(key), out var parsed) ? parsed : 0;
    }

    public bool Bool(string key)
    {
        if (!Values.TryGetValue(key, out var value)) return false;
        return value.ValueKind switch
        {
            JsonValueKind.True => true,
            JsonValueKind.False => false,
            JsonValueKind.Number => value.TryGetInt32(out var number) && number != 0,
            _ => false
        };
    }

    public static AdminRecord FromJson(JsonElement element)
    {
        var values = new Dictionary<string, JsonElement>();
        foreach (var property in element.EnumerateObject())
        {
            values[property.Name] = property.Value.Clone();
        }
        var id = values.TryGetValue("id", out var idValue)
            ? idValue.ValueKind == JsonValueKind.Number ? idValue.ToString() : idValue.GetString() ?? ""
            : "";
        return new AdminRecord { Id = id, Values = values };
    }
}

public sealed class RowItem
{
    public string Title { get; init; } = "";
    public string Subtitle { get; init; } = "";
    public AdminRecord Record { get; init; } = new();
}

public sealed class FormArgs
{
    public string ModuleKey { get; init; } = "";
    public string? RecordId { get; init; }
    public AdminRecord? Record { get; init; }
}

public sealed class ApiException : Exception
{
    public int StatusCode { get; }

    public ApiException(string message, int statusCode = 0) : base(message)
    {
        StatusCode = statusCode;
    }
}

public sealed class BackupItem
{
    public string Name { get; init; } = "";
    public string Size { get; init; } = "";
    public string Created { get; init; } = "";
}

public sealed class MetricItem
{
    public string Title { get; init; } = "";
    public string Value { get; init; } = "";
    public Microsoft.UI.Xaml.Media.Brush Color { get; init; } =
        new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.SteelBlue);
}

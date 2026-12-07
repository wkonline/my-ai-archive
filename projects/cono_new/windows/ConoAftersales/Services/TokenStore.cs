using System.Text.Json;
using ConoAftersales.Models;

namespace ConoAftersales.Services;

public static class TokenStore
{
    private static readonly string Dir = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "ConoAftersales");
    private static readonly string FilePath = Path.Combine(Dir, "session.json");

    private sealed class Model
    {
        public string Access { get; set; } = "";
        public string Refresh { get; set; } = "";
        public UserInfo? User { get; set; }
    }

    public static string? AccessToken { get; private set; }
    public static string? RefreshToken { get; private set; }
    public static UserInfo? User { get; private set; }

    public static bool HasSession => !string.IsNullOrEmpty(AccessToken);

    public static void Load()
    {
        try
        {
            if (!File.Exists(FilePath)) return;
            var model = JsonSerializer.Deserialize<Model>(File.ReadAllText(FilePath));
            if (model is null || string.IsNullOrEmpty(model.Access)) return;
            AccessToken = model.Access;
            RefreshToken = model.Refresh;
            User = model.User;
        }
        catch
        {
        }
    }

    public static void SetSession(LoginResponse response)
    {
        AccessToken = response.Access;
        RefreshToken = response.Refresh;
        User = response.User;
        Save();
    }

    public static void UpdateAccess(string access, string refresh)
    {
        AccessToken = access;
        RefreshToken = refresh;
        Save();
    }

    public static void Clear()
    {
        AccessToken = null;
        RefreshToken = null;
        User = null;
        try
        {
            if (File.Exists(FilePath)) File.Delete(FilePath);
        }
        catch
        {
        }
    }

    private static void Save()
    {
        try
        {
            Directory.CreateDirectory(Dir);
            File.WriteAllText(FilePath, JsonSerializer.Serialize(new Model
            {
                Access = AccessToken ?? "",
                Refresh = RefreshToken ?? "",
                User = User
            }));
        }
        catch
        {
        }
    }
}

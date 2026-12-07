using System.Text.Json;

namespace ConoAftersales.Services;

public static class SettingsStore
{
    public const string DefaultServer = "http://192.168.1.202:8001";

    private static readonly string Dir = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "ConoAftersales");
    private static readonly string FilePath = Path.Combine(Dir, "settings.json");

    private sealed class Model
    {
        public string ServerRoot { get; set; } = DefaultServer;
    }

    public static string ServerRoot { get; set; } = DefaultServer;

    public static void Load()
    {
        try
        {
            if (!File.Exists(FilePath)) return;
            var model = JsonSerializer.Deserialize<Model>(File.ReadAllText(FilePath));
            if (model is not null && !string.IsNullOrWhiteSpace(model.ServerRoot))
            {
                ServerRoot = model.ServerRoot;
            }
        }
        catch
        {
        }
    }

    public static void Save()
    {
        try
        {
            Directory.CreateDirectory(Dir);
            File.WriteAllText(FilePath, JsonSerializer.Serialize(new Model { ServerRoot = ServerRoot }));
        }
        catch
        {
        }
    }
}

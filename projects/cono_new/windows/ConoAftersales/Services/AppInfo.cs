using System.Reflection;

namespace ConoAftersales.Services;

public static class AppInfo
{
    public static string Version
    {
        get
        {
            var version = Assembly.GetExecutingAssembly().GetName().Version;
            return version is null ? "1.7.0" : $"{version.Major}.{version.Minor}.{version.Build}";
        }
    }
}

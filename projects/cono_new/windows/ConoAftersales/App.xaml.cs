using Microsoft.UI.Xaml;
using ConoAftersales.Services;

namespace ConoAftersales;

public partial class App : Application
{
    public static Window? MainWindow { get; private set; }

    public App()
    {
        InitializeComponent();
        SettingsStore.Load();
        TokenStore.Load();
    }

    protected override void OnLaunched(LaunchActivatedEventArgs args)
    {
        MainWindow = new MainWindow();
        MainWindow.Activate();
    }
}

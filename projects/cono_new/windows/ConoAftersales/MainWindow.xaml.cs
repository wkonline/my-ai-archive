using ConoAftersales.Services;
using ConoAftersales.Views;
using Microsoft.UI.Composition.SystemBackdrops;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Windows.Graphics;

namespace ConoAftersales;

public sealed partial class MainWindow : Window
{
    public MainWindow()
    {
        InitializeComponent();
        Title = $"科诺 {AppInfo.Version}";
        NavigationService.Root = RootFrame;
        AppWindow.Resize(new SizeInt32(1280, 820));
        try
        {
            AppWindow.SetIcon(Path.Combine(AppContext.BaseDirectory, "Assets", "app.ico"));
        }
        catch
        {
        }
        try
        {
            SystemBackdrop = new MicaBackdrop();
        }
        catch
        {
        }
        RootFrame.Navigate(TokenStore.HasSession ? typeof(ShellPage) : typeof(LoginPage));
    }
}

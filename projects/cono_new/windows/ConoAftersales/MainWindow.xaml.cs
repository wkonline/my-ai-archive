using System;
using System.IO;
using System.Threading.Tasks;
using ConoAftersales.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Microsoft.Web.WebView2.Core;
using Windows.Graphics;
using Windows.System;

namespace ConoAftersales;

public sealed partial class MainWindow : Window
{
    private const string DefaultUrl = "http://192.168.1.202:8001";

    public MainWindow()
    {
        InitializeComponent();
        Title = $"科诺 {AppInfo.Version}";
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
        WebView.NavigationStarting += OnNavigationStarting;
        WebView.NavigationCompleted += OnNavigationCompleted;
        WebView.CoreWebView2Initialized += OnCoreWebView2Initialized;
        _ = InitializeWebViewAsync();
    }

    private async Task InitializeWebViewAsync()
    {
        try
        {
            var userData = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "ConoAftersales",
                "WebView2");
            var environment = await CoreWebView2Environment.CreateAsync(null, userData, null);
            await WebView.EnsureCoreWebView2Async(environment);
            WebView.CoreWebView2.Navigate(DefaultUrl);
        }
        catch (Exception ex)
        {
            ShowError("无法启动 WebView2", ex.Message);
        }
    }

    private void OnCoreWebView2Initialized(WebView2 sender, CoreWebView2InitializedEventArgs args)
    {
        if (args.Exception is not null)
        {
            ShowError("WebView2 初始化失败", args.Exception.Message);
            return;
        }
        sender.CoreWebView2.NewWindowRequested += OnNewWindowRequested;
    }

    private void OnNewWindowRequested(CoreWebView2 sender, CoreWebView2NewWindowRequestedEventArgs args)
    {
        args.Handled = true;
        if (!Uri.TryCreate(args.Uri, UriKind.Absolute, out var uri))
        {
            return;
        }
        if (uri.Host.Equals("192.168.1.202", StringComparison.OrdinalIgnoreCase))
        {
            sender.Navigate(args.Uri);
        }
        else
        {
            _ = Launcher.LaunchUriAsync(uri);
        }
    }

    private void OnNavigationStarting(WebView2 sender, CoreWebView2NavigationStartingEventArgs args)
    {
        LoadingPanel.Visibility = Visibility.Visible;
        ErrorPanel.Visibility = Visibility.Collapsed;
    }

    private void OnNavigationCompleted(WebView2 sender, CoreWebView2NavigationCompletedEventArgs args)
    {
        LoadingPanel.Visibility = Visibility.Collapsed;
        if (args.IsSuccess)
        {
            ErrorPanel.Visibility = Visibility.Collapsed;
        }
        else
        {
            ShowError("无法连接服务器", $"请确认 NAS 服务器 {DefaultUrl} 可访问。\n错误：{args.WebErrorStatus}");
        }
    }

    private void ShowError(string title, string message)
    {
        LoadingPanel.Visibility = Visibility.Collapsed;
        ErrorTitle.Text = title;
        ErrorText.Text = message;
        ErrorPanel.Visibility = Visibility.Visible;
    }

    private void Retry_Click(object sender, RoutedEventArgs e)
    {
        ErrorPanel.Visibility = Visibility.Collapsed;
        LoadingPanel.Visibility = Visibility.Visible;
        if (WebView.CoreWebView2 is not null)
        {
            WebView.CoreWebView2.Navigate(DefaultUrl);
        }
        else
        {
            _ = InitializeWebViewAsync();
        }
    }
}

using ConoAftersales.Models;
using ConoAftersales.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media.Imaging;
using Windows.Storage.Streams;

namespace ConoAftersales.Views;

public sealed partial class LoginPage : Page
{
    private CaptchaResponse? _captcha;
    private bool _busy;

    public LoginPage()
    {
        InitializeComponent();
        Loaded += LoginPage_Loaded;
    }

    private async void LoginPage_Loaded(object sender, RoutedEventArgs e)
    {
        ServerButton.Content = SettingsStore.ServerRoot;
        await LoadCaptchaAsync();
    }

    private async Task LoadCaptchaAsync()
    {
        try
        {
            _captcha = await ApiClient.Shared.GetCaptchaAsync();
            CaptchaImage.Source = await DecodeImageAsync(_captcha.Image);
            ErrorBar.IsOpen = false;
        }
        catch (Exception ex)
        {
            _captcha = null;
            ShowError(ex.Message);
        }
    }

    private static async Task<BitmapImage?> DecodeImageAsync(string dataUrl)
    {
        if (string.IsNullOrWhiteSpace(dataUrl)) return null;
        var marker = dataUrl.IndexOf("base64,", StringComparison.Ordinal);
        var base64 = marker >= 0 ? dataUrl[(marker + 7)..] : dataUrl;
        var bytes = Convert.FromBase64String(base64);

        var stream = new InMemoryRandomAccessStream();
        using (var writer = new DataWriter(stream.GetOutputStreamAt(0)))
        {
            writer.WriteBytes(bytes);
            await writer.StoreAsync();
            await writer.FlushAsync();
            writer.DetachStream();
        }
        stream.Seek(0);

        var bitmap = new BitmapImage();
        await bitmap.SetSourceAsync(stream);
        return bitmap;
    }

    private void ShowError(string message)
    {
        ErrorBar.Message = message;
        ErrorBar.IsOpen = true;
    }

    private async void CaptchaButton_Click(object sender, RoutedEventArgs e)
    {
        if (_busy) return;
        await LoadCaptchaAsync();
    }

    private async void LoginButton_Click(object sender, RoutedEventArgs e)
    {
        if (_busy) return;
        if (_captcha is null)
        {
            ShowError("验证码加载失败，请点击验证码刷新。");
            return;
        }

        var username = UsernameBox.Text.Trim();
        var password = PasswordBox.Password;
        var captchaCode = CaptchaBox.Text.Trim();
        if (string.IsNullOrEmpty(username) || string.IsNullOrEmpty(password) || string.IsNullOrEmpty(captchaCode))
        {
            ShowError("请填写用户名、密码和验证码。");
            return;
        }

        _busy = true;
        LoginButton.IsEnabled = false;
        try
        {
            var response = await ApiClient.Shared.LoginAsync(username, password, _captcha.Key, captchaCode);
            TokenStore.SetSession(response);
            NavigationService.GoToShell();
        }
        catch (Exception ex)
        {
            ShowError(ex.Message);
            CaptchaBox.Text = "";
            await LoadCaptchaAsync();
        }
        finally
        {
            _busy = false;
            LoginButton.IsEnabled = true;
        }
    }

    private async void ServerButton_Click(object sender, RoutedEventArgs e)
    {
        var box = new TextBox { Text = SettingsStore.ServerRoot, PlaceholderText = "http://192.168.1.202:8001" };
        var dialog = new ContentDialog
        {
            Title = "服务器地址",
            Content = box,
            PrimaryButtonText = "保存",
            CloseButtonText = "取消",
            DefaultButton = ContentDialogButton.Primary,
            XamlRoot = XamlRoot
        };
        if (await dialog.ShowAsync() != ContentDialogResult.Primary) return;

        var value = box.Text.Trim().TrimEnd('/');
        if (!value.StartsWith("http://", StringComparison.OrdinalIgnoreCase) &&
            !value.StartsWith("https://", StringComparison.OrdinalIgnoreCase))
        {
            ShowError("服务器地址需要以 http:// 或 https:// 开头。");
            return;
        }

        SettingsStore.ServerRoot = value;
        SettingsStore.Save();
        ServerButton.Content = value;
        await LoadCaptchaAsync();
    }
}

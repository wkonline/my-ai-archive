using ConoAftersales.Models;
using ConoAftersales.Modules;
using ConoAftersales.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Navigation;

namespace ConoAftersales.Views;

public sealed partial class ProfilePage : Page
{
    public ProfilePage()
    {
        InitializeComponent();
    }

    protected override void OnNavigatedTo(NavigationEventArgs e)
    {
        base.OnNavigatedTo(e);
        var user = TokenStore.User;
        NameText.Text = user?.DisplayName ?? "未登录";
        RoleText.Text = user?.RoleDisplay ?? user?.Role ?? "";
        ServerText.Text = $"服务器：{SettingsStore.ServerRoot}";

        if (user is null) return;
        BasicGrid.ItemsSource = ModuleCatalog.ForCategory("basic").Where(m => m.IsVisible(user)).ToList();
        SystemGrid.ItemsSource = ModuleCatalog.ForCategory("system").Where(m => m.IsVisible(user)).ToList();
    }

    private void Module_ItemClick(object sender, ItemClickEventArgs e)
    {
        if (e.ClickedItem is not ModuleDefinition module) return;
        switch (module.Key)
        {
            case "company":
                NavigationService.GoTo(typeof(CompanyPage));
                break;
            case "systemSetting":
                NavigationService.GoTo(typeof(SystemSettingPage));
                break;
            case "backup":
                NavigationService.GoTo(typeof(BackupPage));
                break;
            default:
                NavigationService.GoTo(typeof(ModuleListPage), module.Key);
                break;
        }
    }

    private void EditProfile_Click(object sender, RoutedEventArgs e) =>
        NavigationService.GoTo(typeof(ProfileEditPage));

    private void ChangePassword_Click(object sender, RoutedEventArgs e) =>
        NavigationService.GoTo(typeof(PasswordChangePage));

    private async void Server_Click(object sender, RoutedEventArgs e)
    {
        var box = new TextBox { Text = SettingsStore.ServerRoot };
        var dialog = new ContentDialog
        {
            Title = "服务器地址",
            Content = box,
            PrimaryButtonText = "保存",
            CloseButtonText = "取消",
            XamlRoot = XamlRoot
        };
        if (await dialog.ShowAsync() != ContentDialogResult.Primary) return;

        var value = box.Text.Trim().TrimEnd('/');
        if (!value.StartsWith("http://", StringComparison.OrdinalIgnoreCase) &&
            !value.StartsWith("https://", StringComparison.OrdinalIgnoreCase)) return;

        SettingsStore.ServerRoot = value;
        SettingsStore.Save();
        ServerText.Text = $"服务器：{value}";
    }

    private void Logout_Click(object sender, RoutedEventArgs e) => NavigationService.GoToLogin();
}

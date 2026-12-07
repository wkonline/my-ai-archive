using ConoAftersales.Services;
using Microsoft.UI.Text;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;

namespace ConoAftersales.Views;

public sealed partial class PasswordChangePage : Page
{
    private readonly PasswordBox _oldBox = new();
    private readonly PasswordBox _newBox = new();
    private readonly PasswordBox _confirmBox = new();

    public PasswordChangePage()
    {
        InitializeComponent();
        BuildForm();
    }

    private void BuildForm()
    {
        FormPanel.Children.Add(new TextBlock { Text = "原密码", FontWeight = FontWeights.SemiBold });
        FormPanel.Children.Add(_oldBox);
        FormPanel.Children.Add(new TextBlock { Text = "新密码", FontWeight = FontWeights.SemiBold });
        FormPanel.Children.Add(_newBox);
        FormPanel.Children.Add(new TextBlock { Text = "确认新密码", FontWeight = FontWeights.SemiBold });
        FormPanel.Children.Add(_confirmBox);
    }

    private async void Save_Click(object sender, RoutedEventArgs e)
    {
        ErrorBar.IsOpen = false;
        if (string.IsNullOrEmpty(_oldBox.Password) || string.IsNullOrEmpty(_newBox.Password))
        {
            ShowError("请填写原密码和新密码。");
            return;
        }
        if (_newBox.Password != _confirmBox.Password)
        {
            ShowError("两次输入的新密码不一致。");
            return;
        }

        Loading.IsActive = true;
        SaveButton.IsEnabled = false;
        try
        {
            await ApiClient.Shared.PostJsonAsync("auth/change-password/", new
            {
                old_password = _oldBox.Password,
                new_password = _newBox.Password,
                confirm_password = _confirmBox.Password
            });
            var dialog = new ContentDialog
            {
                Title = "密码修改成功",
                Content = "请使用新密码重新登录。",
                CloseButtonText = "好",
                XamlRoot = XamlRoot
            };
            await dialog.ShowAsync();
            NavigationService.GoToLogin();
        }
        catch (Exception ex)
        {
            ShowError(ex.Message);
        }
        finally
        {
            Loading.IsActive = false;
            SaveButton.IsEnabled = true;
        }
    }

    private void ShowError(string message)
    {
        ErrorBar.Message = message;
        ErrorBar.IsOpen = true;
    }

    private void Back_Click(object sender, RoutedEventArgs e) => NavigationService.GoBack();
}

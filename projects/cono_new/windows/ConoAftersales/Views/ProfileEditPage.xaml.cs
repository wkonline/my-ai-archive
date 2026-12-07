using System.Text.Json;
using ConoAftersales.Models;
using ConoAftersales.Services;
using Microsoft.UI.Text;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;

namespace ConoAftersales.Views;

public sealed partial class ProfileEditPage : Page
{
    private readonly TextBox _usernameBox = new() { IsReadOnly = true };
    private readonly TextBox _phoneBox = new();
    private readonly TextBox _idNumberBox = new();
    private readonly TextBox _addressBox = new() { AcceptsReturn = true, TextWrapping = TextWrapping.Wrap, Height = 100 };
    private readonly ComboBox _genderBox = new();
    private readonly ComboBox _departmentBox = new();
    private List<OptionItem> _departments = new();

    public ProfileEditPage()
    {
        InitializeComponent();
        Loaded += ProfileEditPage_Loaded;
    }

    private async void ProfileEditPage_Loaded(object sender, RoutedEventArgs e)
    {
        BuildForm();
        await LoadAsync();
    }

    private void BuildForm()
    {
        _genderBox.ItemsSource = new List<OptionItem>
        {
            new() { Id = "1", Label = "男" },
            new() { Id = "2", Label = "女" }
        };
        _genderBox.DisplayMemberPath = "Label";
        _departmentBox.DisplayMemberPath = "Label";

        FormPanel.Children.Add(new TextBlock { Text = "用户名", FontWeight = FontWeights.SemiBold });
        FormPanel.Children.Add(_usernameBox);
        FormPanel.Children.Add(new TextBlock { Text = "性别", FontWeight = FontWeights.SemiBold });
        FormPanel.Children.Add(_genderBox);
        FormPanel.Children.Add(new TextBlock { Text = "手机", FontWeight = FontWeights.SemiBold });
        FormPanel.Children.Add(_phoneBox);
        FormPanel.Children.Add(new TextBlock { Text = "身份证号", FontWeight = FontWeights.SemiBold });
        FormPanel.Children.Add(_idNumberBox);
        FormPanel.Children.Add(new TextBlock { Text = "所属部门", FontWeight = FontWeights.SemiBold });
        FormPanel.Children.Add(_departmentBox);
        FormPanel.Children.Add(new TextBlock { Text = "地址", FontWeight = FontWeights.SemiBold });
        FormPanel.Children.Add(_addressBox);
    }

    private async Task LoadAsync()
    {
        Loading.IsActive = true;
        try
        {
            var me = await ApiClient.Shared.GetJsonAsync("user/me/");
            _usernameBox.Text = me.TryGetProperty("username", out var username) ? username.GetString() ?? "" : "";
            _phoneBox.Text = me.TryGetProperty("phone", out var phone) ? phone.GetString() ?? "" : "";
            _idNumberBox.Text = me.TryGetProperty("id_number", out var idNumber) ? idNumber.GetString() ?? "" : "";
            _addressBox.Text = me.TryGetProperty("address", out var address) ? address.GetString() ?? "" : "";

            var gender = me.TryGetProperty("gender", out var genderValue) && genderValue.TryGetInt32(out var genderId) ? genderId : 0;
            _genderBox.SelectedItem = ((List<OptionItem>)_genderBox.ItemsSource)
                .FirstOrDefault(option => option.Id == gender.ToString());

            var department = me.TryGetProperty("department", out var departmentValue) && departmentValue.TryGetInt32(out var departmentId)
                ? departmentId
                : 0;

            var options = await ApiClient.Shared.GetJsonAsync("user/profile-options/");
            _departments = new List<OptionItem>();
            if (options.TryGetProperty("departments", out var departments) && departments.ValueKind == JsonValueKind.Array)
            {
                foreach (var item in departments.EnumerateArray())
                {
                    var id = item.TryGetProperty("id", out var idValue) ? idValue.ToString() : "";
                    var title = item.TryGetProperty("title", out var titleValue) ? titleValue.GetString() ?? "" : "";
                    if (!string.IsNullOrEmpty(id)) _departments.Add(new OptionItem { Id = id, Label = title });
                }
            }
            _departmentBox.ItemsSource = _departments;
            _departmentBox.SelectedItem = _departments.FirstOrDefault(option => option.Id == department.ToString());
        }
        catch (Exception ex)
        {
            await ShowErrorAsync(ex.Message);
        }
        finally
        {
            Loading.IsActive = false;
        }
    }

    private async void Save_Click(object sender, RoutedEventArgs e)
    {
        var payload = new Dictionary<string, object?>
        {
            ["phone"] = _phoneBox.Text.Trim(),
            ["id_number"] = _idNumberBox.Text.Trim(),
            ["address"] = _addressBox.Text.Trim()
        };
        if (_genderBox.SelectedItem is OptionItem gender && int.TryParse(gender.Id, out var genderId))
        {
            payload["gender"] = genderId;
        }
        if (_departmentBox.SelectedItem is OptionItem department && int.TryParse(department.Id, out var departmentId))
        {
            payload["department"] = departmentId;
        }

        Loading.IsActive = true;
        SaveButton.IsEnabled = false;
        try
        {
            await ApiClient.Shared.PostJsonAsync("user/profile/", payload);
            var dialog = new ContentDialog { Title = "提示", Content = "保存成功", CloseButtonText = "好", XamlRoot = XamlRoot };
            await dialog.ShowAsync();
        }
        catch (Exception ex)
        {
            await ShowErrorAsync(ex.Message);
        }
        finally
        {
            Loading.IsActive = false;
            SaveButton.IsEnabled = true;
        }
    }

    private async Task ShowErrorAsync(string message)
    {
        var dialog = new ContentDialog { Title = "操作失败", Content = message, CloseButtonText = "好", XamlRoot = XamlRoot };
        await dialog.ShowAsync();
    }

    private void Back_Click(object sender, RoutedEventArgs e) => NavigationService.GoBack();
}

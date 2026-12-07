using System.Text.Json;
using ConoAftersales.Models;
using ConoAftersales.Services;
using Microsoft.UI.Text;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;

namespace ConoAftersales.Views;

public sealed partial class SystemSettingPage : Page
{
    private readonly TextBox _titleBox = new();
    private readonly TextBox _pageSizeBox = new();
    private string? _recordId;

    public SystemSettingPage()
    {
        InitializeComponent();
        Loaded += SystemSettingPage_Loaded;
    }

    private async void SystemSettingPage_Loaded(object sender, RoutedEventArgs e)
    {
        BuildForm();
        await LoadAsync();
    }

    private void BuildForm()
    {
        FormPanel.Children.Add(new TextBlock { Text = "网站标题", FontWeight = FontWeights.SemiBold });
        FormPanel.Children.Add(_titleBox);
        FormPanel.Children.Add(new TextBlock { Text = "每页条数", FontWeight = FontWeights.SemiBold });
        FormPanel.Children.Add(_pageSizeBox);
    }

    private async Task LoadAsync()
    {
        Loading.IsActive = true;
        try
        {
            var element = await ApiClient.Shared.GetJsonAsync("system-setting/");
            var record = ExtractRecord(element);
            if (record is null) return;
            _recordId = record.Id;
            _titleBox.Text = record.String("site_title");
            _pageSizeBox.Text = record.String("page_size");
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

    private static AdminRecord? ExtractRecord(JsonElement element)
    {
        if (element.ValueKind == JsonValueKind.Array)
        {
            var first = element.EnumerateArray().FirstOrDefault();
            return first.ValueKind == JsonValueKind.Undefined ? null : AdminRecord.FromJson(first);
        }
        if (element.ValueKind == JsonValueKind.Object)
        {
            if (element.TryGetProperty("results", out var results) && results.ValueKind == JsonValueKind.Array)
            {
                var first = results.EnumerateArray().FirstOrDefault();
                return first.ValueKind == JsonValueKind.Undefined ? null : AdminRecord.FromJson(first);
            }
            return AdminRecord.FromJson(element);
        }
        return null;
    }

    private async void Save_Click(object sender, RoutedEventArgs e)
    {
        if (!int.TryParse(_pageSizeBox.Text.Trim(), out var pageSize) || pageSize < 1)
        {
            await ShowErrorAsync("每页条数需要填写大于 0 的数字。");
            return;
        }

        var payload = new Dictionary<string, object?>
        {
            ["site_title"] = _titleBox.Text.Trim(),
            ["page_size"] = pageSize
        };

        Loading.IsActive = true;
        SaveButton.IsEnabled = false;
        try
        {
            if (_recordId is null)
            {
                await ApiClient.Shared.PostJsonAsync("system-setting/", payload);
            }
            else
            {
                await ApiClient.Shared.PutJsonAsync($"system-setting/{_recordId}/", payload);
            }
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

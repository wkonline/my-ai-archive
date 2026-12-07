using System.Text.Json;
using ConoAftersales.Models;
using ConoAftersales.Services;
using Microsoft.UI.Text;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;

namespace ConoAftersales.Views;

public sealed partial class CompanyPage : Page
{
    private static readonly (string Key, string Label)[] Fields =
    {
        ("company_name", "公司名称"),
        ("company_tax_number", "公司税号"),
        ("company_bank_account", "银行账号"),
        ("company_bank", "开户行"),
        ("company_bank_code", "银行行号"),
        ("company_phone", "公司电话"),
        ("company_address", "公司地址"),
        ("company_fax", "公司传真"),
        ("company_email", "公司邮箱"),
        ("company_website", "公司网址")
    };

    private readonly Dictionary<string, TextBox> _boxes = new();
    private string? _recordId;

    public CompanyPage()
    {
        InitializeComponent();
        Loaded += CompanyPage_Loaded;
    }

    private async void CompanyPage_Loaded(object sender, RoutedEventArgs e)
    {
        BuildForm();
        await LoadAsync();
    }

    private void BuildForm()
    {
        foreach (var (key, label) in Fields)
        {
            FormPanel.Children.Add(new TextBlock { Text = label, FontWeight = FontWeights.SemiBold });
            var box = new TextBox();
            _boxes[key] = box;
            FormPanel.Children.Add(box);
        }
    }

    private async Task LoadAsync()
    {
        Loading.IsActive = true;
        try
        {
            var element = await ApiClient.Shared.GetJsonAsync("company/");
            var record = ExtractRecord(element);
            if (record is null) return;
            _recordId = record.Id;
            foreach (var (key, _) in Fields)
            {
                if (_boxes.TryGetValue(key, out var box)) box.Text = record.String(key);
            }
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
        var payload = new Dictionary<string, object?>();
        foreach (var (key, _) in Fields)
        {
            if (_boxes.TryGetValue(key, out var box)) payload[key] = box.Text.Trim();
        }

        Loading.IsActive = true;
        SaveButton.IsEnabled = false;
        try
        {
            if (_recordId is null)
            {
                await ApiClient.Shared.PostJsonAsync("company/", payload);
            }
            else
            {
                await ApiClient.Shared.PutJsonAsync($"company/{_recordId}/", payload);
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

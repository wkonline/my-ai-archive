using System.Text.Json;
using ConoAftersales.Models;
using ConoAftersales.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;

namespace ConoAftersales.Views;

public sealed partial class BackupPage : Page
{
    public BackupPage()
    {
        InitializeComponent();
        Loaded += BackupPage_Loaded;
    }

    private async void BackupPage_Loaded(object sender, RoutedEventArgs e) => await LoadAsync();

    private async Task LoadAsync()
    {
        Loading.IsActive = true;
        try
        {
            var element = await ApiClient.Shared.GetJsonAsync("backup/list/");
            var items = new List<BackupItem>();
            if (element.TryGetProperty("backups", out var backups) && backups.ValueKind == JsonValueKind.Array)
            {
                foreach (var item in backups.EnumerateArray())
                {
                    items.Add(new BackupItem
                    {
                        Name = item.TryGetProperty("name", out var name) ? name.GetString() ?? "" : "",
                        Size = item.TryGetProperty("size", out var size) ? size.ToString() : "",
                        Created = item.TryGetProperty("created", out var created) ? created.GetString() ?? "" : ""
                    });
                }
            }

            List.ItemsSource = items;
            if (items.Count == 0)
            {
                StatusBar.Severity = InfoBarSeverity.Informational;
                StatusBar.Message = "暂无备份文件。";
                StatusBar.IsOpen = true;
            }
        }
        catch (Exception ex)
        {
            StatusBar.Severity = InfoBarSeverity.Error;
            StatusBar.Message = ex.Message;
            StatusBar.IsOpen = true;
        }
        finally
        {
            Loading.IsActive = false;
        }
    }

    private async void Create_Click(object sender, RoutedEventArgs e)
    {
        Loading.IsActive = true;
        try
        {
            await ApiClient.Shared.PostJsonAsync("backup/create/", new { });
            StatusBar.Severity = InfoBarSeverity.Success;
            StatusBar.Message = "备份任务已开始，请稍后刷新。";
            StatusBar.IsOpen = true;
            await Task.Delay(1500);
            await LoadAsync();
        }
        catch (Exception ex)
        {
            StatusBar.Severity = InfoBarSeverity.Error;
            StatusBar.Message = ex.Message;
            StatusBar.IsOpen = true;
        }
        finally
        {
            Loading.IsActive = false;
        }
    }

    private async void Restore_Click(object sender, RoutedEventArgs e)
    {
        if (sender is not Button { Tag: string name } || string.IsNullOrEmpty(name)) return;

        var confirm = new ContentDialog
        {
            Title = "确认恢复",
            Content = $"恢复「{name}」会覆盖当前数据库，确定继续吗？",
            PrimaryButtonText = "恢复",
            CloseButtonText = "取消",
            DefaultButton = ContentDialogButton.Close,
            XamlRoot = XamlRoot
        };
        if (await confirm.ShowAsync() != ContentDialogResult.Primary) return;

        Loading.IsActive = true;
        try
        {
            var element = await ApiClient.Shared.PostJsonAsync("backup/restore/", new { name });
            var jobId = element.TryGetProperty("job_id", out var job) ? job.ToString() : "";
            StatusBar.Severity = InfoBarSeverity.Informational;
            StatusBar.Message = "恢复任务已开始，正在等待完成…";
            StatusBar.IsOpen = true;
            await PollRestoreAsync(jobId);
        }
        catch (Exception ex)
        {
            StatusBar.Severity = InfoBarSeverity.Error;
            StatusBar.Message = ex.Message;
            StatusBar.IsOpen = true;
        }
        finally
        {
            Loading.IsActive = false;
        }
    }

    private async Task PollRestoreAsync(string jobId)
    {
        for (var i = 0; i < 60; i++)
        {
            await Task.Delay(2000);
            try
            {
                var query = new Dictionary<string, string> { ["job_id"] = jobId };
                var element = await ApiClient.Shared.GetJsonAsync("backup/restore/status/", query);
                var status = element.TryGetProperty("status", out var statusValue) ? statusValue.GetString() ?? "" : "";
                var message = element.TryGetProperty("message", out var messageValue) ? messageValue.GetString() ?? "" : "";
                StatusBar.Message = string.IsNullOrEmpty(message) ? $"恢复状态：{status}" : message;
                if (status is "done" or "success" or "failed" or "error")
                {
                    StatusBar.Severity = status is "failed" or "error" ? InfoBarSeverity.Error : InfoBarSeverity.Success;
                    return;
                }
            }
            catch
            {
            }
        }
    }

    private async void Delete_Click(object sender, RoutedEventArgs e)
    {
        if (sender is not Button { Tag: string name } || string.IsNullOrEmpty(name)) return;

        var confirm = new ContentDialog
        {
            Title = "确认删除",
            Content = $"确定删除备份「{name}」吗？",
            PrimaryButtonText = "删除",
            CloseButtonText = "取消",
            DefaultButton = ContentDialogButton.Close,
            XamlRoot = XamlRoot
        };
        if (await confirm.ShowAsync() != ContentDialogResult.Primary) return;

        Loading.IsActive = true;
        try
        {
            await ApiClient.Shared.DeleteJsonAsync("backup/delete/", new { name });
            await LoadAsync();
        }
        catch (Exception ex)
        {
            StatusBar.Severity = InfoBarSeverity.Error;
            StatusBar.Message = ex.Message;
            StatusBar.IsOpen = true;
        }
        finally
        {
            Loading.IsActive = false;
        }
    }

    private void Back_Click(object sender, RoutedEventArgs e) => NavigationService.GoBack();
}

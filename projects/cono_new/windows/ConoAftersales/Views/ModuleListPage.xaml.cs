using ConoAftersales.Models;
using ConoAftersales.Modules;
using ConoAftersales.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Navigation;

namespace ConoAftersales.Views;

public sealed partial class ModuleListPage : Page
{
    private const int PageSize = 20;
    private ModuleDefinition? _module;
    private int _page = 1;
    private int _total;
    private string _keyword = "";

    public ModuleListPage()
    {
        InitializeComponent();
    }

    protected override async void OnNavigatedTo(NavigationEventArgs e)
    {
        base.OnNavigatedTo(e);
        _module = ModuleCatalog.ByKey(e.Parameter as string ?? "");
        if (_module is null)
        {
            TitleText.Text = "未知模块";
            return;
        }

        TitleText.Text = _module.Title;
        AddButton.Visibility = _module.CanCreate ? Visibility.Visible : Visibility.Collapsed;
        SearchBox.PlaceholderText = $"搜索{_module.Title}";
        _page = 1;
        _keyword = "";
        await LoadAsync();
    }

    private async Task LoadAsync()
    {
        if (_module?.Endpoint is null) return;
        Loading.IsActive = true;
        StatusText.Text = "加载中…";
        try
        {
            var page = await ApiClient.Shared.GetPageAsync(_module.Endpoint, _module.SearchKey, _keyword, _page, PageSize);
            _total = page.Count;
            var rows = page.Results.Select(item =>
            {
                var record = AdminRecord.FromJson(item);
                var title = _module.Columns.Count > 0 ? record.String(_module.Columns[0].Key) : record.String("name");
                if (string.IsNullOrWhiteSpace(title)) title = $"#{record.Id}";
                var subtitle = string.Join(" · ", _module.Columns.Skip(1)
                    .Select(column => $"{column.Title}: {record.String(column.Key)}")
                    .Where(text => !text.EndsWith(": ", StringComparison.Ordinal)));
                return new RowItem { Title = title, Subtitle = subtitle, Record = record };
            }).ToList();

            List.ItemsSource = rows;
            var pages = Math.Max(1, (int)Math.Ceiling(_total / (double)PageSize));
            StatusText.Text = $"共 {_total} 条 · 第 {_page}/{pages} 页";
        }
        catch (Exception ex)
        {
            StatusText.Text = ex.Message;
        }
        finally
        {
            Loading.IsActive = false;
        }
    }

    private async void List_ItemClick(object sender, ItemClickEventArgs e)
    {
        if (_module is null || e.ClickedItem is not RowItem row) return;
        await ShowDetailAsync(row.Record);
    }

    private async Task ShowDetailAsync(AdminRecord record)
    {
        var panel = new StackPanel { Spacing = 10, MinWidth = 420 };
        foreach (var column in _module!.Columns)
        {
            panel.Children.Add(new TextBlock
            {
                Text = $"{column.Title}：{record.String(column.Key)}",
                TextWrapping = TextWrapping.Wrap
            });
        }

        if (_module.Columns.Count == 0)
        {
            foreach (var pair in record.Values.Where(p => p.Key is not ("id" or "is_delete")))
            {
                panel.Children.Add(new TextBlock
                {
                    Text = $"{pair.Key}：{record.String(pair.Key)}",
                    TextWrapping = TextWrapping.Wrap
                });
            }
        }

        var dialog = new ContentDialog
        {
            Title = $"{_module.Title} · #{record.Id}",
            Content = new ScrollViewer { Content = panel, MaxHeight = 460 },
            CloseButtonText = "关闭",
            XamlRoot = XamlRoot
        };
        if (_module.CanEdit) dialog.PrimaryButtonText = "编辑";
        if (_module.CanDelete) dialog.SecondaryButtonText = "删除";

        var result = await dialog.ShowAsync();
        if (result == ContentDialogResult.Primary && _module.CanEdit)
        {
            NavigationService.GoTo(typeof(ModuleFormPage), new FormArgs
            {
                ModuleKey = _module.Key,
                RecordId = record.Id,
                Record = record
            });
        }
        else if (result == ContentDialogResult.Secondary && _module.CanDelete)
        {
            await DeleteAsync(record);
        }
    }

    private async Task DeleteAsync(AdminRecord record)
    {
        var titleKey = _module!.Columns.FirstOrDefault()?.Key ?? "name";
        var confirm = new ContentDialog
        {
            Title = "确认删除",
            Content = $"确定删除「{record.String(titleKey)}」吗？",
            PrimaryButtonText = "删除",
            CloseButtonText = "取消",
            DefaultButton = ContentDialogButton.Close,
            XamlRoot = XamlRoot
        };
        if (await confirm.ShowAsync() != ContentDialogResult.Primary) return;

        try
        {
            await ApiClient.Shared.DeleteJsonAsync($"{_module.Endpoint}{record.Id}/");
            await LoadAsync();
        }
        catch (Exception ex)
        {
            await ShowErrorAsync(ex.Message);
        }
    }

    private async Task ShowErrorAsync(string message)
    {
        var dialog = new ContentDialog
        {
            Title = "操作失败",
            Content = message,
            CloseButtonText = "好",
            XamlRoot = XamlRoot
        };
        await dialog.ShowAsync();
    }

    private void Add_Click(object sender, RoutedEventArgs e)
    {
        if (_module?.CanCreate != true) return;
        NavigationService.GoTo(typeof(ModuleFormPage), new FormArgs { ModuleKey = _module.Key });
    }

    private void Back_Click(object sender, RoutedEventArgs e) => NavigationService.GoBack();

    private async void SearchBox_QuerySubmitted(AutoSuggestBox sender, AutoSuggestBoxQuerySubmittedEventArgs args)
    {
        _keyword = args.QueryText.Trim();
        _page = 1;
        await LoadAsync();
    }

    private async void Prev_Click(object sender, RoutedEventArgs e)
    {
        if (_page <= 1) return;
        _page--;
        await LoadAsync();
    }

    private async void Next_Click(object sender, RoutedEventArgs e)
    {
        if (_page * PageSize >= _total) return;
        _page++;
        await LoadAsync();
    }
}

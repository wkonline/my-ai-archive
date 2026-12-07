using ConoAftersales.Models;
using ConoAftersales.Modules;
using ConoAftersales.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Navigation;

namespace ConoAftersales.Views;

public sealed partial class HubPage : Page
{
    public HubPage()
    {
        InitializeComponent();
    }

    protected override void OnNavigatedTo(NavigationEventArgs e)
    {
        base.OnNavigatedTo(e);
        var category = e.Parameter as string ?? "business";
        var user = TokenStore.User;
        var modules = ModuleCatalog.ForCategory(category)
            .Where(m => user is null || m.IsVisible(user))
            .ToList();

        TitleText.Text = category switch
        {
            "production" => "生产交付",
            "service" => "售后",
            _ => "业务"
        };
        SubtitleText.Text = category switch
        {
            "production" => "生产计划、派任务单与发货管理",
            "service" => "售后服务、维修记录、返件与产品流转",
            _ => "合同、合同产品、回款与发票"
        };

        Tiles.ItemsSource = modules;
        Tiles.Visibility = modules.Count == 0 ? Visibility.Collapsed : Visibility.Visible;
        EmptyText.Visibility = modules.Count == 0 ? Visibility.Visible : Visibility.Collapsed;
    }

    private void Tiles_ItemClick(object sender, ItemClickEventArgs e)
    {
        if (e.ClickedItem is not ModuleDefinition module) return;
        NavigationService.GoTo(typeof(ModuleListPage), module.Key);
    }
}

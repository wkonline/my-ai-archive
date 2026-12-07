using ConoAftersales.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;

namespace ConoAftersales.Views;

public sealed partial class ShellPage : Page
{
    public ShellPage()
    {
        InitializeComponent();
        Loaded += ShellPage_Loaded;
        Unloaded += ShellPage_Unloaded;
    }

    private void ShellPage_Loaded(object sender, RoutedEventArgs e)
    {
        NavigationService.Content = ContentFrame;
        if (!TokenStore.HasSession)
        {
            NavigationService.GoToLogin();
            return;
        }

        ApiClient.Shared.SessionExpired += OnSessionExpired;
        Nav.SelectedItem = Nav.MenuItems[0];
        Navigate("business");
    }

    private void ShellPage_Unloaded(object sender, RoutedEventArgs e)
    {
        ApiClient.Shared.SessionExpired -= OnSessionExpired;
        if (ReferenceEquals(NavigationService.Content, ContentFrame))
        {
            NavigationService.Content = null;
        }
    }

    private void OnSessionExpired()
    {
        DispatcherQueue.TryEnqueue(() => NavigationService.GoToLogin());
    }

    private void Nav_SelectionChanged(NavigationView sender, NavigationViewSelectionChangedEventArgs args)
    {
        if (args.SelectedItemContainer?.Tag is string tag) Navigate(tag);
    }

    private void Navigate(string tag)
    {
        switch (tag)
        {
            case "production":
                ContentFrame.Navigate(typeof(HubPage), "production");
                break;
            case "service":
                ContentFrame.Navigate(typeof(HubPage), "service");
                break;
            case "stats":
                ContentFrame.Navigate(typeof(StatisticsPage));
                break;
            case "profile":
                ContentFrame.Navigate(typeof(ProfilePage));
                break;
            default:
                ContentFrame.Navigate(typeof(HubPage), "business");
                break;
        }
    }
}

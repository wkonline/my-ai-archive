using Microsoft.UI.Xaml.Controls;

namespace ConoAftersales.Services;

public static class NavigationService
{
    public static Frame? Root { get; set; }
    public static Frame? Content { get; set; }

    public static void GoToLogin()
    {
        TokenStore.Clear();
        Content = null;
        Root?.Navigate(typeof(Views.LoginPage));
    }

    public static void GoToShell() => Root?.Navigate(typeof(Views.ShellPage));

    public static void GoTo(Type page, object? parameter = null) => Content?.Navigate(page, parameter);

    public static void GoBack()
    {
        if (Content?.CanGoBack == true) Content.GoBack();
    }
}

using System.Globalization;
using System.Text.Json;
using ConoAftersales.Models;
using ConoAftersales.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;

namespace ConoAftersales.Views;

public sealed partial class StatisticsPage : Page
{
    private static readonly string[] Palette = { "#0B6BCB", "#2E9E5B", "#E08A1E", "#7A5AF8", "#D64550", "#0E9AA7" };

    public StatisticsPage()
    {
        InitializeComponent();
        Loaded += StatisticsPage_Loaded;
    }

    private async void StatisticsPage_Loaded(object sender, RoutedEventArgs e) => await LoadAsync();

    private async Task LoadAsync()
    {
        try
        {
            var home = await ApiClient.Shared.GetJsonAsync("home/");
            var metrics = new List<MetricItem>();
            if (home.TryGetProperty("metrics", out var metricsElement) && metricsElement.ValueKind == JsonValueKind.Object)
            {
                metrics.Add(new MetricItem
                {
                    Title = "本年度合同额",
                    Value = "¥" + Compact(GetDouble(metricsElement, "year_contract_amount")),
                    Color = MakeBrush(Palette[0])
                });
                metrics.Add(new MetricItem
                {
                    Title = "本季度回款金额",
                    Value = "¥" + Compact(GetDouble(metricsElement, "quarter_collection_amount")),
                    Color = MakeBrush(Palette[1])
                });
                metrics.Add(new MetricItem
                {
                    Title = "本月发货件数",
                    Value = $"{GetInt(metricsElement, "month_delivery_qty")} 件",
                    Color = MakeBrush(Palette[2])
                });
            }
            Metrics.ItemsSource = metrics;

            if (home.TryGetProperty("year", out var yearValue)) SubtitleText.Text = $"{yearValue} 年度经营概况";

            if (home.TryGetProperty("charts", out var charts) && charts.ValueKind == JsonValueKind.Object)
            {
                BuildBars(YearBars, GetStringArray(charts, "year_labels"), GetDoubleArray(charts, "year_values"), Palette[0]);
                BuildBars(CustomerBars, GetStringArray(charts, "pie_labels"), GetDoubleArray(charts, "pie_values"), Palette[1]);
            }

            var salerCharts = await ApiClient.Shared.GetJsonAsync("contract/charts/");
            if (salerCharts.TryGetProperty("salesman", out var salesman) && salesman.ValueKind == JsonValueKind.Array)
            {
                var labels = new List<string>();
                var values = new List<double>();
                foreach (var item in salesman.EnumerateArray())
                {
                    labels.Add(item.TryGetProperty("name", out var name) ? name.GetString() ?? "" : "");
                    values.Add(item.TryGetProperty("value", out var value) && value.TryGetDouble(out var number) ? number : 0);
                }
                BuildBars(SalerBars, labels, values, Palette[3]);
            }
        }
        catch (Exception ex)
        {
            StatusBar.Severity = InfoBarSeverity.Error;
            StatusBar.Message = ex.Message;
            StatusBar.IsOpen = true;
        }
    }

    private static void BuildBars(StackPanel panel, IReadOnlyList<string> labels, IReadOnlyList<double> values, string color)
    {
        panel.Children.Clear();
        if (labels.Count == 0 || values.Count == 0)
        {
            panel.Children.Add(new TextBlock
            {
                Text = "暂无可用的数据。",
                Foreground = new SolidColorBrush(Microsoft.UI.Colors.Gray)
            });
            return;
        }

        var max = Math.Max(values.Max(), 1);
        for (var i = 0; i < labels.Count; i++)
        {
            var value = i < values.Count ? values[i] : 0;
            var row = new Grid { ColumnSpacing = 10 };
            row.ColumnDefinitions.Add(new Microsoft.UI.Xaml.Controls.ColumnDefinition { Width = new GridLength(110) });
            row.ColumnDefinitions.Add(new Microsoft.UI.Xaml.Controls.ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
            row.ColumnDefinitions.Add(new Microsoft.UI.Xaml.Controls.ColumnDefinition { Width = new GridLength(110) });

            row.Children.Add(new TextBlock
            {
                Text = labels[i],
                VerticalAlignment = VerticalAlignment.Center,
                TextTrimming = TextTrimming.CharacterEllipsis
            });

            var bar = new ProgressBar
            {
                Value = value,
                Maximum = max,
                Foreground = MakeBrush(color),
                VerticalAlignment = VerticalAlignment.Center
            };
            Grid.SetColumn(bar, 1);
            row.Children.Add(bar);

            var text = new TextBlock
            {
                Text = "¥" + Compact(value),
                VerticalAlignment = VerticalAlignment.Center,
                HorizontalAlignment = HorizontalAlignment.Right,
                Foreground = new SolidColorBrush(Microsoft.UI.Colors.Gray)
            };
            Grid.SetColumn(text, 2);
            row.Children.Add(text);

            panel.Children.Add(row);
        }
    }

    private static double GetDouble(JsonElement element, string key) =>
        element.TryGetProperty(key, out var value) && value.TryGetDouble(out var result) ? result : 0;

    private static int GetInt(JsonElement element, string key) =>
        element.TryGetProperty(key, out var value) && value.TryGetInt32(out var result) ? result : 0;

    private static List<string> GetStringArray(JsonElement element, string key)
    {
        var list = new List<string>();
        if (element.TryGetProperty(key, out var array) && array.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in array.EnumerateArray()) list.Add(item.GetString() ?? "");
        }
        return list;
    }

    private static List<double> GetDoubleArray(JsonElement element, string key)
    {
        var list = new List<double>();
        if (element.TryGetProperty(key, out var array) && array.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in array.EnumerateArray()) list.Add(item.TryGetDouble(out var value) ? value : 0);
        }
        return list;
    }

    private static Brush MakeBrush(string hex)
    {
        var value = hex.TrimStart('#');
        var red = Convert.ToByte(value[..2], 16);
        var green = Convert.ToByte(value.Substring(2, 2), 16);
        var blue = Convert.ToByte(value.Substring(4, 2), 16);
        return new SolidColorBrush(Microsoft.UI.ColorHelper.FromArgb(255, red, green, blue));
    }

    private static string Compact(double value)
    {
        if (Math.Abs(value) >= 10000) return $"{value / 10000:0.#}万";
        return value.ToString("0.##", CultureInfo.InvariantCulture);
    }
}

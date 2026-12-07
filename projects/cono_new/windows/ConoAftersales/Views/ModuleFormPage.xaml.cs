using ConoAftersales.Models;
using ConoAftersales.Modules;
using ConoAftersales.Services;
using Microsoft.UI.Text;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Navigation;

namespace ConoAftersales.Views;

public sealed partial class ModuleFormPage : Page
{
    private sealed class FieldEntry
    {
        public FieldDefinition Field { get; init; } = new();
        public Control Control { get; init; } = new TextBox();
        public List<OptionItem> Options { get; init; } = new();
    }

    private readonly List<FieldEntry> _entries = new();
    private ModuleDefinition? _module;
    private string? _recordId;
    private AdminRecord? _record;

    public ModuleFormPage()
    {
        InitializeComponent();
    }

    protected override async void OnNavigatedTo(NavigationEventArgs e)
    {
        base.OnNavigatedTo(e);
        if (e.Parameter is not FormArgs args) return;
        _module = ModuleCatalog.ByKey(args.ModuleKey);
        _recordId = args.RecordId;
        _record = args.Record;
        if (_module is null) return;

        TitleText.Text = _recordId is null ? $"新增{_module.Title}" : $"编辑{_module.Title}";
        await BuildAsync();
    }

    private async Task BuildAsync()
    {
        if (_module?.Endpoint is null) return;
        Loading.IsActive = true;
        try
        {
            if (_recordId is not null && _record is null)
            {
                var element = await ApiClient.Shared.GetJsonAsync($"{_module.Endpoint}{_recordId}/");
                _record = AdminRecord.FromJson(element);
            }

            FormPanel.Children.Clear();
            _entries.Clear();

            foreach (var field in _module.Fields)
            {
                var entry = await CreateEntryAsync(field);
                _entries.Add(entry);
                FormPanel.Children.Add(new TextBlock
                {
                    Text = field.Required ? $"{field.Label} *" : field.Label,
                    FontWeight = FontWeights.SemiBold
                });
                FormPanel.Children.Add(entry.Control);
            }

            if (_entries.Count == 0)
            {
                FormPanel.Children.Add(new TextBlock
                {
                    Text = "该模块没有可编辑字段。",
                    Foreground = new SolidColorBrush(Microsoft.UI.Colors.Gray)
                });
            }
        }
        catch (Exception ex)
        {
            ShowError(ex.Message);
        }
        finally
        {
            Loading.IsActive = false;
        }
    }

    private async Task<FieldEntry> CreateEntryAsync(FieldDefinition field)
    {
        var options = field.OptionSource == OptionSource.None
            ? field.Options
            : await ApiClient.Shared.GetOptionsAsync(field.OptionSource);
        var record = _record;

        Control control;
        switch (field.Kind)
        {
            case FieldKind.Password:
            {
                var box = new PasswordBox { PlaceholderText = field.Placeholder ?? "" };
                if (record is not null) box.Password = record.String(field.Key);
                control = box;
                break;
            }
            case FieldKind.Multiline:
            {
                var box = new TextBox
                {
                    PlaceholderText = field.Placeholder ?? "",
                    AcceptsReturn = true,
                    TextWrapping = TextWrapping.Wrap,
                    Height = 110
                };
                if (record is not null) box.Text = record.String(field.Key);
                control = box;
                break;
            }
            case FieldKind.Number:
            {
                var box = new TextBox { PlaceholderText = field.Placeholder ?? "" };
                if (record is not null) box.Text = record.String(field.Key);
                control = box;
                break;
            }
            case FieldKind.Date:
            {
                var picker = new CalendarDatePicker();
                if (record is not null && DateTimeOffset.TryParse(record.String(field.Key), out var date))
                {
                    picker.Date = date;
                }
                else if (_recordId is null)
                {
                    picker.Date = DateTimeOffset.Now;
                }
                control = picker;
                break;
            }
            case FieldKind.Toggle:
            {
                var toggle = new ToggleSwitch { OnContent = "是", OffContent = "否" };
                if (record is not null) toggle.IsOn = record.Bool(field.Key);
                control = toggle;
                break;
            }
            case FieldKind.Picker:
            {
                var combo = new ComboBox
                {
                    ItemsSource = options,
                    DisplayMemberPath = "Label",
                    HorizontalAlignment = HorizontalAlignment.Stretch
                };
                if (record is not null)
                {
                    var current = field.OptionSource == OptionSource.Roles
                        ? record.String(field.Key)
                        : record.Int(field.Key).ToString();
                    combo.SelectedItem = options.FirstOrDefault(option => option.Id == current);
                }
                if (combo.SelectedItem is null && field.Required && options.Count > 0)
                {
                    combo.SelectedIndex = 0;
                }
                control = combo;
                break;
            }
            default:
            {
                var box = new TextBox { PlaceholderText = field.Placeholder ?? "" };
                if (record is not null) box.Text = record.String(field.Key);
                control = box;
                break;
            }
        }

        control.IsEnabled = !(field.ReadOnlyOnEdit && _recordId is not null);
        return new FieldEntry { Field = field, Control = control, Options = options };
    }

    private async void Save_Click(object sender, RoutedEventArgs e)
    {
        if (_module?.Endpoint is null) return;
        ErrorBar.IsOpen = false;

        var payload = new Dictionary<string, object?>();
        foreach (var entry in _entries)
        {
            var field = entry.Field;
            switch (field.Kind)
            {
                case FieldKind.Password:
                {
                    var value = ((PasswordBox)entry.Control).Password;
                    if (_recordId is null || !string.IsNullOrEmpty(value)) payload[field.Key] = value;
                    break;
                }
                case FieldKind.Multiline:
                case FieldKind.Text:
                {
                    var value = ((TextBox)entry.Control).Text.Trim();
                    if (field.Required && string.IsNullOrEmpty(value))
                    {
                        ShowError($"请填写{field.Label}。");
                        return;
                    }
                    payload[field.Key] = value;
                    break;
                }
                case FieldKind.Number:
                {
                    var text = ((TextBox)entry.Control).Text.Trim();
                    if (string.IsNullOrEmpty(text)) break;
                    if (!int.TryParse(text, out var number))
                    {
                        ShowError($"{field.Label}需要填写数字。");
                        return;
                    }
                    payload[field.Key] = number;
                    break;
                }
                case FieldKind.Date:
                {
                    var date = ((CalendarDatePicker)entry.Control).Date;
                    if (date is null)
                    {
                        if (field.Required)
                        {
                            ShowError($"请选择{field.Label}。");
                            return;
                        }
                        break;
                    }
                    payload[field.Key] = date.Value.ToString("yyyy-MM-dd");
                    break;
                }
                case FieldKind.Toggle:
                    payload[field.Key] = ((ToggleSwitch)entry.Control).IsOn;
                    break;
                case FieldKind.Picker:
                {
                    if (((ComboBox)entry.Control).SelectedItem is not OptionItem option)
                    {
                        if (field.Required)
                        {
                            ShowError($"请选择{field.Label}。");
                            return;
                        }
                        break;
                    }
                    if (field.OptionSource == OptionSource.Roles || !int.TryParse(option.Id, out var id))
                    {
                        payload[field.Key] = option.Id;
                    }
                    else
                    {
                        payload[field.Key] = id;
                    }
                    break;
                }
            }
        }

        Loading.IsActive = true;
        SaveButton.IsEnabled = false;
        try
        {
            if (_recordId is null)
            {
                await ApiClient.Shared.PostJsonAsync(_module.Endpoint, payload);
            }
            else
            {
                await ApiClient.Shared.PutJsonAsync($"{_module.Endpoint}{_recordId}/", payload);
            }
            NavigationService.GoBack();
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

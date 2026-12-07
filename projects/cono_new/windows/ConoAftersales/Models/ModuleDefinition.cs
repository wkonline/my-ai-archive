namespace ConoAftersales.Models;

public enum FieldKind
{
    Text,
    Password,
    Multiline,
    Number,
    Date,
    Toggle,
    Picker
}

public enum OptionSource
{
    None,
    Users,
    Departments,
    Roles,
    Categories,
    Warehouses
}

public sealed class OptionItem
{
    public string Id { get; init; } = "";
    public string Label { get; init; } = "";
}

public sealed class FieldDefinition
{
    public string Key { get; init; } = "";
    public string Label { get; init; } = "";
    public FieldKind Kind { get; init; } = FieldKind.Text;
    public bool Required { get; init; }
    public string? Placeholder { get; init; }
    public OptionSource OptionSource { get; init; } = OptionSource.None;
    public List<OptionItem> Options { get; init; } = new();
    public bool ReadOnlyOnEdit { get; init; }
}

public sealed class ColumnDefinition
{
    public string Key { get; init; } = "";
    public string Title { get; init; } = "";
}

public sealed class ModuleDefinition
{
    public string Key { get; init; } = "";
    public string Title { get; init; } = "";
    public string Glyph { get; init; } = "\uE8A5";
    public string Category { get; init; } = "";
    public string? Endpoint { get; init; }
    public string SearchKey { get; init; } = "search";
    public List<ColumnDefinition> Columns { get; init; } = new();
    public List<FieldDefinition> Fields { get; init; } = new();
    public string[] PermissionCodes { get; init; } = Array.Empty<string>();
    public bool CanCreate { get; init; }
    public bool CanEdit { get; init; }
    public bool CanDelete { get; init; }

    public bool IsReadOnly => !CanCreate && !CanEdit && !CanDelete;

    public bool IsVisible(UserInfo user) =>
        user.IsAdmin || PermissionCodes.Length == 0 || PermissionCodes.Any(user.Can);
}

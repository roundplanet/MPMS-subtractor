# Creates the shortcut "MPMS Subtractor" on the desktop and in the start menu.
# The shortcut starts the program without a console window. It gets the same application id
# as the window (see gui_test.py), so that both share one symbol in the taskbar.
$ErrorActionPreference = "Stop"

$appId  = "JulianKaiser.MPMSSubtractor"
$root   = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $python)) {
    throw "The Python environment is missing. Please follow the installation steps in README.md."
}

# WScript.Shell cannot set the application id, this needs the property store of Windows
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;

public static class ShortcutAppId
{
    [StructLayout(LayoutKind.Sequential, Pack = 4)]
    struct PropertyKey { public Guid Format; public int Id; }

    [StructLayout(LayoutKind.Sequential)]
    struct PropVariant { public ushort Type; ushort r1, r2, r3; public IntPtr Value; IntPtr r4; }

    [ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IPropertyStore
    {
        void GetCount(out uint count);
        void GetAt(uint index, out PropertyKey key);
        void GetValue(ref PropertyKey key, out PropVariant value);
        void SetValue(ref PropertyKey key, ref PropVariant value);
        void Commit();
    }

    [DllImport("shell32.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
    static extern void SHGetPropertyStoreFromParsingName(string path, IntPtr context, int flags, ref Guid iid,
        [MarshalAs(UnmanagedType.Interface)] out IPropertyStore store);

    static IPropertyStore Open(string path, int flags)
    {
        Guid iid = typeof(IPropertyStore).GUID;
        IPropertyStore store;
        SHGetPropertyStoreFromParsingName(path, IntPtr.Zero, flags, ref iid, out store);
        return store;
    }

    // System.AppUserModel.ID
    static PropertyKey Key()
    {
        PropertyKey key = new PropertyKey();
        key.Format = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3");
        key.Id = 5;
        return key;
    }

    public static void Set(string path, string appId)
    {
        IPropertyStore store = Open(path, 2); // read and write
        PropertyKey key = Key();
        PropVariant value = new PropVariant();
        value.Type = 31; // unicode string
        value.Value = Marshal.StringToCoTaskMemUni(appId);
        store.SetValue(ref key, ref value);
        store.Commit();
        Marshal.FreeCoTaskMem(value.Value);
        Marshal.ReleaseComObject(store);
    }

    public static string Get(string path)
    {
        IPropertyStore store = Open(path, 0);
        PropertyKey key = Key();
        PropVariant value;
        store.GetValue(ref key, out value);
        Marshal.ReleaseComObject(store);
        return value.Type == 31 ? Marshal.PtrToStringUni(value.Value) : null;
    }
}
"@

$shell = New-Object -ComObject WScript.Shell
foreach ($folder in "Desktop", "Programs") {
    $path = Join-Path ([Environment]::GetFolderPath($folder)) "MPMS Subtractor.lnk"
    $link = $shell.CreateShortcut($path)
    $link.TargetPath = $python
    $link.Arguments = '"{0}"' -f (Join-Path $root "gui_test.py")
    $link.WorkingDirectory = $root
    $link.IconLocation = Join-Path $root "src\gui\ui_files\app_icon.ico"
    $link.Description = "Background subtraction for MPMS measurements"
    $link.Save()
    [ShortcutAppId]::Set($path, $appId)
    if ([ShortcutAppId]::Get($path) -ne $appId) { throw "The application id could not be set for $path" }
    Write-Host "Created $path"
}

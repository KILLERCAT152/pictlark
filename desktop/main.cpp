// GPL-3.0-only with the Microsoft WebView2 SDK Linking Exception in ../EXCEPTION.
// Windows launcher and local-only native WebView2 host. No separate browser install.
#define NOMINMAX
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>
#include <commdlg.h>
#include <dwmapi.h>
#include <wrl.h>
#include <WebView2.h>
#include <filesystem>
#include <string>
#include <vector>
#include <cwctype>
#include <algorithm>

using namespace Microsoft::WRL;
namespace fs = std::filesystem;
using std::wstring;
static HWND win{};
static ComPtr<ICoreWebView2Controller> controller;
static ComPtr<ICoreWebView2> view;
static wstring origin;

void warn(const wchar_t *s) {
    MessageBoxW(win, s, L"PictLark", MB_OK | MB_ICONERROR);
}
void browser() {
    ShellExecuteW(nullptr, L"open", origin.c_str(), nullptr, nullptr, SW_SHOWNORMAL);
    if (win) PostMessageW(win, WM_CLOSE, 0, 0);
}

void resize() {
    if (!controller || !win) return;
    RECT bounds{};
    GetClientRect(win, &bounds);
    controller->put_Bounds(bounds);
}

LRESULT CALLBACK wndProc(HWND h, UINT msg, WPARAM w, LPARAM l) {
    switch(msg) {
        case WM_SIZE:
            resize();
            return 0;
        case WM_GETMINMAXINFO:
            reinterpret_cast<MINMAXINFO*>(l)->ptMinTrackSize = {740,535};
            return 0;
        case WM_DPICHANGED: {
            const RECT *r = reinterpret_cast<const RECT*>(l);
            SetWindowPos(h,nullptr,r->left,r->top,r->right-r->left,r->bottom-r->top,SWP_NOACTIVATE|SWP_NOZORDER);
            return 0;
        }
        case WM_SETFOCUS:
            if (controller) controller->MoveFocus(COREWEBVIEW2_MOVE_FOCUS_REASON_PROGRAMMATIC);
            return 0;
        case WM_DESTROY:
            if (controller) controller->Close();
            view.Reset();
            controller.Reset();
            win=nullptr;
            PostQuitMessage(0);
            return 0;
        default:
            return DefWindowProcW(h,msg,w,l);
    }
}

HRESULT onController(HRESULT hr, ICoreWebView2Controller *created) {
    if (FAILED(hr) || !created) { browser(); return S_OK; }
    controller = created;
    controller->get_CoreWebView2(&view);
    if (!view) { browser(); return S_OK; }
    ComPtr<ICoreWebView2Controller2> theme;
    if (SUCCEEDED(controller.As(&theme))) theme->put_DefaultBackgroundColor({255, 19, 21, 22});
    ComPtr<ICoreWebView2Settings> settings;
    view->get_Settings(&settings);
    if (settings) {
        settings->put_AreHostObjectsAllowed(FALSE);
        settings->put_IsWebMessageEnabled(FALSE);
        settings->put_IsStatusBarEnabled(FALSE);
        settings->put_AreDevToolsEnabled(FALSE);
    }
    EventRegistrationToken token{};
    view->add_NavigationStarting(Callback<ICoreWebView2NavigationStartingEventHandler>(
        [](ICoreWebView2*,ICoreWebView2NavigationStartingEventArgs *args)->HRESULT {
            LPWSTR raw=nullptr;
            args->get_Uri(&raw);
            wstring uri(raw?raw:L"");
            CoTaskMemFree(raw);
            if (uri != origin && uri.rfind(origin + L"/",0) != 0) args->put_Cancel(TRUE);
            return S_OK;
        }).Get(), &token);
    view->add_NewWindowRequested(Callback<ICoreWebView2NewWindowRequestedEventHandler>(
        [](ICoreWebView2*,ICoreWebView2NewWindowRequestedEventArgs *args)->HRESULT {
            args->put_Handled(TRUE);
            return S_OK;
        }).Get(), &token);
    ComPtr<ICoreWebView2_4> downloads;
    if (SUCCEEDED(view.As(&downloads))) {
        downloads->add_DownloadStarting(Callback<ICoreWebView2DownloadStartingEventHandler>(
            [](ICoreWebView2*,ICoreWebView2DownloadStartingEventArgs *args)->HRESULT {
                LPWSTR raw=nullptr;
                args->get_ResultFilePath(&raw);
                wstring file=raw ? fs::path(raw).filename().wstring() : L"PictLark.png";
                CoTaskMemFree(raw);
                wchar_t path[4096]={};
                wcscpy_s(path,file.c_str());
                OPENFILENAMEW dialog{sizeof(dialog)};
                dialog.hwndOwner=win;
                dialog.lpstrFile=path;
                dialog.nMaxFile=4096;
                dialog.lpstrFilter=L"PNG\0*.png\0\0";
                dialog.lpstrDefExt=L"png";
                dialog.Flags=OFN_NOCHANGEDIR|OFN_OVERWRITEPROMPT|OFN_PATHMUSTEXIST;
                args->put_Handled(TRUE);
                if (GetSaveFileNameW(&dialog)) args->put_ResultFilePath(path);
                else args->put_Cancel(TRUE);
                return S_OK;
            }).Get(),&token);
    }
    resize();
    view->Navigate((origin+L"/").c_str());
    return S_OK;
}

int host(HINSTANCE h, const wchar_t *url, const wchar_t *profile) {
    origin = url;
    const wstring prefix=L"http://127.0.0.1:";
    if (origin.rfind(prefix,0) != 0) return 2;
    auto port=origin.substr(prefix.size());
    if (port.empty() || port.size()>5 || port.find_first_not_of(L"0123456789") != wstring::npos ||
        std::stoi(port)<1 || std::stoi(port)>65535) return 2;
    SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);
    WNDCLASSW wc{};
    wc.lpfnWndProc=wndProc;
    wc.hInstance=h;
    wc.lpszClassName=L"PictLarkStudio";
    wc.hIcon=LoadIconW(h,MAKEINTRESOURCEW(101));
    wc.hCursor=LoadCursorW(nullptr,IDC_ARROW);
    wc.hbrBackground=CreateSolidBrush(RGB(19,21,22));
    RegisterClassW(&wc);
    POINT cursor{};
    GetCursorPos(&cursor);
    MONITORINFO mi{sizeof(mi)};
    GetMonitorInfoW(MonitorFromPoint(cursor,MONITOR_DEFAULTTOPRIMARY),&mi);
    auto r=mi.rcWork;
    const int scale=GetDpiForSystem();
    const int width=std::min<int>(r.right-r.left,MulDiv(1470,scale,96));
    const int height=std::min<int>(r.bottom-r.top,MulDiv(960,scale,96));
    win=CreateWindowExW(0,wc.lpszClassName,L"PictLark",WS_OVERLAPPEDWINDOW,
           (r.right+r.left-width)/2,(r.bottom+r.top-height)/2,width,height,nullptr,nullptr,h,nullptr);
    if (!win) { browser(); return 2; }
    BOOL dark=TRUE;
    DwmSetWindowAttribute(win,20,&dark,sizeof(dark));
    ShowWindow(win,SW_SHOW);
    UpdateWindow(win);
    SetEnvironmentVariableW(L"WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS",
           L"--disable-background-networking --disable-component-update --disable-sync --no-first-run --disable-features=Translate");
    HRESULT hr=CreateCoreWebView2EnvironmentWithOptions(nullptr,profile,nullptr,
        Callback<ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler>(
        [](HRESULT result, ICoreWebView2Environment *env)->HRESULT{
            if (FAILED(result) || !env || FAILED(env->CreateCoreWebView2Controller(win,
                 Callback<ICoreWebView2CreateCoreWebView2ControllerCompletedHandler>(onController).Get()))) browser();
            return S_OK;
        }).Get());
    if (FAILED(hr)) browser();
    MSG msg{};
    while(GetMessageW(&msg,nullptr,0,0)>0) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    CoUninitialize();
    return 0;
}

int WINAPI wWinMain(HINSTANCE h, HINSTANCE, PWSTR, int) {
    SetDefaultDllDirectories(LOAD_LIBRARY_SEARCH_SYSTEM32 | LOAD_LIBRARY_SEARCH_APPLICATION_DIR);
    int count=0;
    LPWSTR *a=CommandLineToArgvW(GetCommandLineW(),&count);
    if (!a) return 1;
    if (count==4 && wstring(a[1])==L"--window") {
        const wstring url(a[2]), profile(a[3]);
        LocalFree(a);
        return host(h,url.c_str(),profile.c_str());
    }
    bool web=count>1 && wstring(a[1])==L"--web";
    LocalFree(a);
    std::vector<wchar_t> buf(32768);
    GetModuleFileNameW(nullptr,buf.data(),static_cast<DWORD>(buf.size()));
    auto root=fs::path(buf.data()).parent_path();
    auto py=root/L"02-Runtime"/L"python"/L"pythonw.exe";
    auto main=root/L"01-Source"/L"main.py";
    if (!fs::is_regular_file(py) || !fs::is_regular_file(main)) {
        warn(L"Please extract the complete PictLark ZIP first.\n请先完整解压 PictLark 文件夹。");
        return 1;
    }
    wstring command=L"\""+py.wstring()+L"\" -I -B -X utf8 \""+main.wstring()+L"\""+(web?L"":L" --desktop");
    STARTUPINFOW si{sizeof(si)};
    PROCESS_INFORMATION pi{};
    if (!CreateProcessW(py.c_str(),command.data(),nullptr,nullptr,FALSE,CREATE_NO_WINDOW,nullptr,
                        root.c_str(),&si,&pi)) {
        warn(L"Could not start the local service.\n本机服务启动失败。");
        return 1;
    }
    CloseHandle(pi.hProcess);
    CloseHandle(pi.hThread);
    return 0;
}

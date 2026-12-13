#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wchar.h>

#define PATH_LIMIT 32768

static wchar_t directory[PATH_LIMIT];
static wchar_t python[PATH_LIMIT];
static wchar_t command[PATH_LIMIT];

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR args, int show)
{
    (void)instance;
    (void)previous;
    (void)args;
    (void)show;
    DWORD length = GetModuleFileNameW(NULL, directory, PATH_LIMIT);
    wchar_t *slash = length && length < PATH_LIMIT ? wcsrchr(directory, L'\\') : NULL;
    if (slash != NULL) {
        *slash = L'\0';
        int exe_length = swprintf(python, PATH_LIMIT, L"%ls\\runtime\\pythonw.exe", directory);
        int cmd_length = swprintf(command, PATH_LIMIT,
                                  L"\"%ls\" -I -B \"%ls\\launch.py\"", python, directory);
        if (exe_length > 0 && exe_length < PATH_LIMIT && cmd_length > 0 && cmd_length < PATH_LIMIT) {
            STARTUPINFOW start = {0};
            PROCESS_INFORMATION process = {0};
            start.cb = sizeof(start);
            if (CreateProcessW(python, command, NULL, NULL, FALSE, 0, NULL,
                               directory, &start, &process)) {
                CloseHandle(process.hThread);
                CloseHandle(process.hProcess);
                return 0;
            }
        }
    }
    MessageBoxW(NULL, L"PlanCheck konnte nicht gestartet werden. Entpacke das ZIP vollstaendig "
                L"und starte PlanCheck.exe aus dem entpackten Ordner.",
                L"PlanCheck 0.14.1", MB_OK | MB_ICONERROR);
    return 1;
}

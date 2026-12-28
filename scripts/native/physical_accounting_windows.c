/* Private, single-threaded Windows Job Object primitive. No runtime admission. */
#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0A00
#endif
#include "physical_accounting_windows.h"

#include <limits.h>
#include <stdlib.h>
#include <string.h>

#if !defined(_M_X64) && !defined(__x86_64__)
#error This primitive requires the native Windows x64 ABI.
#endif
_Static_assert(sizeof(HANDLE) == 8 && sizeof(SIZE_T) == 8, "x64 handles");
_Static_assert(sizeof(DWORD) == 4 && sizeof(BOOL) == 4, "Win32 scalars");
_Static_assert(sizeof(JOBOBJECT_BASIC_ACCOUNTING_INFORMATION) == 48, "accounting ABI");
_Static_assert(sizeof(JOBOBJECT_BASIC_LIMIT_INFORMATION) == 64, "limits ABI");
_Static_assert(sizeof(JOBOBJECT_EXTENDED_LIMIT_INFORMATION) == 144, "extended ABI");
_Static_assert(sizeof(STARTUPINFOW) == 104, "startup ABI");
_Static_assert(sizeof(STARTUPINFOEXW) == 112, "extended startup ABI");
_Static_assert(sizeof(PROCESS_INFORMATION) == 24, "process ABI");
_Static_assert(offsetof(JOBOBJECT_BASIC_ACCOUNTING_INFORMATION, TotalUserTime) == 0 &&
    offsetof(JOBOBJECT_BASIC_ACCOUNTING_INFORMATION, TotalKernelTime) == 8 &&
    offsetof(JOBOBJECT_BASIC_ACCOUNTING_INFORMATION, TotalProcesses) == 36 &&
    offsetof(JOBOBJECT_BASIC_ACCOUNTING_INFORMATION, ActiveProcesses) == 40 &&
    offsetof(JOBOBJECT_BASIC_ACCOUNTING_INFORMATION, TotalTerminatedProcesses) == 44,
    "accounting offsets");
_Static_assert(offsetof(JOBOBJECT_BASIC_LIMIT_INFORMATION, LimitFlags) == 16 &&
    offsetof(JOBOBJECT_BASIC_LIMIT_INFORMATION, ActiveProcessLimit) == 40 &&
    offsetof(STARTUPINFOW, hStdInput) == 80 &&
    offsetof(STARTUPINFOEXW, lpAttributeList) == 104, "launch offsets");

enum { PA_MAX_PROCESSES = 32, PA_MAX_ATTR = 65536, PA_MAX_CHARS = 32767 };
#define PA_LIMIT_FLAGS (JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | JOB_OBJECT_LIMIT_ACTIVE_PROCESS)
#define PA_STOP_CODE ((UINT)0xE0000001u)

enum phase { FRESH, SUSPENDED, RUNNING, STOPPED, FAILED };
struct pa_win_job {
    HANDLE object;
    PROCESS_INFORMATION process;
    enum phase phase;
    int have_counter;
    struct pa_win_counter last;
};

int pa_win_convert(int64_t user, int64_t kernel, int64_t *cpu_ns)
{
    int64_t sum;
    if (!cpu_ns || user < 0 || kernel < 0)
        return PA_WIN_INVALID;
    if (user > INT64_MAX - kernel)
        return PA_WIN_OVERFLOW;
    sum = user + kernel;
    if (sum > INT64_MAX / 100)
        return PA_WIN_OVERFLOW;
    *cpu_ns = sum * 100;
    return PA_WIN_OK;
}

int pa_win_order(const struct pa_win_counter *a, const struct pa_win_counter *b)
{
    int64_t x, y;
    int status;
    if (!a || !b || a->active > PA_MAX_PROCESSES || b->active > PA_MAX_PROCESSES ||
        a->active > a->total || b->active > b->total ||
        a->limit_terminated > a->total || b->limit_terminated > b->total)
        return PA_WIN_INVALID;
    status = pa_win_convert(a->user_ticks, a->kernel_ticks, &x);
    if (status != PA_WIN_OK) return status;
    status = pa_win_convert(b->user_ticks, b->kernel_ticks, &y);
    if (status != PA_WIN_OK) return status;
    if (x != a->cpu_ns || y != b->cpu_ns) return PA_WIN_INVALID;
    if (b->user_ticks < a->user_ticks || b->kernel_ticks < a->kernel_ticks ||
        b->total < a->total || b->limit_terminated < a->limit_terminated)
        return PA_WIN_DECREASE;
    return PA_WIN_OK;
}

/* Failure is sticky. Keep the job and process handles for diagnosis/drain.
 * Terminate the exact process too if creation succeeded but membership is unknown.
 */
static int fail(pa_win_job *job, int status)
{
    if (job) {
        job->phase = FAILED;
        if (job->object) (void)TerminateJobObject(job->object, PA_STOP_CODE);
        if (job->process.hProcess &&
            WaitForSingleObject(job->process.hProcess, 0) == WAIT_TIMEOUT)
            (void)TerminateProcess(job->process.hProcess, PA_STOP_CODE);
    }
    return status;
}

static int limits(HANDLE object)
{
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION info;
    DWORD returned = 0;
    memset(&info, 0, sizeof(info));
    if (!object || !QueryInformationJobObject(object, JobObjectExtendedLimitInformation,
            &info, (DWORD)sizeof(info), &returned) || returned != sizeof(info))
        return PA_WIN_OS;
    if (info.BasicLimitInformation.LimitFlags != PA_LIMIT_FLAGS ||
        info.BasicLimitInformation.ActiveProcessLimit != PA_MAX_PROCESSES)
        return PA_WIN_IDENTITY;
    return PA_WIN_OK;
}

static int raw_counter(HANDLE object, struct pa_win_counter *out)
{
    JOBOBJECT_BASIC_ACCOUNTING_INFORMATION info;
    struct pa_win_counter c;
    DWORD returned = 0;
    int status;
    memset(&info, 0, sizeof(info));
    if (!object || !QueryInformationJobObject(object, JobObjectBasicAccountingInformation,
            &info, (DWORD)sizeof(info), &returned) || returned != sizeof(info))
        return PA_WIN_OS;
    c.user_ticks = info.TotalUserTime.QuadPart;
    c.kernel_ticks = info.TotalKernelTime.QuadPart;
    c.active = info.ActiveProcesses;
    c.total = info.TotalProcesses;
    c.limit_terminated = info.TotalTerminatedProcesses;
    status = pa_win_convert(c.user_ticks, c.kernel_ticks, &c.cpu_ns);
    if (status != PA_WIN_OK) return status;
    status = pa_win_order(&c, &c);
    if (status == PA_WIN_OK) *out = c;
    return status;
}

int pa_win_create(pa_win_job **out)
{
    pa_win_job *job;
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION info;
    DWORD flags;
    BOOL in_job = FALSE;
    int status;
    if (!out) return PA_WIN_INVALID;
    if (!IsProcessInJob(GetCurrentProcess(), NULL, &in_job)) return PA_WIN_OS;
    /* Unknown ancestor policies cannot be admitted by this primitive. */
    if (in_job) return PA_WIN_IDENTITY;
    job = (pa_win_job *)calloc(1, sizeof(*job));
    if (!job) return PA_WIN_OS;
    job->object = CreateJobObjectW(NULL, NULL);
    if (!job->object || !GetHandleInformation(job->object, &flags) ||
        (flags & HANDLE_FLAG_INHERIT)) goto error;
    memset(&info, 0, sizeof(info));
    info.BasicLimitInformation.LimitFlags = PA_LIMIT_FLAGS;
    info.BasicLimitInformation.ActiveProcessLimit = PA_MAX_PROCESSES;
    if (!SetInformationJobObject(job->object, JobObjectExtendedLimitInformation,
                                 &info, (DWORD)sizeof(info))) goto error;
    status = limits(job->object);
    if (status != PA_WIN_OK) {
        CloseHandle(job->object);
        free(job);
        return status;
    }
    job->phase = FRESH;
    *out = job;
    return PA_WIN_OK;
error:
    if (job->object) CloseHandle(job->object);
    free(job);
    return PA_WIN_OS;
}

static int string_ok(const wchar_t *s, size_t n)
{
    size_t i;
    if (!s || n < 2 || n > PA_MAX_CHARS || s[n - 1] != L'\0') return 0;
    for (i = 0; i + 1 < n; ++i) if (!s[i]) return 0;
    return 1;
}

static int absolute_drive(const wchar_t *s, size_t n)
{
    return n >= 4 && ((s[0] >= L'A' && s[0] <= L'Z') ||
        (s[0] >= L'a' && s[0] <= L'z')) && s[1] == L':' && s[2] == L'\\';
}

static int environment_ok(const wchar_t *s, size_t n)
{
    size_t i = 0;
    if (!s || n < 2 || n > PA_MAX_CHARS || s[n - 1] || s[n - 2]) return 0;
    if (n == 2) return 1;
    while (i < n - 1) {
        size_t start = i;
        int equals = 0;
        while (i < n - 1 && s[i]) {
            if (s[i] == L'=' && i > start) equals = 1;
            ++i;
        }
        if (i == start || !equals || i == n - 1) return 0;
        ++i;
    }
    return i == n - 1;
}

int pa_win_prepare(pa_win_job *job, const wchar_t *application, size_t app_chars,
                   const wchar_t *command, size_t command_chars,
                   const wchar_t *environment, size_t env_chars,
                   const wchar_t *cwd, size_t cwd_chars, const HANDLE pipes[3])
{
    STARTUPINFOEXW si;
    SIZE_T size = 0;
    LPPROC_THREAD_ATTRIBUTE_LIST attrs = NULL;
    HANDLE jobs[1], inherited[3];
    wchar_t *mutable_command = NULL;
    struct pa_win_counter initial;
    BOOL member = FALSE;
    int initialized = 0, status = PA_WIN_OS;
    size_t i;
    if (!job || job->phase != FRESH) return fail(job, PA_WIN_STATE);
    if (!string_ok(application, app_chars) || !absolute_drive(application, app_chars) ||
        !string_ok(command, command_chars) || !environment_ok(environment, env_chars) ||
        !string_ok(cwd, cwd_chars) || !absolute_drive(cwd, cwd_chars) || !pipes)
        return fail(job, PA_WIN_INVALID);
    for (i = 0; i < 3; ++i) {
        DWORD flags;
        if (!pipes[i] || pipes[i] == INVALID_HANDLE_VALUE ||
            GetFileType(pipes[i]) != FILE_TYPE_PIPE ||
            !GetHandleInformation(pipes[i], &flags) || !(flags & HANDLE_FLAG_INHERIT))
            return fail(job, PA_WIN_INVALID);
        inherited[i] = pipes[i];
    }
    status = limits(job->object);
    if (status != PA_WIN_OK) return fail(job, status);
    status = raw_counter(job->object, &initial);
    if (status != PA_WIN_OK) return fail(job, status);
    if (initial.total || initial.active || initial.cpu_ns)
        return fail(job, PA_WIN_IDENTITY);
    status = PA_WIN_OS;
    SetLastError(ERROR_SUCCESS);
    if (InitializeProcThreadAttributeList(NULL, 2, 0, &size) ||
        GetLastError() != ERROR_INSUFFICIENT_BUFFER || !size || size > PA_MAX_ATTR)
        goto done;
    attrs = (LPPROC_THREAD_ATTRIBUTE_LIST)malloc(size);
    mutable_command = (wchar_t *)malloc(command_chars * sizeof(wchar_t));
    if (!attrs || !mutable_command) goto done;
    memcpy(mutable_command, command, command_chars * sizeof(wchar_t));
    if (!InitializeProcThreadAttributeList(attrs, 2, 0, &size)) goto done;
    initialized = 1;
    jobs[0] = job->object;
    if (!UpdateProcThreadAttribute(attrs, 0, PROC_THREAD_ATTRIBUTE_JOB_LIST,
            jobs, sizeof(jobs), NULL, NULL) ||
        !UpdateProcThreadAttribute(attrs, 0, PROC_THREAD_ATTRIBUTE_HANDLE_LIST,
            inherited, sizeof(inherited), NULL, NULL)) goto done;
    memset(&si, 0, sizeof(si));
    si.StartupInfo.cb = sizeof(si);
    si.StartupInfo.dwFlags = STARTF_USESTDHANDLES;
    si.StartupInfo.hStdInput = inherited[0];
    si.StartupInfo.hStdOutput = inherited[1];
    si.StartupInfo.hStdError = inherited[2];
    si.lpAttributeList = attrs;
    if (!CreateProcessW(application, mutable_command, NULL, NULL, TRUE,
            EXTENDED_STARTUPINFO_PRESENT | CREATE_SUSPENDED |
            CREATE_UNICODE_ENVIRONMENT | CREATE_NO_WINDOW,
            (LPVOID)environment, cwd, &si.StartupInfo, &job->process)) goto done;
    if (!IsProcessInJob(job->process.hProcess, job->object, &member) || !member) {
        status = PA_WIN_IDENTITY;
        goto done;
    }
    status = limits(job->object);
    if (status != PA_WIN_OK) goto done;
    job->phase = SUSPENDED;
done:
    if (initialized) DeleteProcThreadAttributeList(attrs);
    free(attrs);
    free(mutable_command);
    return status == PA_WIN_OK ? status : fail(job, status);
}

int pa_win_resume(pa_win_job *job)
{
    BOOL member = FALSE;
    int status;
    if (!job || job->phase != SUSPENDED) return fail(job, PA_WIN_STATE);
    status = limits(job->object);
    if (status != PA_WIN_OK) return fail(job, status);
    if (!IsProcessInJob(job->process.hProcess, job->object, &member) || !member)
        return fail(job, PA_WIN_IDENTITY);
    if (ResumeThread(job->process.hThread) != 1) return fail(job, PA_WIN_OS);
    job->phase = RUNNING;
    if (!CloseHandle(job->process.hThread)) return fail(job, PA_WIN_OS);
    job->process.hThread = NULL;
    return PA_WIN_OK;
}

int pa_win_read(pa_win_job *job, struct pa_win_counter *out)
{
    struct pa_win_counter c;
    int status;
    if (!job || !out) return fail(job, PA_WIN_INVALID);
    status = raw_counter(job->object, &c);
    if (status == PA_WIN_OK && job->have_counter)
        status = pa_win_order(&job->last, &c);
    if (status != PA_WIN_OK) return fail(job, status);
    job->last = c;
    job->have_counter = 1;
    *out = c;
    return PA_WIN_OK;
}

int pa_win_stop(pa_win_job *job)
{
    if (!job || !job->object) return PA_WIN_INVALID;
    if (!TerminateJobObject(job->object, PA_STOP_CODE)) return fail(job, PA_WIN_OS);
    if (job->phase != FAILED) job->phase = STOPPED;
    return PA_WIN_OK;
}

int pa_win_root_exit(pa_win_job *job, uint32_t *exit_code)
{
    DWORD wait, code;
    if (!job || !exit_code || !job->process.hProcess) return fail(job, PA_WIN_INVALID);
    wait = WaitForSingleObject(job->process.hProcess, 0);
    if (wait == WAIT_TIMEOUT) return PA_WIN_RUNNING;
    if (wait != WAIT_OBJECT_0 || !GetExitCodeProcess(job->process.hProcess, &code))
        return fail(job, PA_WIN_OS);
    *exit_code = code;
    return PA_WIN_OK;
}

void pa_win_dispose(pa_win_job *job)
{
    if (!job) return;
    if (job->object) (void)TerminateJobObject(job->object, PA_STOP_CODE);
    if (job->process.hProcess) {
        if (WaitForSingleObject(job->process.hProcess, 0) == WAIT_TIMEOUT)
            (void)TerminateProcess(job->process.hProcess, PA_STOP_CODE);
        CloseHandle(job->process.hProcess);
    }
    if (job->process.hThread) CloseHandle(job->process.hThread);
    if (job->object) CloseHandle(job->object);
    free(job);
}

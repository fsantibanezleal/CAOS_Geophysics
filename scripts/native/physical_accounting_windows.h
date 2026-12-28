/* Private Windows source primitive. Not a runtime admission interface. */
#ifndef GEOPHYSICS_PHYSICAL_ACCOUNTING_WINDOWS_H
#define GEOPHYSICS_PHYSICAL_ACCOUNTING_WINDOWS_H

#include <stddef.h>
#include <stdint.h>
#include <windows.h>

typedef struct pa_win_job pa_win_job;

enum pa_win_status {
    PA_WIN_OK = 0,
    PA_WIN_INVALID = 1,
    PA_WIN_OS = 2,
    PA_WIN_IDENTITY = 3,
    PA_WIN_OVERFLOW = 4,
    PA_WIN_DECREASE = 5,
    PA_WIN_STATE = 6,
    PA_WIN_TIMEOUT = 7,
    PA_WIN_RUNNING = 8
};

struct pa_win_counter {
    int64_t user_ticks;
    int64_t kernel_ticks;
    int64_t cpu_ns;
    uint32_t active;
    uint32_t total;
    uint32_t limit_terminated;
};

/* Pure checked conversion. Outputs remain untouched on error. */
int pa_win_convert(int64_t user, int64_t kernel, int64_t *cpu_ns);
int pa_win_order(const struct pa_win_counter *previous,
                 const struct pa_win_counter *current);

/* Single-threaded exclusive ownership only. No handles are exported. */
int pa_win_create(pa_win_job **out);

/* Prepare a fixed, independently validated launch, suspended at birth.
 * Lengths include terminators. env_chars includes the final double NUL.
 * The three borrowed, inheritable pipe handles must remain open during the call.
 * No alternate token, shell, job reuse, breakaway or assignment fallback.
 * This same-token primitive does NOT establish credential or broker isolation.
 */
int pa_win_prepare(pa_win_job *job, const wchar_t *application, size_t app_chars,
                   const wchar_t *command, size_t command_chars,
                   const wchar_t *environment, size_t env_chars,
                   const wchar_t *cwd, size_t cwd_chars, const HANDLE pipes[3]);

/* Caller must independently qualify the exact execution context before use.
 * This only rechecks local job limits and membership, not security authority.
 */
int pa_win_resume(pa_win_job *job);
int pa_win_read(pa_win_job *job, struct pa_win_counter *out);
int pa_win_stop(pa_win_job *job);
/* Nonblocking root status. A signaled root is not proof of whole-job drain. */
int pa_win_root_exit(pa_win_job *job, uint32_t *exit_code);
/* Abort/dispose always kills remaining members. Not a receipt or drain proof.
 * Caller must retain the object and perform final reads before disposal.
 */
void pa_win_dispose(pa_win_job *job);

#endif

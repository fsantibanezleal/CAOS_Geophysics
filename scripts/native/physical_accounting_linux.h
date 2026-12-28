/* Private Linux accounting primitive. No launch or authority provisioning. */
#ifndef GEOPHYSICS_PHYSICAL_ACCOUNTING_LINUX_H
#define GEOPHYSICS_PHYSICAL_ACCOUNTING_LINUX_H

#include <stddef.h>
#include <stdint.h>

enum pa_linux_status {
    PA_LINUX_OK = 0,
    PA_LINUX_INVALID = 1,
    PA_LINUX_IO = 2,
    PA_LINUX_IDENTITY = 3,
    PA_LINUX_OVERFLOW = 4,
    PA_LINUX_DECREASE = 5
};

/* The caller must select an independently reviewed exact kernel field registry. */
enum pa_linux_registry {
    PA_LINUX_BASIC = 0,
    PA_LINUX_CFS = 1,
    PA_LINUX_CFS_BURST = 2
};

struct pa_linux_counter {
    uint64_t usage_usec;
    uint64_t user_usec;
    uint64_t system_usec;
    int64_t cpu_ns;
};

/* On failure output is untouched. No input is retained. */
int pa_linux_parse(const unsigned char *bytes, size_t size, int registry,
                   struct pa_linux_counter *out);

/* Borrow an exclusively owned, retained cgroup directory FD. The caller must
 * establish its identity and authority independently; this function checks
 * only the supplied device/inode and filesystem, not delegation or freshness.
 * The caller must not close/reassign the FD concurrently. */
int pa_linux_read(int group_fd, uint64_t device, uint64_t inode, int registry,
                  struct pa_linux_counter *out);

/* Validate native and derived monotonicity. Both inputs must be valid parsed
 * counters. Does not prove that they came from the same group. */
int pa_linux_order(const struct pa_linux_counter *previous,
                   const struct pa_linux_counter *current);

#endif

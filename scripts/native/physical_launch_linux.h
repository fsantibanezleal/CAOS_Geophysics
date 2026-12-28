/* Private Linux x86_64 launch primitive. Caller owns context review. */
#ifndef GEOPHYSICS_PHYSICAL_LAUNCH_LINUX_H
#define GEOPHYSICS_PHYSICAL_LAUNCH_LINUX_H

#include <stdint.h>

enum pl_linux_status {
    PL_LINUX_OK = 0,
    PL_LINUX_INVALID = 1,
    PL_LINUX_CONTEXT = 2,
    PL_LINUX_IO = 3,
    PL_LINUX_UNSUPPORTED = 4,
    PL_LINUX_SETUP = 5,
    PL_LINUX_HELD = 6
};

/* Trusted, immutable for the duration of the call. The caller independently
 * verifies the delegated fresh domain, permissions, credentials, runtime,
 * argv, descriptors and manager backstop. No client data may select these. */
struct pl_linux_spec {
    uint64_t device, inode, mount_id;
    uint32_t controller_uid, controller_gid, compute_uid, compute_gid;
    const char *executable;
    const char *const *argv; /* argc entries followed by NULL */
    uint32_t argc;
    int stdin_fd, stdout_fd, stderr_fd; /* borrowed */
};

/* Initialize by calling start. If start returns HELD, retain this object and
 * attempt recovery. After GO, the caller owns whole-cgroup stop/drain. */
struct pl_linux_child {
    int pid, pidfd, channel_fd, go_sent;
    uint64_t device, inode, mount_id;
};
#define PL_LINUX_CHILD_INIT { -1, -1, -1, 0, 0, 0, 0 }

/* Single-threaded controller only. Initialize child with
 * PL_LINUX_CHILD_INIT. No fork fallback. Success leaves the child blocked
 * before exec. */
int pl_linux_start(int group_fd, const struct pl_linux_spec *spec,
                   struct pl_linux_child *child);

/* Recheck identity and membership, then send GO once. The channel remains
 * open for an exec-error packet or close-on-exec EOF. EOF is not success. */
int pl_linux_go(int group_fd, struct pl_linux_child *child);

/* Only before GO. Kill via pidfd and reap with a bounded wait. Failure
 * retains the handles. After GO use independently owned whole-group cleanup. */
int pl_linux_abort_before_go(struct pl_linux_child *child);

#endif

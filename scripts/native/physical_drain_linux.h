/* Private Linux whole-cgroup termination and drain primitive. */
#ifndef GEOPHYSICS_PHYSICAL_DRAIN_LINUX_H
#define GEOPHYSICS_PHYSICAL_DRAIN_LINUX_H

#include <stddef.h>
#include <stdint.h>
#include "physical_launch_linux.h"

enum pd_linux_status {
    PD_LINUX_OK = 0,
    PD_LINUX_INVALID = 1,
    PD_LINUX_CONTEXT = 2,
    PD_LINUX_IO = 3,
    PD_LINUX_TIMEOUT = 4
};

struct pd_linux_group;

/* Bind before GO, while the launch child is blocked. Requires an owned
 * pidfd, matching cgroup identity and exactly that child in cgroup.procs.
 * The handle retains independent FDs. The caller owns the reviewed context,
 * exclusive delegation, migration restrictions and manager death policy. */
int pd_linux_bind(int group_fd, const struct pl_linux_child *child,
                  struct pd_linux_group **out);

/* Strict bounded parser for cgroup.events. Output is unchanged on failure. */
int pd_linux_parse_events(const unsigned char *bytes, size_t size, int *populated);
int pd_linux_populated(struct pd_linux_group *group, int *populated);

/* Only a bound retained object can be killed. Wait is limited to 2 seconds.
 * Empty does not prove reaping, final counter stability or receipt durability. */
int pd_linux_kill(struct pd_linux_group *group);
int pd_linux_wait_empty(struct pd_linux_group *group, uint64_t timeout_ns);

/* Release after drain and durable receipt handling. Validation failure retains
 * the handle. Once closing begins, *group becomes NULL even on a close error. */
int pd_linux_release(struct pd_linux_group **group);

#endif

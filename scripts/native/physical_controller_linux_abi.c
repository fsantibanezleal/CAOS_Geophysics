/* Layout-only probe. No cgroup, credential, process or service operations. */
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "physical_accounting_linux.h"
#include "physical_launch_linux.h"
#include "physical_drain_linux.h"
#include <linux/capability.h>
#include <linux/sched.h>
#include <linux/stat.h>
#include <stddef.h>
#include <stdio.h>
#include <sys/syscall.h>
#include <sys/wait.h>

#if !defined(__linux__) || !defined(__x86_64__)
#error "Native Linux x86_64 required"
#endif

#define SIZE(t) printf("sizeof." #t "=%zu\n", sizeof(struct t))
#define FIELD(t, f) printf("offsetof." #t "." #f "=%zu\n", offsetof(struct t, f))
#define VALUE(v) printf("value." #v "=%llu\n", (unsigned long long)(v))

int main(void)
{
    printf("sizeof.pointer=%zu\n", sizeof(void *));
    printf("sizeof.size_t=%zu\n", sizeof(size_t));
    printf("sizeof.int=%zu\n", sizeof(int));
    SIZE(pa_linux_counter);
    FIELD(pa_linux_counter, usage_usec);
    FIELD(pa_linux_counter, user_usec);
    FIELD(pa_linux_counter, system_usec);
    FIELD(pa_linux_counter, cpu_ns);
    SIZE(pl_linux_spec);
    FIELD(pl_linux_spec, device);
    FIELD(pl_linux_spec, inode);
    FIELD(pl_linux_spec, mount_id);
    FIELD(pl_linux_spec, controller_uid);
    FIELD(pl_linux_spec, controller_gid);
    FIELD(pl_linux_spec, compute_uid);
    FIELD(pl_linux_spec, compute_gid);
    FIELD(pl_linux_spec, executable);
    FIELD(pl_linux_spec, argv);
    FIELD(pl_linux_spec, argc);
    FIELD(pl_linux_spec, stdin_fd);
    FIELD(pl_linux_spec, stdout_fd);
    FIELD(pl_linux_spec, stderr_fd);
    SIZE(pl_linux_child);
    FIELD(pl_linux_child, pid);
    FIELD(pl_linux_child, pidfd);
    FIELD(pl_linux_child, channel_fd);
    FIELD(pl_linux_child, go_sent);
    FIELD(pl_linux_child, device);
    FIELD(pl_linux_child, inode);
    FIELD(pl_linux_child, mount_id);
    SIZE(clone_args);
    FIELD(clone_args, flags);
    FIELD(clone_args, pidfd);
    FIELD(clone_args, child_tid);
    FIELD(clone_args, parent_tid);
    FIELD(clone_args, exit_signal);
    FIELD(clone_args, stack);
    FIELD(clone_args, stack_size);
    FIELD(clone_args, tls);
    FIELD(clone_args, set_tid);
    FIELD(clone_args, set_tid_size);
    FIELD(clone_args, cgroup);
    SIZE(statx);
    FIELD(statx, stx_mask);
    FIELD(statx, stx_ino);
    FIELD(statx, stx_mnt_id);
    SIZE(__user_cap_header_struct);
    FIELD(__user_cap_header_struct, version);
    FIELD(__user_cap_header_struct, pid);
    SIZE(__user_cap_data_struct);
    FIELD(__user_cap_data_struct, effective);
    FIELD(__user_cap_data_struct, permitted);
    FIELD(__user_cap_data_struct, inheritable);
    VALUE(CLONE_INTO_CGROUP);
    VALUE(CLONE_PIDFD);
    VALUE(STATX_MNT_ID);
    VALUE(P_PIDFD);
    VALUE(SYS_clone3);
    VALUE(SYS_statx);
    VALUE(SYS_pidfd_send_signal);
    VALUE(SYS_close_range);
    VALUE(SYS_capget);
    VALUE(SYS_capset);
    VALUE(_LINUX_CAPABILITY_VERSION_3);
    return ferror(stdout) ? 1 : 0;
}

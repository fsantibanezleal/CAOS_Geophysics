/* Private clone3 birth and pre-exec gate. No provisioning or admission. */
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "physical_launch_linux.h"

#if !defined(__linux__) || !defined(__x86_64__)
#error "This primitive requires native Linux x86_64"
#endif

#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <limits.h>
#include <linux/capability.h>
#include <linux/magic.h>
#include <linux/sched.h>
#include <linux/stat.h>
#include <poll.h>
#include <sched.h>
#include <signal.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/fsuid.h>
#include <sys/prctl.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <sys/vfs.h>
#include <sys/wait.h>
#include <unistd.h>

_Static_assert(sizeof(struct clone_args) == 88, "Review clone3 ABI");
_Static_assert(offsetof(struct clone_args, cgroup) == 80, "Review clone3 ABI");
_Static_assert(sizeof(uintptr_t) == 8, "Review pointer ABI");

enum { WAIT_MS = 2000, MAX_ARGS = 32, ARG_BYTES = 4096, TOTAL_BYTES = 16384 };

static void reset_child(struct pl_linux_child *c)
{
    const struct pl_linux_child empty = PL_LINUX_CHILD_INIT;
    *c = empty;
}

static int valid_spec(const struct pl_linux_spec *s)
{
    size_t total = 0, i;
    if (!s || !s->executable || !s->argv || !s->argc || s->argc > MAX_ARGS ||
        !s->inode || !s->mount_id || !s->compute_uid || !s->compute_gid ||
        s->compute_uid == UINT32_MAX || s->compute_gid == UINT32_MAX ||
        s->controller_uid == UINT32_MAX || s->controller_gid == UINT32_MAX ||
        s->compute_uid == s->controller_uid || s->compute_gid == s->controller_gid ||
        s->stdin_fd < 0 || s->stdout_fd < 0 || s->stderr_fd < 0)
        return 0;
    if (strnlen(s->executable, ARG_BYTES) == ARG_BYTES || s->executable[0] != '/')
        return 0;
    for (i = 0; i < s->argc; ++i) {
        size_t n;
        if (!s->argv[i])
            return 0;
        n = strnlen(s->argv[i], ARG_BYTES);
        if (n == ARG_BYTES || total > TOTAL_BYTES - (n + 1))
            return 0;
        total += n + 1;
    }
    return s->argv[s->argc] == NULL && strcmp(s->argv[0], s->executable) == 0;
}

static int controller_ids(const struct pl_linux_spec *s)
{
    uid_t r, e, v;
    gid_t gr, ge, gv;
    return getresuid(&r, &e, &v) == 0 && r == s->controller_uid && e == r && v == r &&
           getresgid(&gr, &ge, &gv) == 0 && gr == s->controller_gid && ge == gr && gv == gr &&
           (uid_t)setfsuid((uid_t)-1) == r && (gid_t)setfsgid((gid_t)-1) == gr;
}

static int group_identity(int fd, uint64_t device, uint64_t inode, uint64_t mount)
{
    struct stat st, parent;
    struct statfs fs;
    struct statx sx;
    int parent_fd, beneath;
    memset(&sx, 0, sizeof(sx));
    if (!(fd >= 3 && fstat(fd, &st) == 0 && S_ISDIR(st.st_mode) &&
           (uint64_t)st.st_dev == device && (uint64_t)st.st_ino == inode &&
           fstatfs(fd, &fs) == 0 && fs.f_type == CGROUP2_SUPER_MAGIC &&
           syscall(SYS_statx, fd, "", AT_EMPTY_PATH | AT_SYMLINK_NOFOLLOW,
                   STATX_MNT_ID, &sx) == 0 &&
           (sx.stx_mask & STATX_MNT_ID) && sx.stx_mnt_id == mount))
        return 0;
    parent_fd = openat(fd, "..", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    if (parent_fd < 0)
        return 0;
    beneath = fstat(parent_fd, &parent) == 0 && parent.st_dev == st.st_dev &&
              parent.st_ino != st.st_ino;
    if (close(parent_fd) != 0)
        return 0;
    return beneath;
}

/* Read a small, fixed control file to EOF. Reject truncation and errors. */
static int control_read(int group_fd, const char *name, char *buf, size_t cap, size_t *length)
{
    int fd = openat(group_fd, name, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    size_t n = 0;
    if (fd < 0)
        return 0;
    while (n < cap) {
        ssize_t got = read(fd, buf + n, cap - n);
        if (got < 0) {
            close(fd);
            return 0;
        }
        if (!got)
            break;
        n += (size_t)got;
    }
    if (close(fd) != 0 || n == cap)
        return 0;
    *length = n;
    return 1;
}

static int domain_and_member(int fd, int pid)
{
    char buf[64], expected[64];
    size_t n;
    int len;
    if (!control_read(fd, "cgroup.type", buf, sizeof(buf), &n) ||
        n != 7 || memcmp(buf, "domain\n", 7) != 0 ||
        !control_read(fd, "cgroup.procs", buf, sizeof(buf), &n))
        return 0;
    if (pid == 0)
        return n == 0;
    /* The blocked child cannot create descendants before GO. */
    len = snprintf(expected, sizeof(expected), "%d\n", pid);
    return len > 0 && (size_t)len == n && memcmp(buf, expected, n) == 0;
}

static int packet(int fd, char value)
{
    return send(fd, &value, 1, MSG_NOSIGNAL) == 1;
}

static int stdio_allowed(int fd, int input)
{
    struct stat st;
    struct statfs fs;
    int flags = fcntl(fd, F_GETFL);
    if (flags < 0 || (flags & O_PATH) ||
        (flags & O_ACCMODE) != (input ? O_RDONLY : O_WRONLY) ||
        fstat(fd, &st) != 0 || (!S_ISREG(st.st_mode) && !S_ISFIFO(st.st_mode)) ||
        fstatfs(fd, &fs) != 0 || fs.f_type == CGROUP2_SUPER_MAGIC ||
        fs.f_type == CGROUP_SUPER_MAGIC || fs.f_type == PROC_SUPER_MAGIC ||
        fs.f_type == SYSFS_MAGIC)
        return 0;
    return 1;
}

static int receive(int fd, char expected)
{
    char buf[2];
    ssize_t n = recv(fd, buf, sizeof(buf), MSG_TRUNC);
    return n == 1 && buf[0] == expected;
}

static int readable(int fd)
{
    struct pollfd p = {fd, POLLIN, 0};
    return poll(&p, 1, WAIT_MS) == 1 && (p.revents & POLLIN);
}

static int drop_child_ids(const struct pl_linux_spec *s, pid_t parent)
{
    uid_t r, e, v;
    gid_t gr, ge, gv;
    struct __user_cap_header_struct hdr;
    struct __user_cap_data_struct caps[2];
    memset(&hdr, 0, sizeof(hdr));
    memset(caps, 0, sizeof(caps));
    hdr.version = _LINUX_CAPABILITY_VERSION_3;
    if (prctl(PR_SET_NO_NEW_PRIVS, 1L, 0L, 0L, 0L) != 0 ||
        setgroups(0, NULL) != 0 ||
        setresgid(s->compute_gid, s->compute_gid, s->compute_gid) != 0 ||
        setresuid(s->compute_uid, s->compute_uid, s->compute_uid) != 0 ||
        prctl(PR_CAP_AMBIENT, PR_CAP_AMBIENT_CLEAR_ALL, 0L, 0L, 0L) != 0 ||
        syscall(SYS_capset, &hdr, caps) != 0)
        return 0;
    memset(caps, 0xff, sizeof(caps));
    if (syscall(SYS_capget, &hdr, caps) != 0 ||
        caps[0].effective || caps[0].permitted || caps[0].inheritable ||
        caps[1].effective || caps[1].permitted || caps[1].inheritable ||
        getresuid(&r, &e, &v) != 0 || r != s->compute_uid || e != r || v != r ||
        getresgid(&gr, &ge, &gv) != 0 || gr != s->compute_gid || ge != gr || gv != gr ||
        (uid_t)setfsuid((uid_t)-1) != r || (gid_t)setfsgid((gid_t)-1) != gr ||
        getgroups(0, NULL) != 0 ||
        prctl(PR_SET_DUMPABLE, 0L, 0L, 0L, 0L) != 0 ||
        prctl(PR_SET_PDEATHSIG, SIGKILL, 0L, 0L, 0L) != 0 || getppid() != parent ||
        sched_getscheduler(0) != SCHED_OTHER)
        return 0;
    return 1;
}

static void child_main(const struct pl_linux_spec *s, const int src[4], pid_t parent)
{
    sigset_t empty;
    struct sigaction action;
    char *const env[] = {"LANG=C", "LC_ALL=C", NULL};
    size_t i;
    int sig;
    /* Every source was duplicated above 9 before clone. */
    for (i = 0; i < 4; ++i)
        if (dup2(src[i], (int)i) != (int)i)
            _exit(125);
    memset(&action, 0, sizeof(action));
    action.sa_handler = SIG_DFL;
    sigemptyset(&action.sa_mask);
    for (sig = 1; sig < NSIG; ++sig) {
        if (sig == SIGKILL || sig == SIGSTOP || (sig >= 32 && sig < SIGRTMIN))
            continue;
        if (sigaction(sig, &action, NULL) != 0) {
            packet(3, 'E');
            _exit(125);
        }
    }
    if (fcntl(3, F_SETFD, FD_CLOEXEC) != 0 ||
        syscall(SYS_close_range, 4u, UINT_MAX, 0u) != 0 ||
        !drop_child_ids(s, parent)) {
        packet(3, 'E');
        _exit(125);
    }
    if (!packet(3, 'R') || !receive(3, 'G'))
        _exit(125);
    sigemptyset(&empty);
    if (sigprocmask(SIG_SETMASK, &empty, NULL) != 0) {
        packet(3, 'E');
        _exit(125);
    }
    execve(s->executable, (char *const *)s->argv, env);
    packet(3, 'E');
    _exit(126);
}

int pl_linux_abort_before_go(struct pl_linux_child *c)
{
    siginfo_t info;
    if (!c || c->go_sent || c->pid <= 0 || c->pidfd < 0)
        return PL_LINUX_INVALID;
    if (syscall(SYS_pidfd_send_signal, c->pidfd, SIGKILL, NULL, 0u) != 0 && errno != ESRCH)
        return PL_LINUX_HELD;
    if (!readable(c->pidfd))
        return PL_LINUX_HELD;
    memset(&info, 0, sizeof(info));
    if (waitid(P_PIDFD, (id_t)c->pidfd, &info, WEXITED | WNOHANG) != 0 ||
        info.si_pid != c->pid)
        return PL_LINUX_HELD;
    if (c->channel_fd >= 0)
        close(c->channel_fd);
    close(c->pidfd);
    reset_child(c);
    return PL_LINUX_OK;
}

int pl_linux_start(int group_fd, const struct pl_linux_spec *s, struct pl_linux_child *c)
{
    struct clone_args args;
    int pair[2] = {-1, -1}, src[4] = {-1, -1, -1, -1};
    int original[4], pidfd = -1, i, status = PL_LINUX_IO;
    sigset_t all, saved;
    struct sigaction chld;
    pid_t parent, pid;
    if (!c || c->pid != -1 || c->pidfd != -1 || c->channel_fd != -1 || c->go_sent ||
        !valid_spec(s))
        return PL_LINUX_INVALID;
    if (!controller_ids(s) || !group_identity(group_fd, s->device, s->inode, s->mount_id) ||
        !domain_and_member(group_fd, 0) ||
        sigaction(SIGCHLD, NULL, &chld) != 0 || chld.sa_handler != SIG_DFL ||
        (chld.sa_flags & SA_NOCLDWAIT))
        return PL_LINUX_CONTEXT;
    if (socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, pair) != 0)
        return PL_LINUX_IO;
    original[0] = s->stdin_fd;
    original[1] = s->stdout_fd;
    original[2] = s->stderr_fd;
    original[3] = pair[1];
    for (i = 0; i < 4; ++i) {
        src[i] = fcntl(original[i], F_DUPFD_CLOEXEC, 10);
        if (src[i] < 0)
            goto done;
    }
    for (i = 0; i < 3; ++i)
        if (!stdio_allowed(src[i], i == 0)) {
            status = PL_LINUX_CONTEXT;
            goto done;
        }
    sigfillset(&all);
    if (sigprocmask(SIG_SETMASK, &all, &saved) != 0)
        goto done;
    parent = getpid();
    memset(&args, 0, sizeof(args));
    args.flags = CLONE_INTO_CGROUP | CLONE_PIDFD;
    args.pidfd = (uint64_t)(uintptr_t)&pidfd;
    args.cgroup = (uint64_t)group_fd;
    args.exit_signal = SIGCHLD;
    pid = (pid_t)syscall(SYS_clone3, &args, sizeof(args));
    if (pid == 0)
        child_main(s, src, parent);
    if (pid < 0) {
        int error = errno;
        int restored = sigprocmask(SIG_SETMASK, &saved, NULL);
        status = (error == ENOSYS || error == EOPNOTSUPP || error == EINVAL ||
                  error == EPERM || error == EACCES || error == EBUSY)
                 ? PL_LINUX_UNSUPPORTED : PL_LINUX_IO;
        if (restored != 0)
            status = PL_LINUX_IO;
        goto done;
    }
    c->pid = pid;
    c->pidfd = pidfd;
    c->channel_fd = pair[0];
    pair[0] = -1;
    c->device = s->device;
    c->inode = s->inode;
    c->mount_id = s->mount_id;
    status = PL_LINUX_SETUP;
    if (sigprocmask(SIG_SETMASK, &saved, NULL) == 0 &&
        readable(c->channel_fd) && receive(c->channel_fd, 'R') &&
        group_identity(group_fd, c->device, c->inode, c->mount_id) &&
        domain_and_member(group_fd, c->pid)) {
        status = PL_LINUX_OK;
    } else if (pl_linux_abort_before_go(c) != PL_LINUX_OK) {
        status = PL_LINUX_HELD;
    }
done:
    for (i = 0; i < 4; ++i)
        if (src[i] >= 0)
            close(src[i]);
    if (pair[0] >= 0)
        close(pair[0]);
    if (pair[1] >= 0)
        close(pair[1]);
    return status;
}

int pl_linux_go(int group_fd, struct pl_linux_child *c)
{
    struct pollfd p;
    if (!c || c->pid <= 0 || c->pidfd < 0 || c->channel_fd < 0 || c->go_sent)
        return PL_LINUX_INVALID;
    p.fd = c->pidfd;
    p.events = POLLIN;
    p.revents = 0;
    if (!group_identity(group_fd, c->device, c->inode, c->mount_id) ||
        !domain_and_member(group_fd, c->pid) || poll(&p, 1, 0) != 0)
        return PL_LINUX_CONTEXT;
    if (!packet(c->channel_fd, 'G'))
        return PL_LINUX_IO;
    c->go_sent = 1;
    return PL_LINUX_OK;
}

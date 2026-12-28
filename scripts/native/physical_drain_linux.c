/* Retained cgroup v2 termination. No path selection or group creation. */
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "physical_drain_linux.h"

#if !defined(__linux__) || !defined(__x86_64__)
#error "This primitive requires native Linux x86_64"
#endif

#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <linux/magic.h>
#include <linux/stat.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <sys/vfs.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

enum { READ_CAP = 4096, KEY_CAP = 64 };
#define MAX_WAIT_NS UINT64_C(2000000000)
#define STEP_NS UINT64_C(10000000)

struct pd_linux_group {
    int fd, pidfd;
    uint64_t device, inode, mount_id;
    size_t controller_size;
    unsigned char controller_cgroup[READ_CAP];
};

int pd_linux_parse_events(const unsigned char *bytes, size_t size, int *populated)
{
    size_t pos = 0;
    int seen = 0, value = -1, lines = 0;
    if (!bytes || !populated || !size || size > READ_CAP)
        return PD_LINUX_INVALID;
    while (pos < size) {
        size_t start = pos, n;
        int bit, v;
        if (++lines > 32)
            return PD_LINUX_INVALID;
        while (pos < size && bytes[pos] != ' ') {
            unsigned char c = bytes[pos];
            if (pos - start >= KEY_CAP ||
                !((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_'))
                return PD_LINUX_INVALID;
            ++pos;
        }
        n = pos - start;
        if (pos == size || size - pos < 3 || bytes[pos + 2] != '\n' ||
            (bytes[pos + 1] != '0' && bytes[pos + 1] != '1'))
            return PD_LINUX_INVALID;
        if (n == 9 && memcmp(bytes + start, "populated", n) == 0)
            bit = 1;
        else if (n == 6 && memcmp(bytes + start, "frozen", n) == 0)
            bit = 2;
        else
            return PD_LINUX_INVALID;
        if (seen & bit)
            return PD_LINUX_INVALID;
        v = bytes[pos + 1] - '0';
        if (bit == 1)
            value = v;
        seen |= bit;
        pos += 3;
    }
    if (!(seen & 1))
        return PD_LINUX_INVALID;
    *populated = value;
    return PD_LINUX_OK;
}

static int identity(int fd, uint64_t device, uint64_t inode, uint64_t mount)
{
    struct stat st;
    struct statfs fs;
    struct statx sx;
    memset(&sx, 0, sizeof(sx));
    return fd >= 3 && inode && mount && fstat(fd, &st) == 0 && S_ISDIR(st.st_mode) &&
           (uint64_t)st.st_dev == device && (uint64_t)st.st_ino == inode &&
           fstatfs(fd, &fs) == 0 && fs.f_type == CGROUP2_SUPER_MAGIC &&
           syscall(SYS_statx, fd, "", AT_EMPTY_PATH | AT_SYMLINK_NOFOLLOW,
                   STATX_MNT_ID, &sx) == 0 &&
           (sx.stx_mask & STATX_MNT_ID) && sx.stx_mnt_id == mount;
}

/* Read at most cap bytes. A full buffer is treated as truncation. */
static int read_file(int dir, const char *name, long magic, uint64_t device,
                     unsigned char *buf, size_t cap, size_t *length)
{
    struct stat st;
    struct statfs fs;
    size_t n = 0;
    int ok = 0, fd = openat(dir, name, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0)
        return 0;
    if (fstat(fd, &st) != 0 || !S_ISREG(st.st_mode) ||
        (uint64_t)st.st_dev != device || fstatfs(fd, &fs) != 0 || fs.f_type != magic)
        goto done;
    while (n < cap) {
        ssize_t got = read(fd, buf + n, cap - n);
        if (got < 0)
            goto done;
        if (!got) {
            ok = 1;
            break;
        }
        n += (size_t)got;
    }
done:
    if (close(fd) != 0)
        ok = 0;
    if (ok)
        *length = n;
    return ok;
}

static int domain(int fd, uint64_t device)
{
    unsigned char buf[32];
    size_t n;
    return read_file(fd, "cgroup.type", CGROUP2_SUPER_MAGIC, device, buf, sizeof(buf), &n) &&
           n == 7 && memcmp(buf, "domain\n", 7) == 0;
}

/* Pin the controller's unified hierarchy membership at bind. A move after
 * binding invalidates the handle, including a move into the target subtree. */
static int controller_cgroup(unsigned char *buf, size_t *length)
{
    struct stat st;
    struct statfs fs;
    int fd = open("/proc/self", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    int ok;
    size_t n, i;
    if (fd < 0)
        return 0;
    ok = fstat(fd, &st) == 0 && fstatfs(fd, &fs) == 0 &&
         fs.f_type == PROC_SUPER_MAGIC &&
         read_file(fd, "cgroup", PROC_SUPER_MAGIC, (uint64_t)st.st_dev,
                   buf, READ_CAP, &n);
    if (close(fd) != 0 || !ok || n < 5 || memcmp(buf, "0::/", 4) != 0 ||
        buf[n - 1] != '\n')
        return 0;
    for (i = 0; i + 1 < n; ++i)
        if (buf[i] == '\n' || buf[i] == '\0')
            return 0;
    if (n >= 11 && memcmp(buf + n - 11, " (deleted)\n", 11) == 0)
        return 0;
    *length = n;
    return 1;
}

/* Require precisely one PID, as the launch contract keeps the child blocked. */
static int sole_child(int fd, uint64_t device, int pid)
{
    unsigned char buf[64];
    char expected[32];
    size_t n;
    int len = snprintf(expected, sizeof(expected), "%d\n", pid);
    return pid > 0 && pid != getpid() && len > 0 && (size_t)len < sizeof(expected) &&
           read_file(fd, "cgroup.procs", CGROUP2_SUPER_MAGIC, device, buf, sizeof(buf), &n) &&
           n == (size_t)len && memcmp(buf, expected, n) == 0;
}

/* Linux pidfd fdinfo identifies the PID in the caller's PID namespace.
 * waitid additionally requires this to be an owned, still-running child. */
static int owned_running_pidfd(int pidfd, int pid)
{
    unsigned char buf[READ_CAP];
    char name[32], expected[64];
    struct stat st;
    struct statfs fs;
    siginfo_t info;
    size_t n, pos = 0;
    int dir, found = 0, len, ok = 1;
    memset(&info, 0, sizeof(info));
    if (waitid(P_PIDFD, (id_t)pidfd, &info, WEXITED | WNOHANG | WNOWAIT) != 0 ||
        info.si_pid != 0)
        return 0;
    dir = open("/proc/self/fdinfo", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    if (dir < 0)
        return 0;
    len = snprintf(name, sizeof(name), "%d", pidfd);
    if (len <= 0 || (size_t)len >= sizeof(name) || fstat(dir, &st) != 0 ||
        fstatfs(dir, &fs) != 0 || fs.f_type != PROC_SUPER_MAGIC ||
        !read_file(dir, name, PROC_SUPER_MAGIC, (uint64_t)st.st_dev, buf, sizeof(buf), &n))
        ok = 0;
    if (close(dir) != 0 || !ok)
        return 0;
    len = snprintf(expected, sizeof(expected), "Pid:\t%d", pid);
    if (len <= 0 || (size_t)len >= sizeof(expected))
        return 0;
    while (pos < n) {
        size_t start = pos;
        while (pos < n && buf[pos] != '\n')
            ++pos;
        if (pos == n)
            return 0;
        if (pos - start >= 4 && memcmp(buf + start, "Pid:", 4) == 0) {
            if (found || pos - start != (size_t)len ||
                memcmp(buf + start, expected, (size_t)len) != 0)
                return 0;
            found = 1;
        }
        ++pos;
    }
    memset(&info, 0, sizeof(info));
    return found && waitid(P_PIDFD, (id_t)pidfd, &info, WEXITED | WNOHANG | WNOWAIT) == 0 &&
           info.si_pid == 0;
}

int pd_linux_bind(int group_fd, const struct pl_linux_child *child,
                  struct pd_linux_group **out)
{
    struct pd_linux_group *g;
    struct stat st, parent;
    int parent_fd, safe;
    if (!out || *out || !child || child->pid <= 0 || child->pidfd < 0 ||
        child->channel_fd < 0 || child->go_sent || group_fd < 3)
        return PD_LINUX_INVALID;
    g = calloc(1, sizeof(*g));
    if (!g)
        return PD_LINUX_IO;
    g->fd = fcntl(group_fd, F_DUPFD_CLOEXEC, 3);
    g->pidfd = fcntl(child->pidfd, F_DUPFD_CLOEXEC, 3);
    g->device = child->device;
    g->inode = child->inode;
    g->mount_id = child->mount_id;
    if (g->fd < 0 || g->pidfd < 0 ||
        !identity(g->fd, g->device, g->inode, g->mount_id) ||
        !domain(g->fd, g->device) ||
        !controller_cgroup(g->controller_cgroup, &g->controller_size) ||
        !owned_running_pidfd(g->pidfd, child->pid) ||
        !sole_child(g->fd, g->device, child->pid))
        goto reject;
    parent_fd = openat(g->fd, "..", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    if (parent_fd < 0)
        goto reject;
    safe = fstat(g->fd, &st) == 0 && fstat(parent_fd, &parent) == 0 &&
           st.st_dev == parent.st_dev && st.st_ino != parent.st_ino;
    if (close(parent_fd) != 0 || !safe)
        goto reject;
    *out = g;
    return PD_LINUX_OK;
reject:
    if (g->fd >= 0)
        close(g->fd);
    if (g->pidfd >= 0)
        close(g->pidfd);
    free(g);
    return PD_LINUX_CONTEXT;
}

static int verified(struct pd_linux_group *g)
{
    unsigned char buf[READ_CAP];
    size_t n;
    return g && identity(g->fd, g->device, g->inode, g->mount_id) &&
           domain(g->fd, g->device) && controller_cgroup(buf, &n) &&
           n == g->controller_size && memcmp(buf, g->controller_cgroup, n) == 0;
}

int pd_linux_populated(struct pd_linux_group *g, int *populated)
{
    unsigned char buf[READ_CAP + 1];
    size_t n;
    if (!g || !populated)
        return PD_LINUX_INVALID;
    if (!verified(g))
        return PD_LINUX_CONTEXT;
    if (!read_file(g->fd, "cgroup.events", CGROUP2_SUPER_MAGIC, g->device,
                   buf, sizeof(buf), &n) || n > READ_CAP)
        return PD_LINUX_IO;
    return pd_linux_parse_events(buf, n, populated);
}

int pd_linux_kill(struct pd_linux_group *g)
{
    struct stat st;
    struct statfs fs;
    int fd, ok;
    if (!g)
        return PD_LINUX_INVALID;
    if (!verified(g))
        return PD_LINUX_CONTEXT;
    fd = openat(g->fd, "cgroup.kill", O_WRONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0)
        return PD_LINUX_IO;
    ok = fstat(fd, &st) == 0 && S_ISREG(st.st_mode) &&
         (uint64_t)st.st_dev == g->device && fstatfs(fd, &fs) == 0 &&
         fs.f_type == CGROUP2_SUPER_MAGIC && verified(g);
    if (ok)
        ok = write(fd, "1\n", 2) == 2;
    if (close(fd) != 0)
        ok = 0;
    return ok ? PD_LINUX_OK : PD_LINUX_IO;
}

static int monotonic_ns(uint64_t *out)
{
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t) != 0 || t.tv_sec < 0 ||
        t.tv_nsec < 0 || t.tv_nsec >= 1000000000L ||
        (uint64_t)t.tv_sec > (UINT64_MAX - (uint64_t)t.tv_nsec) / UINT64_C(1000000000))
        return 0;
    *out = (uint64_t)t.tv_sec * UINT64_C(1000000000) + (uint64_t)t.tv_nsec;
    return 1;
}

int pd_linux_wait_empty(struct pd_linux_group *g, uint64_t timeout_ns)
{
    uint64_t start, now, deadline, next;
    int populated, status;
    if (!g || !timeout_ns || timeout_ns > MAX_WAIT_NS)
        return PD_LINUX_INVALID;
    if (!monotonic_ns(&start) || start > UINT64_MAX - timeout_ns)
        return PD_LINUX_IO;
    deadline = start + timeout_ns;
    now = start;
    for (;;) {
        if (now >= deadline)
            return PD_LINUX_TIMEOUT;
        status = pd_linux_populated(g, &populated);
        if (status != PD_LINUX_OK)
            return status;
        {
            uint64_t after;
            if (!monotonic_ns(&after) || after < now)
                return PD_LINUX_IO;
            now = after;
        }
        if (now >= deadline)
            return PD_LINUX_TIMEOUT;
        if (!populated)
            return PD_LINUX_OK;
        next = deadline - now < STEP_NS ? deadline : now + STEP_NS;
        {
            struct timespec until = {(time_t)(next / UINT64_C(1000000000)),
                                     (long)(next % UINT64_C(1000000000))};
            int rc = clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &until, NULL);
            if (rc != 0 && rc != EINTR)
                return PD_LINUX_IO;
        }
        {
            uint64_t after;
            if (!monotonic_ns(&after) || after < now)
                return PD_LINUX_IO;
            now = after;
        }
    }
}

int pd_linux_release(struct pd_linux_group **group)
{
    struct pd_linux_group *g;
    int populated, status;
    if (!group || !*group)
        return PD_LINUX_INVALID;
    g = *group;
    status = pd_linux_populated(g, &populated);
    if (status != PD_LINUX_OK)
        return status;
    if (populated)
        return PD_LINUX_CONTEXT;
    /* Linux close must not be retried after an error. */
    status = close(g->fd) == 0 ? PD_LINUX_OK : PD_LINUX_IO;
    if (close(g->pidfd) != 0)
        status = PD_LINUX_IO;
    free(g);
    *group = NULL;
    return status;
}

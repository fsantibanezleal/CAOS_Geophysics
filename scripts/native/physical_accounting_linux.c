/* Bounded cgroup v2 cpu.stat reader. This is not a launcher or an
 * admission mechanism. The retained directory FD belongs to the caller. */
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "physical_accounting_linux.h"

#include <fcntl.h>
#include <limits.h>
#include <linux/magic.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/vfs.h>
#include <unistd.h>

enum { STAT_BYTES = 4096, STAT_LINES = 32, KEY_BYTES = 64 };

static int charge(struct pa_linux_counter *c)
{
    uint64_t sum, total;
    if (c->user_usec > UINT64_MAX - c->system_usec)
        return PA_LINUX_OVERFLOW;
    sum = c->user_usec + c->system_usec;
    total = c->usage_usec > sum ? c->usage_usec : sum;
    if (total > (uint64_t)INT64_MAX / 1000)
        return PA_LINUX_OVERFLOW;
    c->cpu_ns = (int64_t)(total * 1000);
    return PA_LINUX_OK;
}

static int key_index(const unsigned char *s, size_t n)
{
    static const char *const keys[] = {
        "usage_usec", "user_usec", "system_usec", "nr_periods",
        "nr_throttled", "throttled_usec", "nr_bursts", "burst_usec"
    };
    size_t i;
    for (i = 0; i < sizeof(keys) / sizeof(keys[0]); ++i)
        if (strlen(keys[i]) == n && memcmp(s, keys[i], n) == 0)
            return (int)i;
    return -1;
}

int pa_linux_parse(const unsigned char *bytes, size_t size, int registry,
                   struct pa_linux_counter *out)
{
    struct pa_linux_counter result = {0, 0, 0, 0};
    uint64_t values[8] = {0};
    unsigned int required, seen = 0, lines = 0;
    size_t pos = 0;
    int status;
    if (!bytes || !out || !size || size > STAT_BYTES)
        return PA_LINUX_INVALID;
    switch (registry) {
    case PA_LINUX_BASIC: required = 0x07u; break;
    case PA_LINUX_CFS: required = 0x3fu; break;
    case PA_LINUX_CFS_BURST: required = 0xffu; break;
    default: return PA_LINUX_INVALID;
    }
    while (pos < size) {
        size_t start = pos, digits;
        uint64_t value = 0;
        int index;
        if (++lines > STAT_LINES)
            return PA_LINUX_INVALID;
        while (pos < size && bytes[pos] != ' ') {
            unsigned char c = bytes[pos];
            if (!((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_') ||
                pos - start >= KEY_BYTES)
                return PA_LINUX_INVALID;
            ++pos;
        }
        if (pos == size || pos == start)
            return PA_LINUX_INVALID;
        index = key_index(bytes + start, pos - start);
        if (index < 0 || !(required & (1u << index)) || (seen & (1u << index)))
            return PA_LINUX_INVALID;
        ++pos;
        digits = pos;
        while (pos < size && bytes[pos] >= '0' && bytes[pos] <= '9') {
            unsigned int digit = (unsigned int)(bytes[pos] - '0');
            if (pos - digits >= 20 || value > (UINT64_MAX - digit) / 10)
                return PA_LINUX_OVERFLOW;
            value = value * 10 + digit;
            ++pos;
        }
        if (pos == digits || (pos - digits > 1 && bytes[digits] == '0') ||
            pos == size || bytes[pos] != '\n')
            return PA_LINUX_INVALID;
        ++pos;
        seen |= 1u << index;
        values[index] = value;
    }
    if (seen != required)
        return PA_LINUX_INVALID;
    result.usage_usec = values[0];
    result.user_usec = values[1];
    result.system_usec = values[2];
    status = charge(&result);
    if (status == PA_LINUX_OK)
        *out = result;
    return status;
}

static int identity(int fd, uint64_t device, uint64_t inode)
{
    struct stat st;
    struct statfs fs;
    if (fstat(fd, &st) != 0 || fstatfs(fd, &fs) != 0)
        return PA_LINUX_IO;
    if (!S_ISDIR(st.st_mode) || (uint64_t)st.st_dev != device ||
        (uint64_t)st.st_ino != inode || fs.f_type != CGROUP2_SUPER_MAGIC)
        return PA_LINUX_IDENTITY;
    return PA_LINUX_OK;
}

int pa_linux_read(int group_fd, uint64_t device, uint64_t inode, int registry,
                  struct pa_linux_counter *out)
{
    unsigned char buf[STAT_BYTES + 1];
    struct stat st;
    struct pa_linux_counter result;
    size_t used = 0;
    int fd, status;
    if (!out || group_fd < 0 || inode == 0 ||
        registry < PA_LINUX_BASIC || registry > PA_LINUX_CFS_BURST)
        return PA_LINUX_INVALID;
    status = identity(group_fd, device, inode);
    if (status != PA_LINUX_OK)
        return status;
    fd = openat(group_fd, "cpu.stat", O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0)
        return PA_LINUX_IO;
    status = PA_LINUX_IO;
    if (fstat(fd, &st) != 0)
        goto done;
    if (!S_ISREG(st.st_mode) || (uint64_t)st.st_dev != device) {
        status = PA_LINUX_IDENTITY;
        goto done;
    }
    while (used < sizeof(buf)) {
        size_t remaining = sizeof(buf) - used;
        ssize_t n = read(fd, buf + used, remaining > STAT_BYTES ? STAT_BYTES : remaining);
        if (n < 0)
            goto done;
        if (n == 0)
            break;
        used += (size_t)n;
    }
    if (used > STAT_BYTES) {
        status = PA_LINUX_INVALID;
        goto done;
    }
    status = identity(group_fd, device, inode);
    if (status == PA_LINUX_OK)
        status = pa_linux_parse(buf, used, registry, &result);
done:
    if (close(fd) != 0)
        status = PA_LINUX_IO;
    if (status == PA_LINUX_OK)
        *out = result;
    return status;
}

int pa_linux_order(const struct pa_linux_counter *previous,
                   const struct pa_linux_counter *current)
{
    struct pa_linux_counter a, b;
    int status;
    if (!previous || !current)
        return PA_LINUX_INVALID;
    a = *previous;
    b = *current;
    status = charge(&a);
    if (status != PA_LINUX_OK)
        return status;
    status = charge(&b);
    if (status != PA_LINUX_OK)
        return status;
    if (a.cpu_ns != previous->cpu_ns || b.cpu_ns != current->cpu_ns)
        return PA_LINUX_INVALID;
    if (b.usage_usec < a.usage_usec || b.user_usec < a.user_usec ||
        b.system_usec < a.system_usec)
        return PA_LINUX_DECREASE;
    return PA_LINUX_OK;
}

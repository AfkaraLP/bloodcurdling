/* Loaded into a tool by `mise run profile`: notes the call chain 2000 times per second of
   processor time, and writes the addresses to $SAMPLES. tool/src/inside.blood turns them into lines. */
#define _XOPEN_SOURCE 700
#define _DEFAULT_SOURCE
#define _DARWIN_C_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <sys/time.h>
#include "chain.h"

enum { DEPTH = 24, MOST = 60000 };
static uintptr_t seen[MOST][DEPTH];
static int depth[MOST];
static volatile int count;

static void note(int sig, siginfo_t *info, void *context) {
    (void)sig, (void)info;
    if (count < MOST) { depth[count] = chain(context, seen[count], DEPTH); count++; }
}
__attribute__((constructor)) static void start(void) {
    struct sigaction a = {.sa_sigaction = note, .sa_flags = SA_RESTART | SA_SIGINFO};
    sigaction(SIGPROF, &a, 0);
    struct itimerval t = {{0, 500}, {0, 500}};
    setitimer(ITIMER_PROF, &t, 0);
}
__attribute__((destructor)) static void finish(void) {
    struct itimerval off = {{0, 0}, {0, 0}};
    setitimer(ITIMER_PROF, &off, 0);
    const char *path = getenv("SAMPLES");
    FILE *f = path ? fopen(path, "w") : 0;
    if (!f) return;
    for (int i = 0; i < count; i++) {
        for (int k = 0; k < depth[i]; k++) fprintf(f, "0x%lx ", (unsigned long)seen[i][k]);
        fputc('\n', f);
    }
    fclose(f);
}

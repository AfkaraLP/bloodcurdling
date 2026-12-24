/* Loaded into a tool by `mise run profile`: notes the call chain 2000 times per second of
   processor time, and writes the addresses to $SAMPLES. scripts/dev.py turns them into lines. */
#include <execinfo.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/time.h>

enum { DEPTH = 24, MOST = 60000 };
static void *seen[MOST][DEPTH];
static int depth[MOST];
static volatile int count;

static void note(int sig) {
    (void)sig;
    if (count < MOST) { depth[count] = backtrace(seen[count], DEPTH); count++; }
}
__attribute__((constructor)) static void start(void) {
    void *warm[2];
    backtrace(warm, 2); /* loads what it needs now, rather than inside the signal */
    struct sigaction a = {.sa_handler = note, .sa_flags = SA_RESTART};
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
    /* The first two are this handler and the kernel's way back out of it. */
    for (int i = 0; i < count; i++) {
        for (int k = 2; k < depth[i]; k++) fprintf(f, "%p ", seen[i][k]);
        fputc('\n', f);
    }
    fclose(f);
}

/* Loaded into a tool by `mise run why` when a sound isn't a number. The tool has the processor stop
   at the first division by zero and the like, and this says where that was, in the same words as a
   trap's backtrace. scripts/dev.py turns the addresses into lines. */
#include <execinfo.h>
#include <signal.h>
#include <stdio.h>
#include <unistd.h>

static void say(int sig) {
    (void)sig;
    void *seen[32];
    int n = backtrace(seen, 32);
    /* The first two are this handler and the kernel's way back out of it. The third is the very
       instruction, and the rest are return addresses, which are one past their call. */
    for (int k = 2; k < n; k++) dprintf(2, "#%d 0x%lx\n", k - 2, (unsigned long)seen[k] + (k == 2));
    _exit(3);
}
__attribute__((constructor)) static void start(void) {
    void *warm[2];
    backtrace(warm, 2); /* loads what it needs now, rather than inside the signal */
    struct sigaction a = {.sa_handler = say};
    sigaction(SIGFPE, &a, 0);
}

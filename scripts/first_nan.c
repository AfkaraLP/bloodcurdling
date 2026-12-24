/* Loaded into a tool by `mise run why` when a sound isn't a number. The tool has the processor stop
   at the first division by zero and the like, and this says where that was, in the same words as a
   trap's backtrace. tool/src/inside.blood turns the addresses into lines. On a Mac it also says how far the
   program is from where its file would have it, which goes for a trap's own backtrace too. */
#define _XOPEN_SOURCE 700
#define _DEFAULT_SOURCE
#define _DARWIN_C_SOURCE
#include <stdio.h>
#include <unistd.h>
#include "chain.h"

static uintptr_t slide(void) {
#ifdef __APPLE__
    return (uintptr_t)_dyld_get_image_vmaddr_slide(program);
#else
    return 0;
#endif
}
static void say(int sig, siginfo_t *info, void *context) {
    (void)sig, (void)info;
    uintptr_t seen[32];
    int n = chain(context, seen, 32);
    /* As if the first were a return address too. */
    for (int k = 0; k < n; k++) if (seen[k]) dprintf(2, "#%d 0x%lx\n", k, (unsigned long)(seen[k] + slide()) + (k == 0));
    _exit(3);
}
__attribute__((constructor)) static void start(void) {
    struct sigaction a = {.sa_sigaction = say, .sa_flags = SA_SIGINFO};
    dprintf(2, "slide %ld\n", (long)slide());
    sigaction(SIGFPE, &a, 0);
    sigaction(SIGILL, &a, 0); /* what Apple's processors call it */
}

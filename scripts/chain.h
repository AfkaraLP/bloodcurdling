/* Who called whom at the moment a signal came, for sampler.c and first_nan.c. The first address is
   the instruction that ran, and the rest are return addresses, which are one past their call. */
#include <signal.h>
#include <stdint.h>
#include <ucontext.h>
#ifdef __APPLE__
#include <mach-o/dyld.h>
#include <mach-o/loader.h>
/* Which of the loaded files is the program. This library comes before it. */
static uint32_t program;
__attribute__((constructor(101))) static void find_program(void) {
    for (uint32_t k = 0; k < _dyld_image_count(); k++) if (_dyld_get_image_header(k)->filetype == MH_EXECUTE) program = k;
}
/* Frame pointers lead the way. Addresses are as they are in the file, or 0 for a system library's. */
__attribute__((noinline)) static int chain(void *context, uintptr_t *to, int most) {
    const ucontext_t *c = context;
    uintptr_t slide = (uintptr_t)_dyld_get_image_vmaddr_slide(program), start = (uintptr_t)_dyld_get_image_header(program);
    uintptr_t at = c->uc_mcontext->__ss.__pc, back = c->uc_mcontext->__ss.__lr, *frame = (uintptr_t *)c->uc_mcontext->__ss.__fp;
    int n = 0;
#define KEEP(a) { uintptr_t x = (a) & 0x7fffffffffffull; to[n++] = x >= start && x - start < 1u << 28 ? x - slide : 0; }
    KEEP(at) KEEP(back)
    while (n < most && frame && !((uintptr_t)frame & 7) && frame[1]) {
        KEEP(frame[1])
        uintptr_t *next = (uintptr_t *)frame[0];
        if (next <= frame || next - frame > 1 << 20) break;
        frame = next;
    }
    return n;
}
#else
#include <execinfo.h>
__attribute__((noinline)) static int chain(void *context, uintptr_t *to, int most) {
    void *seen[66];
    (void)context;
    int n = backtrace(seen, most + 3), out = 0;
    /* The first three are this, the handler and the kernel's way back out of it. */
    for (int k = 3; k < n; k++) to[out++] = (uintptr_t)seen[k];
    return out;
}
__attribute__((constructor)) static void warm(void) { void *two[2]; backtrace(two, 2); } /* loads what it needs now, rather than inside the signal */
#endif

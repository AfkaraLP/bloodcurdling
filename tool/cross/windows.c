/* What Microsoft's compiler links into every DLL, for a plugin that is built without it. Everything else a
   plugin calls comes with Windows 10 and later, and is listed in the .def files beside this. */
typedef unsigned long long word;
typedef __builtin_va_list list;
int _fltused = 0x9875;

/* Where Windows finds what each thread has of its own. */
unsigned _tls_index;
#pragma section(".tls", read, write)
#pragma section(".tls$ZZZ", read, write)
#pragma section(".CRT$XLA", read)
#pragma section(".CRT$XLZ", read)
#pragma section(".rdata$T", read)
__declspec(allocate(".tls")) char _tls_start = 0;
__declspec(allocate(".tls$ZZZ")) char _tls_end = 0;
__declspec(allocate(".CRT$XLA")) void *const first_callback = 0;
__declspec(allocate(".CRT$XLZ")) void *const last_callback = 0;
struct directory { void *start, *end; unsigned *index; void *const *callbacks; unsigned zeros, how; };
__declspec(allocate(".rdata$T")) const struct directory _tls_used = { &_tls_start, &_tls_end, &_tls_index, &first_callback + 1, 0, 0 };
#pragma comment(linker, "/include:_tls_used")

/* What has to run before anything else does, in the order of the letters. */
typedef void (*start)(void);
#pragma section(".CRT$XIA", read)
#pragma section(".CRT$XCZ", read)
__declspec(allocate(".CRT$XIA")) const start first_start = 0;
__declspec(allocate(".CRT$XCZ")) const start last_start = 0;
int _DllMainCRTStartup(void *library, unsigned why, void *how) {
    if (why == 1) for (const start *f = &first_start; f < &last_start; f++) if (*f) (*f)();
    return 1;
}

/* These are only in Microsoft's headers. */
__declspec(dllimport) void *__acrt_iob_func(unsigned);
__declspec(dllimport) int __stdio_common_vfprintf(word, void *, const char *, void *, list);
__declspec(dllimport) int __stdio_common_vsprintf(word, char *, word, const char *, void *, list);
int vsnprintf(char *to, word room, const char *text, list all) {
    int n = __stdio_common_vsprintf(2, to, room, text, 0, all); /* 2: says how long it would be, as the standard has it */
    return n < 0 ? -1 : n;
}
int snprintf(char *to, word room, const char *text, ...) {
    list all; __builtin_va_start(all, text);
    int n = vsnprintf(to, room, text, all);
    __builtin_va_end(all); return n;
}
#pragma clang diagnostic ignored "-Wbuiltin-requires-header"
int fprintf(void *file, const char *text, ...) {
    list all; __builtin_va_start(all, text);
    int n = __stdio_common_vfprintf(0, file, text, 0, all);
    __builtin_va_end(all); return n;
}
int printf(const char *text, ...) {
    list all; __builtin_va_start(all, text);
    int n = __stdio_common_vfprintf(0, __acrt_iob_func(1), text, 0, all);
    __builtin_va_end(all); return n;
}

/* `_setjmp` has to see its caller's stack, so it can only be a jump. `__chkstk` touches a large stack frame
   page by page, rax bytes of it, and changes no register. */
__asm__(
    ".globl _setjmp\n_setjmp:\n  jmpq *__imp___intrinsic_setjmp(%rip)\n"
    ".globl __chkstk\n__chkstk:\n"
    "  pushq %rcx\n  pushq %rax\n  cmpq $4096, %rax\n  leaq 24(%rsp), %rcx\n  jb 2f\n"
    "1: subq $4096, %rcx\n  testb %cl, (%rcx)\n  subq $4096, %rax\n  cmpq $4096, %rax\n  ja 1b\n"
    "2: subq %rax, %rcx\n  testb %cl, (%rcx)\n  popq %rax\n  popq %rcx\n  retq\n");

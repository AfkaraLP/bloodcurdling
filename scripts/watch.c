/* What sampler.c and first_nan.c do on the other systems. Windows can't load a library
   into a program from outside, so this one starts the tool and watches it as a debugger does.

       watch samples FILE tool.exe ARGS   the call chain, a thousand times a second
       watch nan tool.exe ARGS            where the first division by zero and the like was, and how
                                          far the program is from where its file would have it

   The samples are addresses as they are in the file. The first of a chain is the instruction that ran, and the
   rest are return addresses. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <dbghelp.h>
#include <mmsystem.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { DEPTH = 24 };
static HANDLE process;
static DWORD64 base, size, wanted;

/* Where the program would like to be, which is what its symbols go by. */
static DWORD64 wanted_base(const char *exe) {
    unsigned char head[4096] = {0};
    FILE *f = fopen(exe, "rb");
    if (!f || !fread(head, 1, sizeof head, f)) return 0;
    fclose(f);
    const IMAGE_NT_HEADERS64 *nt = (void *)(head + ((IMAGE_DOS_HEADER *)head)->e_lfanew);
    size = nt->OptionalHeader.SizeOfImage;
    return nt->OptionalHeader.ImageBase;
}
static int chain(HANDLE thread, DWORD64 *to) {
    CONTEXT c = {.ContextFlags = CONTEXT_FULL};
    if (!GetThreadContext(thread, &c)) return 0;
    STACKFRAME64 f = {.AddrPC = {.Offset = c.Rip, .Mode = AddrModeFlat}, .AddrFrame = {.Offset = c.Rbp, .Mode = AddrModeFlat}, .AddrStack = {.Offset = c.Rsp, .Mode = AddrModeFlat}};
    int n = 0;
    while (n < DEPTH && StackWalk64(IMAGE_FILE_MACHINE_AMD64, process, thread, &f, &c, 0, SymFunctionTableAccess64, SymGetModuleBase64, 0) && f.AddrPC.Offset)
        to[n++] = f.AddrPC.Offset - base < size ? f.AddrPC.Offset - base + wanted : 0;
    return n;
}
/* The command line as it came, past our own words. */
static char *rest(int skip) {
    char *s = GetCommandLineA();
    for (; skip >= 0; skip--) {
        int quoted = 0;
        for (; *s && (quoted || *s != ' '); s++) if (*s == '"') quoted = !quoted;
        while (*s == ' ') s++;
    }
    return s;
}

int main(int argc, char **argv) {
    if (argc < 3) return 2;
    int sampling = !strcmp(argv[1], "samples");
    const char *exe = argv[sampling ? 3 : 2];
    wanted = wanted_base(exe);
    STARTUPINFOA start = {.cb = sizeof start};
    PROCESS_INFORMATION p;
    if (!CreateProcessA(0, rest(sampling ? 2 : 1), 0, 0, TRUE, DEBUG_ONLY_THIS_PROCESS, 0, 0, &start, &p)) { fprintf(stderr, "can't start %s\n", exe); return 1; }
    process = p.hProcess;
    FILE *out = sampling ? fopen(argv[2], "w") : 0;
    DWORD64 seen[DEPTH];
    int ready = 0;
    timeBeginPeriod(1);
    for (;;) {
        DEBUG_EVENT e;
        if (!WaitForDebugEvent(&e, sampling && ready ? 1 : INFINITE)) {
            /* Nothing happened for a millisecond. */
            if (SuspendThread(p.hThread) == (DWORD)-1) continue;
            int n = chain(p.hThread, seen);
            ResumeThread(p.hThread);
            for (int k = 0; k < n; k++) fprintf(out, "0x%llx ", seen[k]);
            fputc('\n', out);
            continue;
        }
        DWORD answer = DBG_CONTINUE;
        if (e.dwDebugEventCode == CREATE_PROCESS_DEBUG_EVENT) {
            base = (DWORD64)e.u.CreateProcessInfo.lpBaseOfImage;
            if (!sampling) fprintf(stderr, "slide %lld\n", (long long)(base - wanted));
        }
        if (e.dwDebugEventCode == EXCEPTION_DEBUG_EVENT) {
            DWORD code = e.u.Exception.ExceptionRecord.ExceptionCode;
            if (code == EXCEPTION_BREAKPOINT && !ready) { SymInitialize(process, 0, TRUE); ready = 1; }
            else answer = DBG_EXCEPTION_NOT_HANDLED;
            /* What the processor's vector instructions report comes as the last two. */
            if (!sampling && ((code >= EXCEPTION_FLT_DENORMAL_OPERAND && code <= EXCEPTION_FLT_UNDERFLOW) || code == 0xC00002B4 || code == 0xC00002B5)) {
                HANDLE t = OpenThread(THREAD_ALL_ACCESS, FALSE, e.dwThreadId);
                int n = chain(t, seen);
                for (int k = 0; k < n; k++) if (seen[k]) fprintf(stderr, "#%d 0x%llx\n", k, seen[k] - wanted + base + (k == 0));
                TerminateProcess(process, 3);
                return 3;
            }
        }
        if (e.dwDebugEventCode == EXIT_PROCESS_DEBUG_EVENT) {
            if (out) fclose(out);
            DWORD how = e.u.ExitProcess.dwExitCode;
            ContinueDebugEvent(e.dwProcessId, e.dwThreadId, DBG_CONTINUE);
            return (int)how;
        }
        ContinueDebugEvent(e.dwProcessId, e.dwThreadId, answer);
    }
}

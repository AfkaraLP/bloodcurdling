/* Blood tidies up after each of the host's threads when that thread ends. A host may let go of a
   plugin before then, and the system would call code that is gone. So the plugin's code stays in
   memory until the host itself ends. */
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
void vst_stay_loaded(void) {
    HMODULE self;
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_PIN | GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, (LPCWSTR)(void *)vst_stay_loaded, &self);
}
#else
#define _GNU_SOURCE
#include <dlfcn.h>
void vst_stay_loaded(void) {
    Dl_info self;
    if (dladdr((void *)vst_stay_loaded, &self) && self.dli_fname) dlopen(self.dli_fname, RTLD_NOW | RTLD_NOLOAD | RTLD_NODELETE);
}
#endif

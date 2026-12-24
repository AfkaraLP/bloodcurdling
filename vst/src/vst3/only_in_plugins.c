/* A finished plugin has these three, and its own win over the ones here. Tests and tools have no host
   that could call them, but the linkers of macOS and Windows want to know where they are. */
__attribute__((weak)) unsigned long long vst_plugin(void) { return 0; }
__attribute__((weak)) unsigned blood_last_trap_code(void) { return 0; }
__attribute__((weak)) const char *blood_last_trap_msg(void) { return 0; }

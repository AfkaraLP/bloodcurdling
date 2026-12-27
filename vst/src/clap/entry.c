/* What a CLAP host looks for in the file is a struct, and Blood exports only functions and numbers. So the struct is
   here, and all it leads to is in `factory.blood`. Tests and tools don't have that function, but nor do they have
   a host that would call it: a plugin's own wins over this weak one. */
__attribute__((weak)) const void *vst_clap_factory(const char *id) { return 0; }
static _Bool init(const char *path) { return 1; }
static void deinit(void) {}

#ifdef _WIN32
__declspec(dllexport)
#else
__attribute__((visibility("default")))
#endif
extern const struct { unsigned version[3]; _Bool (*init)(const char *); void (*deinit)(void); const void *(*factory)(const char *); } clap_entry;
const __typeof__(clap_entry) clap_entry = { { 1, 2, 7 }, init, deinit, vst_clap_factory };

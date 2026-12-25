/* What a C library puts into every library that is linked with it, for a plugin that is built without one. */
#define OWN __attribute__((visibility("hidden")))
OWN void *__dso_handle = &__dso_handle;
int __cxa_atexit(void (*)(void *), void *, void *);
void __cxa_finalize(void *);
int __register_atfork(void (*)(void), void (*)(void), void (*)(void), void *);

OWN int atexit(void (*f)(void)) { return __cxa_atexit((void (*)(void *))f, 0, &__dso_handle); }
OWN int pthread_atfork(void (*before)(void), void (*parent)(void), void (*child)(void)) {
    return __register_atfork(before, parent, child, &__dso_handle);
}
/* When the host lets go of the plugin. */
__attribute__((destructor)) static void leave(void) { __cxa_finalize(&__dso_handle); }

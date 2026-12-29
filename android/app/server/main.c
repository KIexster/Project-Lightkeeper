// The offline server on the phone: Python and the server's files, in a process of their own (its network must not go through the
// stand-ins of liblightkeeper.so)
#include <Python.h>
#include <fcntl.h>
#include <stdio.h>
#include <sys/stat.h>
#include <unistd.h>

// lib: the zip with Python's own modules; dir: the folder with phone.py, server/ and runtime/
static int serve(const char *lib, const char *dir, int port) {
    if (chdir(dir)) return 100;
    // A second start in the same process does not happen: the service ends its process when the server ends.
    struct stat st;
    if (!stat("runtime/server.log", &st) && st.st_size > 4 << 20) rename("runtime/server.log", "runtime/server.old.log");
    int out = open("runtime/server.out.txt", O_WRONLY | O_CREAT | O_TRUNC | O_APPEND, 0600);
    if (out >= 0) { dup2(out, 1); dup2(out, 2); if (out > 2) close(out); }
    PyPreConfig pre;
    PyPreConfig_InitIsolatedConfig(&pre);
    pre.utf8_mode = 1;
    PyStatus s = Py_PreInitialize(&pre);
    PyConfig c;
    PyConfig_InitIsolatedConfig(&c);
    char number[16];
    snprintf(number, sizeof number, "%d", port);
    char *args[] = { "phone.py", "--port", number };
    c.parse_argv = 0;
    c.write_bytecode = 1;
    c.install_signal_handlers = 0;
    c.module_search_paths_set = 1;
    if (!PyStatus_Exception(s)) s = PyConfig_SetBytesArgv(&c, 3, args);
    wchar_t *path = Py_DecodeLocale(lib, NULL);
    if (!PyStatus_Exception(s)) s = PyWideStringList_Append(&c.module_search_paths, path);
    if (!PyStatus_Exception(s)) s = PyConfig_SetString(&c, &c.home, path);
    if (!PyStatus_Exception(s)) s = PyConfig_SetString(&c, &c.executable, L"lightkeeper")  /* not empty: Python would send its output to the system log */;
    if (!PyStatus_Exception(s)) s = Py_InitializeFromConfig(&c);
    PyConfig_Clear(&c);
    PyMem_RawFree(path);
    if (PyStatus_Exception(s)) { fprintf(stderr, "Python: %s\n", s.err_msg ? s.err_msg : "?"); fflush(stderr); return 101; }
    FILE *f = fopen("phone.py", "r");
    if (!f) return 102;
    return PyRun_SimpleFileEx(f, "phone.py", 1) ? 103 : 0;
}
#ifdef PROGRAM
int main(int n, char **a) { return n < 4 ? 1 : serve(a[1], a[2], atoi(a[3])); }
#else
#include <jni.h>
JNIEXPORT jint JNICALL Java_lightkeeper_android_Server_serve(JNIEnv *e, jclass c, jstring lib, jstring dir, jint port) {
    const char *l = (*e)->GetStringUTFChars(e, lib, 0), *d = (*e)->GetStringUTFChars(e, dir, 0);
    return serve(l, d, port);
}
#endif

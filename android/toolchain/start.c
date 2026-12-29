#include <stdlib.h>
#include <stdint.h>
struct s { void (**p)(void); void (**i)(void); void (**f)(void); void (**x)(void); };
void __libc_init(void *raw, void (*onexit)(void), int (*slingshot)(int, char **, char **), const struct s *st) __attribute__((noreturn));
int main(int, char **, char **);
static void (*none[2])(void) = { (void (*)(void))-1, 0 };
__attribute__((used, visibility("hidden"))) void start_c(void *raw) { static struct s st; st.p = st.i = st.f = none; __libc_init(raw, 0, main, &st); }
#if defined(__aarch64__)
__asm__(".globl _start\n_start: mov x29, #0\n mov x30, #0\n mov x0, sp\n b start_c\n");
#else
__asm__(".globl _start\n_start: xor %ebp, %ebp\n mov %rsp, %rdi\n and $-16, %rsp\n call start_c\n");
#endif

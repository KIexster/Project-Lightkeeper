/* Microsoft's stdlib.h gives C programs min and max; mingw's does not. */
#ifndef __cplusplus
#include <stdlib.h>
#ifndef min
#define min(a, b) (((a) < (b)) ? (a) : (b))
#endif
#ifndef max
#define max(a, b) (((a) > (b)) ? (a) : (b))
#endif
#endif

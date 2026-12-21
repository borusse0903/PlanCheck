/* Standalone measurement, never loaded by the application.
 * Receive PDFium functions from the same Python process that owns the page.
 * Work in root object coordinates. No PDF handles survive a call. */
#include <stdint.h>
#include <stddef.h>
#ifdef _WIN32
#define API __declspec(dllexport)
#else
#define API
#endif
typedef void *(*Get)(void *, int);
typedef int (*Count)(void *);
typedef int (*ReadPoint)(void *, float *, float *);
typedef struct { int32_t object, segment, type, close; float x,y; } Point;
API int scan_paths(void *page, int start, int end, Point *out, int capacity,
                   Get object, Count type, Count count, Get segment,
                   Count kind, Count closed, ReadPoint read_point) {
    int used = 0;
    for (int i = start; i < end; i++) {
        void *obj = object(page,i);
        if (!obj) return -1;
        if (type(obj) != 2) continue;
        int n = count(obj);
        if (n < 0 || n > capacity-used) return -2;
        for (int j = 0; j < n; j++) {
            void *s = segment(obj,j);
            Point *p = out + used++;
            if (!s || !read_point(s,&p->x,&p->y)) return -3;
            p->object = i;
            p->segment = j;
            p->type = kind(s);
            p->close = !!closed(s);
        }
    }
    return used;
}

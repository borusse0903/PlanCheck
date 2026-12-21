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

/* Metadata for root paths, using PDFium's six-float FS_MATRIX layout.
 * The caller supplies one record per possible root, never retained. */
typedef struct { float a,b,c,d,e,f; } Matrix;
typedef struct {
    int32_t object, segments, marks, fill, stroke;
    float left, bottom, right, top, width;
    Matrix matrix;
} Header;
typedef int (*Bounds)(void *, float *, float *, float *, float *);
typedef int (*Mode)(void *, int *, int *);
typedef int (*Width)(void *, float *);
typedef int (*Transform)(void *, Matrix *);

API int scan_headers(void *page, int start, int end, Header *out, int capacity,
                     Get object, Count type, Count count, Count marks,
                     Mode mode, Bounds bounds, Width width, Transform matrix) {
    if (!page || !out || start < 0 || end < start || end-start > capacity)
        return -1;
    int used = 0;
    for (int i = start; i < end; i++) {
        void *obj = object(page,i);
        if (!obj) return -2;
        if (type(obj) != 2) continue;
        Header *h = out + used++;
        h->object = i;
        h->segments = count(obj);
        h->marks = marks(obj);
        if (h->segments < 0 || h->marks < 0 ||
            !mode(obj,&h->fill,&h->stroke) ||
            !bounds(obj,&h->left,&h->bottom,&h->right,&h->top) ||
            !width(obj,&h->width) || !matrix(obj,&h->matrix)) return -3;
    }
    return used;
}

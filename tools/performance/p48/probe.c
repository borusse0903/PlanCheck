/* Private preview acceleration. Build explicitly for a trusted 64-bit host.
   Use only public PDFium functions supplied by the owning Python binding. */
#include <stdint.h>
#include <stddef.h>
#ifdef _WIN32
#define API __declspec(dllexport)
#else
#define API
#endif
typedef void *(*get_fn)(void *, int);
typedef int (*type_fn)(void *);
typedef int (*bounds_fn)(void *,float *,float *,float *,float *);
typedef int (*mode_fn)(void *,int *,int *);

API int pc_candidates(void *page,int n,int path,double x0,double y0,double x1,double y1,
                      get_fn get,type_fn type,bounds_fn bounds,mode_fn mode,int *out) {
    int count=0;
    for(int i=0;i<n;++i) {
        void *obj=get(page,i);
        float a,b,c,d;
        int fill,stroke;
        if(!obj) return -1;
        if(type(obj)!=path) continue;
        if(!bounds(obj,&a,&b,&c,&d)) return -1;
        if(x0<a && a<=c && c<x1 && y0<b && b<=d && d<y1) continue;
        if(!mode(obj,&fill,&stroke)) return -1;
        if(!fill && stroke) out[count++]=i;
    }
    return count;
}

static int space(unsigned char c) {
    return c==0 || c==9 || c==10 || c==12 || c==13 || c==32;
}

/* Return -1 on complex syntax. Never expose a partial result. */
API int pc_offsets(const unsigned char *p,int n,int *out,int capacity) {
    int count=0,start=0;
    for(int i=0;i<n;++i) {
        unsigned char c=p[i];
        if(c=='%') {
            while(i+1<n && p[i+1]!=10 && p[i+1]!=13) ++i;
            start=i+1;
        } else if(c=='(') {
            for(++i;i<n && p[i]!=')';++i) {
                if(p[i]=='(') return -1;
                if(p[i]==92) ++i;
            }
            if(i>=n) return -1;
            start=i+1;
        } else if(c==')'||c=='<'||c=='>'||c=='['||c==']'||c=='{'||c=='}'||
                  (c=='B' && i+1<n && p[i+1]=='I')) return -1;
        else if((c=='s'||c=='S') && (i+1==n || space(p[i+1])) && i>start && space(p[i-1])) {
            int k=i-1;
            while(k>start && space(p[k])) --k;
            if(k<=start) continue;
            unsigned char op=p[k];
            if(op=='e' && p[k-1]=='r') --k;
            else if(op!='m'&&op!='l'&&op!='c'&&op!='h'&&op!='v'&&op!='y') continue;
            if(k>start && space(p[k-1])) {
                if(count>=capacity) return -1;
                out[count++]=i;
            }
        }
    }
    return count;
}

/* Mask the same flat strings and comments as the Python reference scanner. */
API int pc_mask(unsigned char *p,int n) {
    for(int i=0;i<n;++i) {
        unsigned char c=p[i];
        if(c=='%') {
            p[i]=' ';
            while(i+1<n && p[i+1]!=10 && p[i+1]!=13) p[++i]=' ';
        } else if(c=='(') {
            p[i]='!';
            for(++i;i<n && p[i]!=')';++i) {
                if(p[i]=='(') return 0;
                if(p[i]==92) {
                    p[i++]='!';
                    if(i>=n) return 0;
                }
                p[i]='!';
            }
            if(i>=n) return 0;
            p[i]='!';
        } else if(c==')'||c=='<'||c=='>'||c=='['||c==']'||c=='{'||c=='}'||
                  (c=='B' && i+1<n && p[i+1]=='I')) return 0;
    }
    return 1;
}

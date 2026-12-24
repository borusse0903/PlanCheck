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

/* P49: pair root strokes with a restricted, whitespace-delimited stream.
   No forms are descended into. Every source S consumes exactly one root
   stroke. Cross-check endpoints against the untransformed PDFium path. */
#include <math.h>
#include <string.h>
typedef int (*count_fn)(void *);
typedef int (*point_fn)(void *,float *,float *);
static int number(const unsigned char *p,int n,double *v) {
    double x=0,div=1;
    int sign=1,dot=0,digits=0;
    if(n>48) return 0;
    if(*p=='-'||*p=='+') {if(*p=='-')sign=-1; ++p; --n;}
    for(int k=0;k<n;++k) {
        if(p[k]=='.' && !dot) {dot=1;continue;}
        if(p[k]<'0'||p[k]>'9') return 0;
        x=x*10+(p[k]-'0'); ++digits;
        if(dot) div*=10;
    }
    *v=sign*x/div;
    return digits>0 && fabs(*v)<=1e8;
}
static int same(double a,float b) {
    return isfinite(b) && fabs(a-b)<=0.00001+fabs(a)*0.0000005;
}
API int pc_revision(void) {return 49;}
API int pc_pair(const unsigned char *p,int n,void *page,int count,int path,
                get_fn get,type_fn type,mode_fn mode,count_fn segments,
                get_fn segment,point_fn point,int *offsets,int *starts) {
    int pos=0,idx=0,begin=-1,argc=0,depth=0,oc=0,bt=0,matched=0;
    double args[8],x=0,y=0,u=0,v=0;
    while(pos<n) {
        if(space(p[pos])) {++pos;continue;}
        int start=pos;
        while(pos<n && !space(p[pos])) ++pos;
        const unsigned char *t=p+start;
        int len=pos-start;
#define IS(a) (len==(int)sizeof(a)-1 && !memcmp(t,a,sizeof(a)-1))
        if(*t=='/' || *t=='!') {
            if(begin>=0 || argc) return -1;
            for(int j=1;j<len;++j)
                if(t[j]=='/' || (t[0]=='/' && t[j]=='!') || (t[0]=='!' && t[j]!='!')) return -1;
            continue;
        }
        if((*t>='0'&&*t<='9')||*t=='-'||*t=='+'||*t=='.') {
            if(argc>=8 || !number(t,len,&args[argc])) return -2;
            ++argc;continue;
        }
        if(IS("m")||IS("l")||IS("c")) {
            if(bt || argc!=(IS("c")?6:2))return -3;
            u=args[argc-2];v=args[argc-1];
            if(begin<0) {
                if(!IS("m"))return -4;
                begin=start;
                for(int k=0;k<2;++k) {
                    while(begin>0 && space(p[begin-1])) --begin;
                    while(begin>0 && !space(p[begin-1])) --begin;
                }
                x=u;y=v;
            }
        } else if(IS("S")) {
            if(begin<0||argc||bt)return -5;
            void *obj=NULL;
            while(idx<count) {
                obj=get(page,idx++);
                if(!obj)return -6;
                if(type(obj)==path) {
                    int fill,stroke;
                    if(!mode(obj,&fill,&stroke))return -7;
                    if(stroke && !fill)break;
                }
                obj=NULL;
            }
            if(!obj)return -8;
            int size=segments(obj);
            if(size<2)return -9;
            void *a=segment(obj,0), *b=segment(obj,size-1);
            float ax,ay,bx,by;
            if(!a||!b||!point(a,&ax,&ay)||!point(b,&bx,&by))return -10;
            if(!same(x,ax)||!same(y,ay)||!same(u,bx)||!same(v,by))return -11;
            offsets[idx-1]=start;starts[idx-1]=begin;begin=-1;++matched;
        } else if(IS("n")||IS("f*")||IS("f")) {
            if(argc || bt)return -12;
            begin=-1;
        } else if(IS("W*")||IS("W")) {
            if(begin<0 || argc)return -13;
        } else {
            if(begin>=0)return -14;
            if(IS("q")) ++depth;
            else if(IS("Q")) {if(--depth<0)return -15;}
            else if(IS("BDC")) {if(++oc>1)return -16;}
            else if(IS("EMC")) {if(--oc<0)return -17;}
            else if(IS("BT")) {if(++bt>1)return -18;}
            else if(IS("ET")) {if(--bt<0)return -19;}
            else if(!(IS("cm")||IS("w")||IS("RG")||IS("G")||IS("rg")||IS("g")||
                     IS("gs")||IS("scn")||IS("cs")||IS("Tc")||IS("Tz")||IS("Tf")||
                     IS("Tm")||IS("Tj")||IS("Td")||IS("Do")||IS("J")||IS("j")))return -20;
        }
        argc=0;
#undef IS
    }
    while(idx<count) {
        void *obj=get(page,idx++);
        if(!obj)return -21;
        if(type(obj)==path) {
            int fill,stroke;
            if(!mode(obj,&fill,&stroke)||(stroke&&!fill))return -22;
        }
    }
    return (depth||oc||bt||argc||begin>=0)?-23:matched;
}

typedef struct {float a,b,c,d,e,f;} matrix_t;
typedef int (*matrix_fn)(void *, matrix_t *);
/* One transition per path, retaining Python's exact transform and side rules. */
API int pc_lines(void *obj,count_fn count,get_fn segment,type_fn type,point_fn point,
                 type_fn close_path,matrix_fn matrix,int move,int line,int curve,
                 double *out,int capacity) {
    int n=count(obj),used=0,active=0;
    matrix_t m;
    if(n<0||n>capacity/2||!matrix(obj,&m))return -1;
    double x=0,y=0,sx=0,sy=0;
    for(int i=0;i<n;++i) {
        void *seg=segment(obj,i);
        if(!seg)return -1;
        int kind=type(seg);
        if(kind==curve)return 0;
        float u,v;
        if(!point(seg,&u,&v))return -1;
        double a=m.a*(double)u+m.c*(double)v+m.e;
        double b=m.b*(double)u+m.d*(double)v+m.f;
        if(kind==move){sx=x=a;sy=y=b;active=1;}
        else if(kind==line && active) {
            out[used++]=x;out[used++]=y;out[used++]=a;out[used++]=b;
            x=a;y=b;
            if(close_path(seg)){
                out[used++]=x;out[used++]=y;out[used++]=sx;out[used++]=sy;
                x=sx;y=sy;
            }
        } else return -1;
    }
    return used/4;
}

/* P4101. Read a restricted stream after pc_mask. Return only complete
   pattern paint ranges, never a partial answer on unsupported syntax. */
API int pc_fills(const unsigned char *p,int n,int *out,int capacity) {
    int pos=0,depth=0,stack[64],safe=1,used=0,first=-1,argc=0;
    int path=-1,name=-1,end=-1,selected=0,bt=0;
    while(pos<n){
        if(space(p[pos])) {++pos;continue;}
        int start=pos;
        while(pos<n && !space(p[pos])) ++pos;
        const unsigned char *t=p+start;
        int len=pos-start;
#define IS(a) (len==(int)sizeof(a)-1 && !memcmp(t,a,sizeof(a)-1))
        if(*t=='/' || *t=='!'){
            if(path>=0) return -1;
            for(int j=1;j<len;++j)
                if(t[j]=='/' || (t[0]=='/' && t[j]=='!') || (t[0]=='!' && t[j]!='!'))return -1;
            if(*t=='/'){name=start;end=pos;}
            if(++argc>8)return -1;
            continue;
        }
        if((*t>='0'&&*t<='9')||*t=='-'||*t=='+'||*t=='.'){
            double value;
            if(!argc)first=start;
            if(++argc>8||!number(t,len,&value))return -1;
            continue;
        }
        if(IS("m")||IS("l")||IS("c")){
            if(selected==2||first<0||name>=0||bt||argc!=(IS("c")?6:2))return -1;
            if(path<0){if(!IS("m"))return -1;path=first;}
        }else if(IS("f*")||IS("f")||IS("S")||IS("n")){
            if(argc||bt)return -1;
            if(selected){
                if(path<0||!(IS("f*")||IS("f"))||used>=capacity)return -1;
                out[5*used+2]=path;out[5*used+3]=pos;out[5*used+4]=safe;
                ++used;selected=2;
            }
            path=-1;
        }else if(IS("W*")||IS("W")){
            if(path<0||selected)return -1;
        }else{
            if(path>=0)return -1;
            if(IS("g")||IS("rg")||IS("cs")){
                if(selected==1)return -1;
                selected=0;
            }else if(IS("Q")){
                if(depth==0||selected==1)return -1;
                safe=stack[--depth];selected=0;
            }else if(IS("G")||IS("RG")){/* stroke colour only */}
            else if(selected)return -1;
            else if(IS("q")){if(depth>=64)return -1;stack[depth++]=safe;}
            else if(IS("cm")||IS("J")||IS("j")||IS("gs"))safe=0;
            else if(IS("scn")){
                if(bt||argc!=1||name<0||used>=capacity)return -1;
                out[5*used]=name;out[5*used+1]=end;
                selected=1;
            }else if(IS("BT")){if(++bt>1)return -1;}
            else if(IS("ET")){if(--bt<0)return -1;}
            else if(!(IS("w")||IS("RG")||IS("G")||IS("Tc")||IS("Tz")||
                     IS("Tf")||IS("Tm")||IS("Tj")||IS("Td")||IS("Do")||
                     IS("BDC")||IS("EMC")))return -1;
        }
        first=name=-1;argc=0;
#undef IS
    }
    return (depth||bt||argc||path>=0||selected==1)?-1:used;
}

typedef void *(*mark_fn)(void *,unsigned long);
typedef int (*markname_fn)(void *,unsigned short *,unsigned long,unsigned long *);
typedef int (*param_fn)(void *,const char *,unsigned short *,unsigned long,unsigned long *);

/* Runs of one unambiguous OC name. Unsupported metadata takes the existing
   Python lookup. Offsets and copied UTF-16 only, never borrowed handles. */
API int pc_roots(void *page,int from,int n,get_fn get,count_fn count,mark_fn mark,
                 markname_fn name,param_fn param,int *starts,unsigned short *names) {
    int used=0;
    for(int i=0;i<n;++i){
        void *obj=get(page,from+i);
        if(!obj)return -1;
        int m=count(obj);
        if(m<0)return -1;
        unsigned short layer[128]={0};
        int found=0;
        for(int j=0;j<m;++j){
            void *tag=mark(obj,(unsigned long)j);
            unsigned short key[64]={0};
            unsigned long size=0;
            if(!tag||!name(tag,key,sizeof(key),&size)||size>sizeof(key)||size%2)return -1;
            if(key[0]!='O'||key[1]!='C'||key[2])continue;
            for(unsigned k=3;k<size/2;++k)if(key[k])return -1;
            if(found++||!param(tag,"Name",layer,sizeof(layer),&size)||
               size>sizeof(layer)||size%2||!layer[0])return -1;
        }
        if(!used||memcmp(layer,names+128*(used-1),sizeof(layer))){
            starts[used]=i;
            memcpy(names+128*used,layer,sizeof(layer));++used;
        }
    }
    return used;
}

/* Same floor cells and exceptional overflow list as picking._cells. */
API int pc_boxes(void *page,int n,get_fn get,bounds_fn bounds,int *out) {
    for(int i=0;i<n;++i){
        void *obj=get(page,i);
        float b[4];
        if(!obj||!bounds(obj,b,b+1,b+2,b+3))return 0;
        for(int j=0;j<4;++j){
            if(!isfinite(b[j])||fabs(b[j])>1.e9)return 0;
            out[4*i+j]=(int)floor((double)b[j]/32.);
        }
    }
    return 1;
}

// Small multithreaded ray tracer: sun + sky + one bounce, normal maps, GGX highlights, shadow-catcher ground.
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#ifdef _WIN32
#define API __declspec(dllexport)
#else
#define API
#endif
typedef struct{float x,y,z;}V;
static inline V v(float x,float y,float z){V r={x,y,z};return r;}
static inline V add(V a,V b){return v(a.x+b.x,a.y+b.y,a.z+b.z);} static inline V sub(V a,V b){return v(a.x-b.x,a.y-b.y,a.z-b.z);}
static inline V mul(V a,float s){return v(a.x*s,a.y*s,a.z*s);} static inline V mm(V a,V b){return v(a.x*b.x,a.y*b.y,a.z*b.z);}
static inline float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;} static inline V cross(V a,V b){return v(a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x);}
static inline V norm(V a){float l=sqrtf(dot(a,a));return l>1e-12f?mul(a,1/l):v(0,0,1);}
typedef struct{V lo,hi;int l,n;}Node;
typedef struct{const uint8_t*a,*m,*n;int aw,ah,mw,mh,nw,nh;float cut;int twoside;float tint[3];}Mat;
static int NT;static const V*P,*N,*T,*B;static const float*UV;static const int*IX,*MI;static const Mat*MT;
static Node*nd;static int nn;static int*ord;static V*cen,*tlo,*thi;
static int AX;static int cmp(const void*a,const void*b){float d=((float*)&cen[*(int*)a])[AX]-((float*)&cen[*(int*)b])[AX];return d<0?-1:d>0;}
static void bld(int id,int s,int n){V lo=v(1e9,1e9,1e9),hi=v(-1e9,-1e9,-1e9),cl=lo,ch=hi;
 for(int i=s;i<s+n;i++){int t=ord[i];
#define M(o,f,q) o.x=f(o.x,q.x);o.y=f(o.y,q.y);o.z=f(o.z,q.z);
  M(lo,fminf,tlo[t]) M(hi,fmaxf,thi[t]) M(cl,fminf,cen[t]) M(ch,fmaxf,cen[t])}
 nd[id].lo=lo;nd[id].hi=hi;if(n<=4){nd[id].l=s;nd[id].n=n;return;}
 V e=sub(ch,cl);AX=e.x>e.y?(e.x>e.z?0:2):(e.y>e.z?1:2);qsort(ord+s,n,sizeof(int),cmp);
 // surface-area split over sorted order (16 candidates)
 int best=n/2;float bc=1e30f;for(int c=1;c<16;c++){int m=n*c/16;if(m<1||m>=n)continue;V a=v(1e9,1e9,1e9),b=v(-1e9,-1e9,-1e9),q=a,w=b;
  int st=n>4000?n/2000:1;for(int i=0;i<n;i+=st){int t=ord[s+i];if(i<m){M(a,fminf,tlo[t]) M(b,fmaxf,thi[t])}else{M(q,fminf,tlo[t]) M(w,fmaxf,thi[t])}}
  V d=sub(b,a),g=sub(w,q);float k=(d.x*d.y+d.y*d.z+d.z*d.x)*m+(g.x*g.y+g.y*g.z+g.z*g.x)*(n-m);if(k<bc){bc=k;best=m;}}
 int l=nn;nn+=2;nd[id].l=l;nd[id].n=0;bld(l,s,best);bld(l+1,s+best,n-best);}
typedef struct{float t,u,w;int tri;}Hit;
static inline float alpha(int t,float u,float w){const Mat*m=&MT[MI[t]];if(m->cut<=0)return 1;float o=1-u-w;const int*i=IX+3*t;
 float s=UV[2*i[0]]*o+UV[2*i[1]]*u+UV[2*i[2]]*w,q=UV[2*i[0]+1]*o+UV[2*i[1]+1]*u+UV[2*i[2]+1]*w;s-=floorf(s);q-=floorf(q);
 int x=(int)(s*m->aw)%m->aw,y=(int)(q*m->ah)%m->ah;return m->a[4*(y*m->aw+x)+3]/255.f>=m->cut;}
static int trace(V o,V d,float mx,Hit*h,int any){V iv=v(1/d.x,1/d.y,1/d.z);int st[64],sp=0;st[sp++]=0;h->t=mx;h->tri=-1;
 while(sp){Node*k=&nd[st[--sp]];float a=(k->lo.x-o.x)*iv.x,b=(k->hi.x-o.x)*iv.x,t0=fminf(a,b),t1=fmaxf(a,b);
  a=(k->lo.y-o.y)*iv.y;b=(k->hi.y-o.y)*iv.y;t0=fmaxf(t0,fminf(a,b));t1=fminf(t1,fmaxf(a,b));a=(k->lo.z-o.z)*iv.z;b=(k->hi.z-o.z)*iv.z;t0=fmaxf(t0,fminf(a,b));t1=fminf(t1,fmaxf(a,b));
  if(t1<fmaxf(t0,0)||t0>h->t)continue;
  if(!k->n){int l=k->l;float da=((float*)&d)[0]*(nd[l].lo.x+nd[l].hi.x-nd[l+1].lo.x-nd[l+1].hi.x)+d.y*(nd[l].lo.y+nd[l].hi.y-nd[l+1].lo.y-nd[l+1].hi.y)+d.z*(nd[l].lo.z+nd[l].hi.z-nd[l+1].lo.z-nd[l+1].hi.z);
   if(da<0){st[sp++]=l+1;st[sp++]=l;}else{st[sp++]=l;st[sp++]=l+1;}continue;}
  for(int i=0;i<k->n;i++){int t=ord[k->l+i];V p0=P[IX[3*t]],e1=sub(P[IX[3*t+1]],p0),e2=sub(P[IX[3*t+2]],p0),pv=cross(d,e2);float det=dot(e1,pv);if(fabsf(det)<1e-12f)continue;
   float id=1/det;V tv=sub(o,p0);float u=dot(tv,pv)*id;if(u<0||u>1)continue;V q=cross(tv,e1);float w=dot(d,q)*id;if(w<0||u+w>1)continue;float tt=dot(e2,q)*id;
   if(tt>1e-3f&&tt<h->t&&alpha(t,u,w)){h->t=tt;h->u=u;h->w=w;h->tri=t;if(any)return 1;}}}
 return h->tri>=0;}
static inline void bil(const uint8_t*d,int w,int h,float s,float t,float*o){s=(s-floorf(s))*w-.5f;t=(t-floorf(t))*h-.5f;int x=(int)floorf(s),y=(int)floorf(t);float fx=s-x,fy=t-y;
 int x0=(x+w)%w,x1=(x+1)%w,y0=(y+h)%h,y1=(y+1)%h;const uint8_t*a=d+4*(y0*w+x0),*b=d+4*(y0*w+x1),*c=d+4*(y1*w+x0),*e=d+4*(y1*w+x1);
 for(int i=0;i<3;i++)o[i]=((a[i]*(1-fx)+b[i]*fx)*(1-fy)+(c[i]*(1-fx)+e[i]*fx)*fy)/255.f;}
static inline float lin(float c){return c<=.04045f?c/12.92f:powf((c+.055f)/1.055f,2.4f);}
typedef struct{V p,n,g,alb;float r,m;}Surf;
static float LIFT=1;
static int NS=0;static float SY0,SDY;static const float*SL;/* waterline footprint: lo,hi x per y slice */
API void water(int n,float y0,float dy,const float*sl){NS=n;SY0=y0;SDY=dy;SL=sl;}
static int wet(V e,V d,float gz,float t){if(!NS||d.z>=0)return 0;float q=(gz-e.z)/d.z;if(q>=t)return 0;V p=add(e,mul(d,q));int i=(int)floorf((p.y-SY0)/SDY);if(i<0||i>=NS)return 1;return p.x<SL[2*i]||p.x>SL[2*i+1];}
static void surf(V o,V d,Hit*h,Surf*s){int t=h->tri;const int*i=IX+3*t;float a=1-h->u-h->w,b=h->u,c=h->w;const Mat*m=&MT[MI[t]];
 s->p=add(o,mul(d,h->t));V g=norm(cross(sub(P[i[1]],P[i[0]]),sub(P[i[2]],P[i[0]])));if(dot(g,d)>0)g=mul(g,-1);s->g=g;
 V n=norm(add(add(mul(N[i[0]],a),mul(N[i[1]],b)),mul(N[i[2]],c)));V tg=add(add(mul(T[i[0]],a),mul(T[i[1]],b)),mul(T[i[2]],c)),bt=add(add(mul(B[i[0]],a),mul(B[i[1]],b)),mul(B[i[2]],c));
 float U=UV[2*i[0]]*a+UV[2*i[1]]*b+UV[2*i[2]]*c,W=UV[2*i[0]+1]*a+UV[2*i[1]+1]*b+UV[2*i[2]+1]*c,q[3];
 if(m->n){bil(m->n,m->nw,m->nh,U,W,q);float x=q[0]*2-1,y=q[1]*2-1,z=sqrtf(fmaxf(0,1-x*x-y*y));n=norm(add(add(mul(norm(tg),x),mul(norm(bt),y)),mul(n,z)));}
 if(dot(n,g)<0)n=mul(n,-1);float dn=dot(n,d);if(dn>-.02f)n=norm(sub(n,mul(d,dn+.02f)));s->n=n;
 bil(m->a,m->aw,m->ah,U,W,q);s->alb=v(fminf(.9f,lin(q[0])*LIFT*m->tint[0]),fminf(.9f,lin(q[1])*LIFT*m->tint[1]),fminf(.9f,lin(q[2])*LIFT*m->tint[2]));
 if(m->m){bil(m->m,m->mw,m->mh,U,W,q);s->m=fminf(1,.85f*q[0]);s->r=fmaxf(.3f,.15f+.85f*q[1]);}else{s->m=0;s->r=.7f;}}
static inline uint32_t rn(uint32_t*s){uint32_t x=*s;x^=x<<13;x^=x>>17;x^=x<<5;return *s=x;} 
#define F(s) (rn(s)*2.3283064e-10f)
static V SUN,SC,SKY,HOR,GRC,RIM,RC;
static V sky(V d){if(d.z<0)return GRC;float t=powf(d.z,.55f);V c=add(mul(HOR,1-t),mul(SKY,t));
 // two broad soft boxes so metal has something to reflect
 float k=dot(d,RIM);if(k>.8f)c=add(c,mul(RC,(k-.8f)*5));return c;}
static void basis(V n,V*a,V*b){*a=norm(fabsf(n.z)<.9f?cross(n,v(0,0,1)):cross(n,v(1,0,0)));*b=cross(n,*a);}
static V cosd(V n,uint32_t*s){V a,b;basis(n,&a,&b);float r=F(s),p=6.2831853f*F(s),q=sqrtf(r);return norm(add(add(mul(a,q*cosf(p)),mul(b,q*sinf(p))),mul(n,sqrtf(1-r))));}
static V jit(V d,float k,uint32_t*s){V a,b;basis(d,&a,&b);float r=k*sqrtf(F(s)),p=6.2831853f*F(s);return norm(add(d,add(mul(a,r*cosf(p)),mul(b,r*sinf(p)))));}
static V shade(Surf*s,V d,int depth,uint32_t*r){V o=add(s->p,mul(s->g,.05f)),c=v(0,0,0);Hit h;V V_=mul(d,-1);
 V f0=add(mul(v(.04f,.04f,.04f),1-s->m),mul(add(mul(s->alb,1.6f),v(.03f,.03f,.03f)),s->m)),dif=mul(s->alb,1-.7f*s->m);float a=s->r*s->r;
 V l=jit(SUN,.045f,r);float nl=dot(s->n,l);
 if(nl>0&&dot(s->g,l)>0&&!trace(o,l,1e9,&h,1)){V H=norm(add(l,V_));float nh=fmaxf(0,dot(s->n,H)),nv=fmaxf(.02f,dot(s->n,V_)),vh=fmaxf(0,dot(V_,H)),q=nh*nh*(a*a-1)+1,D=a*a/(3.14159f*q*q),k=a/2,G=1/((nl*(1-k)+k)*(nv*(1-k)+k)*4),fr=powf(1-vh,5);
  V sp=mul(add(f0,mul(sub(v(1,1,1),f0),fr)),D*G);c=add(c,mm(SC,mul(add(mul(dif,.31831f),sp),nl)));}
 // specular reflection
 V H;{V x,y;basis(s->n,&x,&y);float u=F(r),p=6.2831853f*F(r),ct=sqrtf((1-u)/(1+(a*a-1)*u)),st=sqrtf(fmaxf(0,1-ct*ct));H=norm(add(add(mul(x,st*cosf(p)),mul(y,st*sinf(p))),mul(s->n,ct)));}
 float dh=dot(d,H);V rd=norm(sub(d,mul(H,2*dh)));if(dot(rd,s->g)>0){V e;if(trace(o,rd,1e9,&h,0)){if(depth<1){Surf q;surf(o,rd,&h,&q);e=shade(&q,rd,depth+1,r);}else e=v(.02f,.02f,.02f);}else e=sky(rd);
  float fr=powf(1-fmaxf(0,-dh),5)*(1-s->r);c=add(c,mm(add(f0,mul(sub(v(1,1,1),f0),fr)),v(fminf(e.x,6),fminf(e.y,6),fminf(e.z,6))));}
 V dd=cosd(s->n,r);if(dot(dd,s->g)>0){V e;if(trace(o,dd,1e9,&h,0)){if(depth<1){Surf q;surf(o,dd,&h,&q);e=shade(&q,dd,depth+1,r);}else e=v(.03f,.03f,.03f);}else e=sky(dd);c=add(c,mm(dif,e));}
 return c;}
/* One pixel row. Python runs the threads, so there is nothing platform-specific in here. */
static int JW,JH,JS;static V EYE,FW,RT,UP;static float HALF,GZ;
API void row(int y,float*out){uint32_t s=(y+1)*2654435761u|1;
 for(int x=0;x<JW;x++){V c=v(0,0,0);float al=0;int n=(int)sqrtf(JS);
  for(int k=0;k<n*n;k++){float px=(x+(k%n+F(&s))/n)/JW*2-1,py=1-(y+(k/n+F(&s))/n)/JH*2;V d=norm(add(FW,add(mul(RT,px*HALF*JW/JH),mul(UP,py*HALF))));Hit h;
   if(trace(EYE,d,1e9,&h,0)&&!wet(EYE,d,GZ,h.t)){Surf t;surf(EYE,d,&h,&t);V e=shade(&t,d,0,&s);float m=fmaxf(e.x,fmaxf(e.y,e.z));if(m>8)e=mul(e,8/m);c=add(c,e);al+=1;}
   else if(d.z<0){V p=add(EYE,mul(d,(GZ-EYE.z)/d.z));p.z+=.05f;float lit=0;if(!trace(p,jit(SUN,.045f,&s),1e9,&h,1))lit+=.45f;if(!trace(p,cosd(v(0,0,1),&s),1e9,&h,1))lit+=.55f;al+=(1-lit)*.85f;}}
  float*o=out+4*x;float q2=1.f/(n*n);o[0]=c.x*q2;o[1]=c.y*q2;o[2]=c.z*q2;o[3]=al*q2;}}
API void done(void){free(nd);free(ord);free(cen);free(tlo);free(thi);}
API void begin(int nt,const float*p,const float*n,const float*t,const float*b,const float*uv,const int*ix,const int*mi,const Mat*mt,const float*cam,const float*lt,int W,int H,int spp){
 NT=nt;P=(V*)p;N=(V*)n;T=(V*)t;B=(V*)b;UV=uv;IX=ix;MI=mi;MT=mt;nd=malloc(sizeof(Node)*(2*nt+2));ord=malloc(4*nt);cen=malloc(sizeof(V)*nt);tlo=malloc(sizeof(V)*nt);thi=malloc(sizeof(V)*nt);
 for(int i=0;i<nt;i++){ord[i]=i;V a=P[ix[3*i]],c=P[ix[3*i+1]],d=P[ix[3*i+2]];tlo[i]=v(fminf(a.x,fminf(c.x,d.x)),fminf(a.y,fminf(c.y,d.y)),fminf(a.z,fminf(c.z,d.z)));thi[i]=v(fmaxf(a.x,fmaxf(c.x,d.x)),fmaxf(a.y,fmaxf(c.y,d.y)),fmaxf(a.z,fmaxf(c.z,d.z)));cen[i]=mul(add(tlo[i],thi[i]),.5f);}
 nn=1;bld(0,0,nt);const V*l=(V*)lt;SUN=norm(l[0]);SC=l[1];SKY=l[2];HOR=l[3];GRC=l[4];RIM=norm(l[5]);RC=l[6];LIFT=lt[21];
 JW=W;JH=H;JS=spp;const V*c=(V*)cam;EYE=c[0];FW=c[1];RT=c[2];UP=c[3];HALF=cam[12];GZ=cam[13];}

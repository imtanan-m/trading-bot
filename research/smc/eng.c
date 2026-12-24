// Price-action engine. Signals only from CLOSED bars; pivots known n bars later; orders worked on 15m bars; stop is checked before target.
#include <math.h>
#include <stdlib.h>
#define MX(a,b) ((a)>(b)?(a):(b))
#define MN(a,b) ((a)<(b)?(a):(b))
// type 0 S/R bounce 1 BOS breakout 2 BOS retest 3 demand/supply zone(order block) 4 FVG 5 liquidity sweep 6 fib .618 7 double-touch S/R bounce
// filt 0 none 1 EMA800 trend 2 volume>1.5x 3 both ; tpm>0: RR ; tpm=0: opposite swing(min 1R) ; tpm<0: structure trailing
static double HR; static int HD;
int run(int nb,const double*o,const double*h,const double*l,const double*c,int M,const double*O,const double*H,const double*L,const double*C,const double*V,int nt,int n,int type,int filt,double tpm,
        double fm,double ft,double fund,int*ei,int*xi,int*sd,double*R,double*rk){
  double atr=0,ema=C[0],va=V[0],sh=NAN,sl=NAN,psh=NAN,psl=NAN; int shi=-1,sli=-1,shb=1,slb=1,k=0;
  int pend=0,ps=0,pexp=0,mk=0; double pe=0,pst=0,ptp=0; int pos=0,pi=0; double en=0,st=0,tp=0,r0=0,ef=0,ist=0;
  for(int t=1;t<nt-1;t++){
    double tr=MX(H[t]-L[t],MX(fabs(H[t]-C[t-1]),fabs(L[t]-C[t-1]))); atr=t<15?tr:atr+(tr-atr)/14; ema+=(C[t]-ema)*2/801.; double vr=V[t]/(va+1e-12); va+=(V[t]-va)/50;
    int p=t-n; if(p>=n){int a=1,b=1;for(int i=p-n;i<=t;i++)if(i!=p){if(H[i]>=H[p])a=0;if(L[i]<=L[p])b=0;}
      if(a){psh=sh;sh=H[p];shi=p;shb=0;for(int i=p+1;i<t;i++)if(C[i]>sh)shb=1;} if(b){psl=sl;sl=L[p];sli=p;slb=0;for(int i=p+1;i<t;i++)if(C[i]<sl)slb=1;}}
    if(pos&&tpm<0){ if(pos>0&&!isnan(sl)&&sl-.1*atr>st&&sl<C[t])st=sl-.1*atr; if(pos<0&&!isnan(sh)&&sh+.1*atr<st&&sh>C[t])st=sh+.1*atr; }
    int s=0; double e=0,x=0; int m=0;
    int bu=!shb&&C[t]>sh, bd=!slb&&C[t]<sl;
    if(t>900){
      if(type==0||type==7){ m=1; int okl=!slb&&!isnan(sl),oks=!shb&&!isnan(sh); if(type==7){okl=okl&&fabs(sl-psl)<.4*atr;oks=oks&&fabs(sh-psh)<.4*atr;}
        if(okl&&L[t]<=sl+.15*atr&&C[t]>sl&&C[t]>O[t]){s=1;x=MN(L[t],sl)-.1*atr;} else if(oks&&H[t]>=sh-.15*atr&&C[t]<sh&&C[t]<O[t]){s=-1;x=MX(H[t],sh)+.1*atr;} }
      else if(type==5){ m=1; if(!slb&&L[t]<sl&&C[t]>sl){s=1;x=L[t]-.1*atr;} else if(!shb&&H[t]>sh&&C[t]<sh){s=-1;x=H[t]+.1*atr;} }
      else if(bu||bd){ s=bu?1:-1; int q=bu?shi:sli,w=q; for(int i=q;i<=t;i++) if(bu?L[i]<L[w]:H[i]>H[w])w=i; double leg=bu?L[w]:H[w], lv=bu?sh:sl;
        if(type==1){m=1;x=leg-s*.1*atr;}
        if(type==2){e=lv;x=lv-s*1.0*atr;}
        if(type==3){int z=w+1>t?t:w+1; while(z>0&&z>w-10&&!(bu?C[z]<O[z]:C[z]>O[z]))z--; e=O[z]; x=(bu?MN(L[z],leg):MX(H[z],leg))-s*.1*atr; if((bu&&e>=C[t])||(bd&&e<=C[t]))s=0;}
        if(type==4){int f=0;for(int i=t;i>w&&i>=2;i--){ if(bu&&L[i]>H[i-2]){e=L[i];x=L[i-2]-.1*atr;f=1;break;} if(bd&&H[i]<L[i-2]){e=H[i];x=H[i-2]+.1*atr;f=1;break;} } if(!f)s=0;}
        if(type==6){double top=bu?H[t]:L[t]; e=top-.618*(top-leg); x=leg-s*.1*atr;}
      } }
    if(bu)shb=1; if(bd)slb=1; if(L[t]<sl&&C[t]<sl)slb=1; if(H[t]>sh&&C[t]>sh)shb=1;
    if(s&&(filt&1)&&(s>0?C[t]<ema:C[t]>ema))s=0; if(s&&(filt&2)&&vr<1.5)s=0;
    if(s&&!pos){pend=1;ps=s;mk=m;pe=e;pst=x;pexp=t+30;ptp=s>0?sh:sl;} else if(pend&&(ps>0?bd:bu)&&!s)pend=0;
    if(pend&&t>pexp)pend=0;
    for(int j=(t+1)*M;j<(t+2)*M&&j<nb;j++){
      if(pend&&!pos){ int fill=0; if(mk){en=o[j];fill=1;ef=ft;} else if(ps>0?l[j]<pe:h[j]>pe){en=ps>0?MN(o[j],pe):MX(o[j],pe);fill=1;ef=fm;}
        if(fill){ pend=0; r0=(en-pst)*ps/en; if(r0>.002&&r0<.15){ pos=ps;pi=j;st=ist=pst;HD=0;HR=0; tp=tpm>0?en+ps*tpm*r0*en:ps*1e18; if(tpm==0){double d=(ptp-en)*ps/en; tp=d>=r0?ptp:en+ps*r0*en;}
            if(pos>0?l[j]<=st:h[j]>=st){ei[k]=pi;xi[k]=j;sd[k]=pos;rk[k]=r0;R[k++]=-1-(ef+ft)/r0;pos=0;} } }
        continue; }
      if(pos){ double ex=0,xf=0; if(tpm<-1&&!HD){double hp=en*(1-pos*tpm*r0); if(!(pos>0?l[j]<=st:h[j]>=st)&&(pos>0?h[j]>hp:l[j]<hp)){HD=1;HR=(-tpm*r0-ef-fm-(pos>0?fund*(j-pi)/32.:0))/r0;}} if(pos>0?l[j]<=st:h[j]>=st){ex=pos>0?MN(o[j],st):MX(o[j],st);xf=ft;} else if(pos>0?h[j]>tp:l[j]<tp){ex=tp;xf=fm;}
        if(ex){double g=(ex-en)*pos/en-ef-xf-(pos>0?fund*(j-pi)/32.:0); ei[k]=pi;xi[k]=j;sd[k]=pos;rk[k]=r0;R[k++]=HD?.5*HR+.5*g/r0:g/r0;pos=0;} } } }
  return k; }
// same stop size / RR / side but random entry time (luck control)
void rnd(int nb,const double*o,const double*h,const double*l,int K,const int*ei,const int*sd,const double*rk,double rr,double fm,double ft,double fund,int span,unsigned seed,double*R){ srand(seed);
  for(int i=0;i<K;i++){int a=ei[i]+rand()%(2*span+1)-span; if(a<1)a=1; if(a>nb-2)a=nb-2; int s=sd[i]; double e=o[a],st=e*(1-s*rk[i]),tp=e*(1+s*rr*rk[i]),x=0,xf=0;int j;
    for(j=a;j<nb;j++){ if(s>0?l[j]<=st:h[j]>=st){x=st;xf=ft;break;} if(s>0?h[j]>tp:l[j]<tp){x=tp;xf=fm;break;} } if(j==nb){x=o[nb-1];xf=ft;} R[i]=((x-e)*s/e-ft-xf-(s>0?fund*(j-a)/32.:0))/rk[i]; } }

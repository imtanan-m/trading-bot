// gcc -O3 -march=native -shared -fPIC bt.c -o bt.so
// Bar-by-bar backtest, one position at a time, 1x equity compounding. Signals on closed bar i -> fill at open i+1.
#include <math.h>
#include <string.h>
// out trades: entry idx, exit idx, side, net return ; returns number of trades. eq[] = mark-to-market equity at close
int run(int n,const double*o,const double*h,const double*l,const double*c,const double*atr,
        const int*score,const int*trig,int K,int longshort,int pullback,
        double sl,double tp,double trail,int exitscore,double cost,double fund_bar,double risk,
        int i0,int i1,double*eq,int*te,int*tx,int*ts,double*tr,int maxt){
  double E=1.0,w=1; int pos=0,nt=0,ei=0; double ep=0,stop=0,targ=0,ext=0,a=0,E0=1;
  for(int i=i0;i<i1;i++){
    if(pos==0 && i>i0){
      int s=0,p=i-1;
      if(atr[p]>0){
        if(!pullback){ if(score[p]>=K && score[p-1]<K) s=1; else if(longshort&&score[p]<=-K&&score[p-1]>-K) s=-1; }
        else { if(score[p]>=K && trig[p]==1) s=1; else if(longshort&&score[p]<=-K&&trig[p]==-1) s=-1; }
      }
      if(s){ pos=s; ei=i; ep=o[i]; a=atr[p]; w=1; if(risk>0){ double d=(sl>0?sl:4)*a/ep; w=risk/d; if(w>1)w=1; } E0=E*(1-w*cost); ext=ep;
        stop= sl>0? ep-s*sl*a : (s>0?0:1e300); targ= tp>0? ep+s*tp*a : (s>0?1e300:0); }
    }
    if(pos){
      double x=0; int out=0;
      if(i>ei && exitscore>-90 && pos*score[i-1]<=exitscore){ x=o[i]; out=1; }
      if(!out){
        if(pos>0){ if(o[i]<=stop&&i>ei){x=o[i];out=1;} else if(l[i]<=stop){x=stop;out=1;} else if(o[i]>=targ&&i>ei){x=o[i];out=1;} else if(h[i]>=targ){x=targ;out=1;} }
        else     { if(o[i]>=stop&&i>ei){x=o[i];out=1;} else if(h[i]>=stop){x=stop;out=1;} else if(o[i]<=targ&&i>ei){x=o[i];out=1;} else if(l[i]<=targ){x=targ;out=1;} }
      }
      if(!out && i==i1-1){ x=c[i]; out=1; }
      double px= out? x : c[i];
      double g= pos>0? px/ep : 2-px/ep; if(g<0)g=0;
      if(pos<0) g-=fund_bar*(i-ei+1);
      E=E0*(1-w+w*g);
      if(out){ E*=(1-w*cost); if(nt<maxt){te[nt]=ei;tx[nt]=i;ts[nt]=pos;tr[nt]=E/(E0/(1-w*cost))-1;} nt++; pos=0; }
      else if(trail>0){ if(pos>0){ if(h[i]>ext)ext=h[i]; double t=ext-trail*a; if(t>stop)stop=t; }
                        else { if(l[i]<ext)ext=l[i]; double t=ext+trail*a; if(t<stop)stop=t; } }
    }
    eq[i]=E;
  }
  return nt;
}

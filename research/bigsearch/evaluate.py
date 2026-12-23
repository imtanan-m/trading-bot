import numpy as np,pandas as pd
A=pd.read_pickle("/tmp/A.pkl"); tr,te=A[:"2024-12-31"],A["2025":]
sh=lambda d:d.mean()/d.std()*365**.5; cg=lambda d:((1+d).prod()**(365/len(d))-1)*100; dd=lambda d:((1+d).cumprod()/(1+d).cumprod().cummax()-1).min()*100
yr=((1+A).groupby(A.index.year).prod()-1)*100
T=pd.DataFrame(dict(sh_tr=sh(tr),cg_tr=cg(tr),dd_tr=dd(tr),goodyrs=(yr.loc[2019:2024]>0).sum(),sh_te=sh(te),cg_te=cg(te),dd_te=dd(te),y25=yr.loc[2025],y26=yr.loc[2026]))
T=T[T.sh_tr.notna()]
print("n",len(T),"| +ve 2019-24:",(T.cg_tr>0).sum(),"| all 6 yrs +ve:",(T.goodyrs==6).sum(),"| of those, 2025 AND 2026 +ve:",((T.goodyrs==6)&(T.y25>0)&(T.y26>0)).sum(), "| all 8 yrs +ve", ((yr>0).all()).sum())
print("BTC hold",dict(yr=((1+0).__class__)) if 0 else "")
print("\nfamily summary"); print(T.groupby(level=0).agg(n=("cg_tr","size"),pos_tr=("cg_tr",lambda x:(x>0).mean()),pos_te=("cg_te",lambda x:(x>0).mean()),med_te=("cg_te","median"),sh_tr=("sh_tr","median"),sh_te=("sh_te","median")).round(2).to_string())
print("\ntop 25 by pre-2025 Sharpe"); print(T.sort_values("sh_tr",ascending=False).head(25).round(1).to_string())
print("\nall six years positive"); print(T[T.goodyrs==6].sort_values("sh_tr",ascending=False).round(1).head(40).to_string())
print("rank corr train/test sharpe",T.sh_tr.corr(T.sh_te,method="spearman").round(3))
T.to_pickle("/tmp/T.pkl")
# luck benchmark: same strategies with their edge removed (block-shuffled, mean set to 0): best Sharpe and # with 6/6 good years
rng=np.random.default_rng(0); X=(tr-tr.mean())[T.index].fillna(0).values; best=[];six=[]; y=tr.index.year.values
for i in range(200):
    n=len(X); st=rng.integers(0,n-20,n//20+1); ii=(st[:,None]+np.arange(20)).ravel()[:n]; Z=X[ii]; best.append((Z.mean(0)/Z.std(0)*365**.5).max()); six.append(sum(np.all([Z[y==k].sum(0)>0 for k in range(2019,2025)],0)))
print("LUCK ONLY: best Sharpe median",np.median(best).round(2),"95%",np.quantile(best,.95).round(2),"| count with 6/6 good years median",np.median(six),"95%",np.quantile(six,.95))

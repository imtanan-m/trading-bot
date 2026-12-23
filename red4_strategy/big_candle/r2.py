import pandas as pd,numpy as np,sys
sys.path.insert(0,"red4_strategy")
from stats import wilson
from sklearn.ensemble import HistGradientBoostingClassifier as G
f=pd.read_pickle("red4_strategy/big_candle/f.pkl"); f=f[f.y!=0].dropna(subset=["y"]); X=f.drop(columns="y"); y=(f.y>0).astype(int)
def go(tr0,tr1,te0,te1):
    a=X.loc[tr0:tr1]; m=G(max_iter=150,learning_rate=.04,max_leaf_nodes=15,min_samples_leaf=2000,l2_regularization=50,random_state=0).fit(a,y.loc[tr0:tr1])
    x=X.loc[te0:te1]; return pd.Series(m.predict_proba(x)[:,1],x.index)
P=pd.concat([go("2018","2022","2023","2023"),go("2019","2023","2024","2024"),go("2020","2024","2025","2025"),go("2021","2025","2026","2026-05-05"),go("2021","2026-05-04","2026-05-06",None)])
P.to_pickle("red4_strategy/big_candle/p.pkl")
for a,b in(("2023","2023"),("2024","2024"),("2025","2026-05-05"),("2026-05-06",None)):
    p=P.loc[a:b]; w=(p>.5)==(y.loc[p.index]==1); c=np.maximum(p,1-p); print(a,b,end=" ")
    for q in(.5,.52,.54,.55,.56,.57,.58,.60):
        z=w[c>=q]; l,h=wilson(z.sum(),len(z)); print(f"| {q}: {z.mean()*100:.1f}±{(h-l)*50:.1f} n{len(z)}",end=" ")
    print()

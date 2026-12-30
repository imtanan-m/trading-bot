import requests, re, json
def t(n,u,f):
    try: r=requests.get(u,timeout=25,headers={"User-Agent":"Mozilla/5.0"}); print(n,r.status_code,f(r) if r.status_code==200 else r.text[:120])
    except Exception as e: print(n,repr(e)[:150])
S=set();m="";
while True:
    x=requests.get("https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?delimiter=/&prefix=data/futures/um/daily/metrics/&marker="+m,timeout=30).text; p=re.findall(r"<Prefix>data/futures/um/daily/metrics/([^<]+)/</Prefix>",x); S|=set(p)
    if "<IsTruncated>true" not in x or not p: break
    m=f"data/futures/um/daily/metrics/{p[-1]}/"
print("symbols",len(S),sorted(S)[:5]); U=sorted(s for s in S if s.endswith("USDT"))
spot={x["symbol"] for x in requests.get("https://data-api.binance.vision/api/v3/exchangeInfo?permissions=SPOT",timeout=30).json()["symbols"] if x["status"]=="TRADING"}
O=[s for s in U if s not in spot and re.sub("^1000+","",s) not in spot]; print("USDT perps",len(U),"not on spot",len(O),O)
t("fapi","https://fapi.binance.com/fapi/v1/ticker/24hr",lambda r:len(r.json()))
t("fapi-www","https://www.binance.com/fapi/v1/ticker/24hr",lambda r:len(r.json()))
t("fapi-oi","https://www.binance.com/fapi/v1/openInterest?symbol=MOODENGUSDT",lambda r:r.text[:200])
t("fdata","https://www.binance.com/futures/data/openInterestHist?symbol=MOODENGUSDT&period=1h&limit=3",lambda r:r.text[:300])
t("prem","https://www.binance.com/fapi/v1/premiumIndex",lambda r:(len(r.json()),r.json()[0]))
t("exinfo","https://www.binance.com/fapi/v1/exchangeInfo",lambda r:[(x["symbol"],x.get("contractType"),x.get("underlyingType"),x.get("underlyingSubType"),x["status"]) for x in r.json()["symbols"]][::60])
t("mexc","https://contract.mexc.com/api/v1/contract/ticker",lambda r:(len(r.json()["data"]),[x for x in r.json()["data"] if x["symbol"]=="MOODENG_USDT"]))
t("bitget","https://api.bitget.com/api/v2/mix/market/tickers?productType=USDT-FUTURES",lambda r:(len(r.json()["data"]),[x for x in r.json()["data"] if x["symbol"]=="MOODENGUSDT"]))
t("gate","https://api.gateio.ws/api/v4/futures/usdt/contracts/MOODENG_USDT",lambda r:r.text[:300])
t("okx","https://www.okx.com/api/v5/market/tickers?instType=SWAP",lambda r:len(r.json()["data"]))
t("alpha","https://www.binance.com/bapi/defi/v1/public/wallet-direct/buw/wallet/cex/alpha/all/token/list",lambda r:(len(r.json()["data"]),r.json()["data"][0]))
t("symlist","https://www.binance.com/bapi/composite/v1/public/marketing/symbol/list",lambda r:(len(r.json()["data"]),[x for x in r.json()["data"] if x.get("name") in("MOODENG","BTC")]))
t("cg","https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&per_page=250&page=1",lambda r:len(r.json()))

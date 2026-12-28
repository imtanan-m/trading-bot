"""Cleveland Fed inflation nowcast history (public chart data) -> research/macro/nowcast_*.json"""
import requests, os
os.makedirs("research/macro", exist_ok=True)
for k in ("month", "year", "quarter"):
    u = f"https://www.clevelandfed.org/-/media/files/webcharts/inflationnowcasting/nowcast_{k}.json"
    try:
        r = requests.get(u, timeout=60, headers={"User-Agent": "Mozilla/5.0 research"}); print(k, r.status_code, len(r.content), r.text[:300].replace("\n", " "))
        if r.ok and r.text.lstrip()[:1] in "[{": open(f"research/macro/nowcast_{k}.json", "w").write(r.text)
    except Exception as e: print(k, repr(e))

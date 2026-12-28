# Macro news vs BTC (Dec 2026)
Real data: Forex Factory calendar (forecast/actual), Bitstamp 1m BTC, Coin Metrics daily, Cleveland Fed nowcast. Cost assumed 0.15% round trip.
Run: prep.py, an.py, trade.py, nowcast.py, tables.py, page_data.py <data dir>. Outputs: out_*.txt. nowcast_*.json come from research/macro_nowcast.py (not kept in git).
Result: the forecast direction is usually right, BTC reacts to the surprise (since 2022) inside the first minute; no tested rule made money after costs in every period.

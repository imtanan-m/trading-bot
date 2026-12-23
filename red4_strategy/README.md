# 4 laal candles + UP strategy: backtest

Sirf paper test. Koi API key, wallet ya order code nahi.

## Chalane ka tareeqa (Windows)

1. Python 3.11 ya naya install karein ("Add to PATH" tick karein).
2. Is folder mein Command Prompt kholein aur ye chalayein:

```
pip install pandas numpy matplotlib openpyxl requests
python download_data.py
python download_1m.py
python run_all.py
python make_excel.py
```

Data pehli dafa ~10-20 minute mein `data/` mein save hota hai. Dobara chalane pe sirf mojooda saal update hota hai.

Asli recorded rounds wala hissa ke liye repo `imtanan-m/trading-bot` ki `pred-data` branch download karein aur uska path dein: `python run_all.py C:\\path\\to\\pred-data`. Is ke baghair Excel nahi banega kyunke us mein "Real rounds" sheet hai.

## Files

| File | Kaam |
|---|---|
| `download_data.py`, `download_1m.py` | Data download, saal ke tukron mein |
| `clean_data.py` | Duplicate, ghalat aur missing candles ki jaanch |
| `strategy.py` | Rules, stakes, $100 account |
| `stats.py` | Win rate, 95% range, EV, drawdown |
| `market_check.py` | Market ka 60-second settlement aur asli rounds |
| `run_all.py`, `make_excel.py` | Saare tests, charts, CSV, Excel |
| `test_strategy.py` | Rules ki jaanch |
| `results/` | Nateeje |

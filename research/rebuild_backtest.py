"""Re-run the dashboard backtests with the current bots.yaml (copied to docs/data afterwards)."""
import shutil, subprocess, sys
subprocess.run([sys.executable, "make_backtests.py"], check=True); shutil.copy("docs/data/backtest.json", "research/backtest_new.json"); print("done")

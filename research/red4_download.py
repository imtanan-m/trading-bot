import os, runpy, shutil, subprocess
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(R, "research", "red4_data"); os.environ["RED4_DATA"] = D
runpy.run_path(os.path.join(R, "red4_strategy", "download_data.py"), run_name="__main__")
g = lambda *a: subprocess.run(["git", "-c", "user.name=bot", "-c", "user.email=trading-bot@users.noreply.github.com", *a], cwd=R, check=True, capture_output=True, text=True).stdout.strip()
g("add", "-f", "research/red4_data"); t = g("write-tree", "--prefix=research/red4_data/"); c = g("commit-tree", t, "-m", "5m candles")
g("push", "-q", "-f", "origin", f"{c}:refs/heads/red4-data"); g("rm", "-rq", "--cached", "research/red4_data"); shutil.rmtree(D); print("pushed data branch")

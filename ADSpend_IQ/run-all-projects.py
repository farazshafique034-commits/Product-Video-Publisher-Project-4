import os
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

analytics = Path(__file__).resolve().parent
publisher = analytics.parent / "Project4"
dashboard_url = "http://127.0.0.1:8510"

for port in (8010, 8510):
    with socket.socket() as socket_check:
        socket_check.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            socket_check.bind(("127.0.0.1", port))
        except OSError:
            raise SystemExit(
                f"Port {port} is already in use. Press Control+C in the terminal "
                "running that server, then run this launcher again."
            )

env = dict(os.environ, PROJECT4_STREAMLIT_EMBED="1")
subprocess.run([sys.executable, "manage.py", "check"], cwd=publisher, env=env, check=True)

processes = []


def start(directory, *args):
    process = subprocess.Popen(
        [sys.executable, *args],
        cwd=directory,
        env=env,
        start_new_session=True,
    )
    processes.append(process)
    return process


try:
    start(publisher, "manage.py", "runserver", "127.0.0.1:8010", "--noreload")
    start(publisher, "-u", "manage.py", "run_publish_queue")
    start(
        analytics, "-m", "streamlit", "run", "premium_app.py",
        "--server.address", "127.0.0.1", "--server.port", "8510",
        "--server.headless", "true",
    )
    print(f"Combined dashboard: {dashboard_url}", flush=True)

    opened = False
    deadline = time.monotonic() + 30
    while all(process.poll() is None for process in processes):
        if not opened and time.monotonic() < deadline:
            try:
                with urlopen(f"{dashboard_url}/_stcore/health", timeout=1):
                    pass
                with urlopen("http://127.0.0.1:8010/", timeout=1):
                    pass
            except (URLError, OSError):
                pass
            else:
                webbrowser.open(dashboard_url)
                opened = True
        time.sleep(0.5)
    raise SystemExit("A dashboard service stopped. Check the error above.")
except KeyboardInterrupt:
    pass
finally:
    for process in processes:
        if process.poll() is None:
            process.terminate()
    for process in processes:
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

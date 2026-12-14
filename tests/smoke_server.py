"""在项目根目录单独运行，检查 Streamlit HTTP 就绪和进程回收。"""
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import ProxyHandler, build_opener


def main():
    host = "127.0.0.1"
    with socket.socket() as probe:
        probe.bind((host, 0))
        port = probe.getsockname()[1]
    http = build_opener(ProxyHandler({}))
    cmd = [sys.executable, "-m", "streamlit", "run", "app.py",
           "--server.address", host, "--server.port", str(port), "--server.headless", "true"]
    process = subprocess.Popen(cmd, cwd=Path(__file__).resolve().parents[1])
    try:
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"Streamlit exited with {process.returncode}")
            try:
                with http.open(f"http://{host}:{port}/_stcore/health", timeout=2) as response:
                    if response.status == 200 and response.read(32).strip() == b"ok":
                        print("Streamlit health OK")
                        return
            except OSError:
                pass
            time.sleep(0.25)
        raise TimeoutError("Streamlit health check timed out")
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    main()

"""macOS 终端内的本地服务控制台。只管理这个目录启动的 Streamlit。"""
from datetime import datetime
import errno
import fcntl
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parent
RUN = ROOT / ".runtime"
STATE = RUN / "service.json"
LOG = RUN / "service.log"
HOST = "127.0.0.1"
HTTP = build_opener(ProxyHandler({}))


def note(message):
    line = f"[{datetime.now():%F %T}] {message}"
    print(line, flush=True)
    with LOG.open("a") as log:
        print(line, file=log)


def address(port):
    return f"http://{HOST}:{port}"


def command(port):
    return [sys.executable, "-s", "-u", "-m", "streamlit", "run", str(ROOT / "app.py"),
            "--server.address", HOST, "--server.port", str(port)]


def owns(pid, port):
    # 不能只看端口或 PID，避免误判旧版本和系统复用的 PID。
    result = subprocess.run(["/bin/ps", "-ww", "-p", str(pid), "-o", "command="],
                            capture_output=True, text=True)
    return result.returncode == 0 and result.stdout.strip() == " ".join(command(port))


def healthy(pid, port):
    listener = subprocess.run(["/usr/sbin/lsof", "-nP", "-a", "-p", str(pid),
                               f"-iTCP:{port}", "-sTCP:LISTEN"], capture_output=True, text=True)
    if f"{HOST}:{port} (LISTEN)" not in listener.stdout:
        return False
    try:
        with HTTP.open(address(port) + "/_stcore/health", timeout=1) as response:
            return response.read(32).strip() == b"ok"
    except OSError:
        return False


def choose_port():
    for port in (8503, 8504, 8505, 0):
        with socket.socket() as sock:
            try:
                # 与 Streamlit 一致，允许重用刚刚关闭且仍在 TIME_WAIT 的地址。
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind((HOST, port))
                sock.listen(1)
            except OSError as error:
                if error.errno != errno.EADDRINUSE or not port:
                    raise
                continue
            return sock.getsockname()[1]


def show(pid, port, launch):
    url = address(port) + "/?lab=transformer"
    note(f"服务正常，PID {pid}，访问 {url}")
    if launch and os.getenv("ELECTROLAB_NO_OPEN") != "1":
        if subprocess.call(["/usr/bin/open", url]):
            note("浏览器未自动打开，请手动访问上面的地址。")


def existing(action):
    if STATE.exists():
        data = json.loads(STATE.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("服务记录无效")
        pid, port = data.get("pid"), data.get("port")
        if type(pid) is not int or pid < 2 or type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("服务记录无效")
        if owns(pid, port):
            if action == "stop":
                os.kill(pid, signal.SIGTERM)
                for _ in range(50):
                    if not owns(pid, port):
                        note("服务已停止。")
                        return 0
                    time.sleep(.1)
                raise RuntimeError("停止超时，请检查服务终端。")
            if not healthy(pid, port):
                raise RuntimeError("服务进程存在但未就绪，请稍后检查状态或停止后重启。")
            show(pid, port, action == "start")
            return 0
        note(f"上次记录的进程 {pid} 已退出或不匹配，不操作该 PID。")
    if action != "start":
        note("本项目的服务未运行。")
        return int(action != "stop")


def main(action):
    print(f"日志 {LOG}")
    with (RUN / "service.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        result = existing(action)
        if result is not None:
            return result
        from electrolab import __version__
        port = choose_port()
        note(f"ElectroLab V{__version__} · Python {sys.version.split()[0]} · {sys.executable}")
        if port != 8503:
            note(f"8503 已占用，改用 {port}。请使用本次显示的网址。")
        note(f"启动 {address(port)}，请保留此终端，可最小化。按 Control+C 停止。")
        with LOG.open("a") as log:
            child = subprocess.Popen(command(port), cwd=ROOT, env={**os.environ, "HOME": str(RUN)},
                                     stdout=log, stderr=subprocess.STDOUT)
        try:
            temp = STATE.with_suffix(".tmp")
            temp.write_text(json.dumps(dict(pid=child.pid, port=port)))
            temp.replace(STATE)
            for _ in range(80):
                if child.poll() is not None:
                    raise RuntimeError(f"启动失败，退出码 {child.returncode}。")
                if healthy(child.pid, port):
                    show(child.pid, port, True)
                    break
                time.sleep(.2)
            else:
                raise RuntimeError("启动超时，请检查依赖、端口和日志。")
            fcntl.flock(lock, fcntl.LOCK_UN)
            code = child.wait()
            note(f"Streamlit 已退出，退出码 {code}。")
            return code
        except KeyboardInterrupt:
            note("收到终端停止请求。")
            return 0
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
            # 与快速重启互斥，避免旧进程清理掉新实例刚写入的记录。
            fcntl.flock(lock, fcntl.LOCK_EX)
            if STATE.exists():
                data = json.loads(STATE.read_text(encoding="utf-8"))
                if isinstance(data, dict) and data.get("pid") == child.pid:
                    STATE.unlink()


if __name__ == "__main__":
    for sig in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(sig, signal.default_int_handler)
    try:
        sys.exit(main(sys.argv[1]))
    except (OSError, RuntimeError, ValueError, KeyError, ImportError) as exc:
        note(f"错误：{exc} 详见 {LOG}")
        sys.exit(1)

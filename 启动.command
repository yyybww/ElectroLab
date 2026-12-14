#!/bin/zsh
# 双击即可启动，也可以在终端执行 ./启动.command
set -eu
cd -- "${0:A:h}"

python=.venv/bin/python
if [[ ! -x "$python" ]]; then
    print '首次启动，正在创建项目专用的 Python 环境…'
    for candidate in python3.12 python3.13 python3; do
        if "$candidate" -B -c 'import sys; sys.exit(sys.version_info[:2] not in [(3, 12), (3, 13)])' 2>/dev/null; then
            "$candidate" -m venv .venv
            break
        fi
    done
    if [[ ! -x "$python" ]]; then
        print -u2 '没有找到可用的 Python，请安装 Python 3.12 或 3.13 后再次启动。'
        exit 1
    fi
fi

# 直接核对已安装的版本，依赖齐全时可以离线启动。
if ! "$python" - <<'PY'
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

for line in Path("requirements.txt").read_text().splitlines():
    line = line.partition("#")[0].strip()
    if line:
        name, expected = line.split("==")
        try:
            if version(name) != expected:
                raise SystemExit(1)
        except PackageNotFoundError:
            raise SystemExit(1)
PY
then
    print '正在安装项目依赖，请保持联网…'
    "$python" -m pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
fi

# 把 Streamlit 生成的本地文件限制在项目目录。
export HOME="$PWD/.runtime"
mkdir -p "$HOME"
port=$("$python" - <<'PY'
import errno
import socket

# 允许新旧版本并排运行，优先尝试相邻端口，最后由系统分配。
for port in (8501, 8502, 8503, 0):
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError as error:
            if error.errno != errno.EADDRINUSE or port == 0:
                raise
            continue
        print(sock.getsockname()[1])
        break
PY
)
url="http://127.0.0.1:$port"
lab_version=$("$python" -c 'from electrolab import __version__; print(__version__)')
print "ElectroLab V${lab_version} 即将启动，请访问 $url"
print '使用时请保留此窗口。按 Control + C 可停止服务。'

if [[ ${ELECTROLAB_NO_OPEN:-0} != 1 ]]; then
    # 等待服务就绪后再打开浏览器。若服务提前结束，立即停止检查。
    server_pid=$$
    (
        for attempt in {1..100}; do
            kill -0 "$server_pid" 2>/dev/null || exit 0
            if /usr/bin/curl -fs --noproxy '*' --max-time 1 "$url/_stcore/health" >/dev/null; then
                /usr/bin/open "$url" || print "请手动访问 $url"
                exit 0
            fi
            sleep 0.2
        done
        print "服务启动较慢，请稍后手动访问 $url"
    ) &
fi

# 让服务直接接管当前进程，按 Control + C 即可退出。
exec "$python" -m streamlit run app.py --server.port "$port"

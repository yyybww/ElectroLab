#!/bin/zsh
# 双击即可启动，也可以在终端执行 ./启动.command
set -eu
cd -- "${0:A:h}"

umask 077
unset PYTHONHOME PYTHONPATH
export PYTHONNOUSERSITE=1
runtime="$PWD/.runtime"
mkdir -p "$runtime"
log="$runtime/service.log"
case ${1:-start} in
    start)
        if [[ ! -t 0 && ${ELECTROLAB_NO_OPEN:-0} != 1 ]]; then
            exec /usr/bin/open -a Terminal "$PWD/启动.command"
        fi
        ;;
    status|stop) ;;
    *) print -u2 '用法：./启动.command [start|status|stop]'; exit 2 ;;
esac

exec 2> >(tee -a "$log" >&2)
trap 'print -u2 "运行失败，请查看 $log"' ZERR
python=.venv/bin/python
# 项目内解释器与虚拟环境共享已安装的依赖。
if [[ -x .runtime/python/bin/python3.12 && -d .runtime/python/lib/python3.12/site-packages ]]; then
    python=.runtime/python/bin/python3.12
fi
if [[ ${1:-start} == start ]]; then
    print "[$(date '+%F %T')] 请求启动 $PWD" >> "$log"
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

fi
exec "$python" -s service.py "${1:-start}"

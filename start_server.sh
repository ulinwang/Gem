#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"

# Finder launches Terminal without some version managers' shell initialization.
export PATH="$PATH:$HOME/.local/bin:$HOME/.cargo/bin:$HOME/.local/share/fnm/aliases/default/bin:/opt/homebrew/bin:/usr/local/bin:/opt/miniconda3/bin:$HOME/miniconda3/bin"

port=${GEM_PORT:-8765}
if ! [[ "$port" =~ ^[1-9][0-9]{0,4}$ ]] || (( port > 65535 )); then
    echo "GEM_PORT 需要是 1 到 65535 之间的整数。" >&2
    exit 1
fi
url="http://127.0.0.1:$port"

gem_ready() {
    curl --noproxy '*' --max-time 2 -fs "$url/health" | grep -q '"status":"healthy"'
}

# Starting a second server on a busy port would disturb the active job queue.
if (: >"/dev/tcp/127.0.0.1/$port") 2>/dev/null; then
    if [[ ${GEM_OPEN:-0} == 1 && $(uname -s) == Darwin ]] && gem_ready; then
        exec open "$url"
    fi
    echo "端口 $port 已被占用。请检查 $url 或设置 GEM_PORT 后重试。" >&2
    exit 1
fi

if ! command -v uv >/dev/null; then
    echo "请先安装 uv（macOS 可运行 brew install uv），然后重新启动 Gem。" >&2
    echo "https://docs.astral.sh/uv/getting-started/installation/" >&2
    exit 1
fi

if [[ ! -s web/dist/index.html || ${GEM_REBUILD:-0} == 1 ]]; then
    if ! command -v npx >/dev/null || [[ $(node -p 'process.versions.node.split(".")[0]') != 24 ]]; then
        echo "从源码构建界面需要 Node.js 24 和 npx。也可以使用带预编译界面的发布包。" >&2
        exit 1
    fi
    (
        cd web
        npx --yes pnpm@10.15.1 install --frozen-lockfile
        npx --yes pnpm@10.15.1 run build
    )
fi

echo "Gem Research  $url"
echo "首次运行将准备 Python 3.12 和所需依赖。按 Ctrl+C 停止服务。"
if [[ ${GEM_OPEN:-0} == 1 && $(uname -s) == Darwin ]]; then
    (
        while kill -0 "$$" 2>/dev/null; do
            if gem_ready; then
                open "$url"
                break
            fi
            sleep 1
        done
    ) &
fi
exec uv run --frozen --no-dev --python 3.12 python -m uvicorn gem.api:app \
    --host 127.0.0.1 --port "$port" --workers 1

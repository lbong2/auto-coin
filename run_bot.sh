#!/usr/bin/env bash
# ETH 자동매매 봇 자동재시작 래퍼
# 사용법: ./run_bot.sh
# 중지: Ctrl+C 또는 kill <PID>

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

MAX_CRASHES=3          # 이 횟수 이상 연속 크래시 시 중단
CRASH_WINDOW=300       # 연속 크래시 판단 시간(초) = 5분
RESTART_DELAY=10       # 재시작 전 대기(초)

crash_times=()
BOT_PID=""

cleanup() {
    echo "[run_bot] 종료 신호 수신. 봇 중지..."
    if [[ -n "${BOT_PID:-}" ]]; then
        kill "$BOT_PID" 2>/dev/null || true
        wait "$BOT_PID" 2>/dev/null || true
    fi
    echo "[run_bot] 종료 완료."
    exit 0
}

trap cleanup SIGINT SIGTERM

while true; do
    echo "[run_bot] 봇 시작: $(date -u '+%Y-%m-%d %H:%M:%S UTC')"
    uv run python main.py &
    BOT_PID=$!
    if wait "$BOT_PID"; then
        EXIT_CODE=0
    else
        EXIT_CODE=$?
    fi

    if [ $EXIT_CODE -eq 0 ]; then
        echo "[run_bot] 봇 정상 종료 (exit 0). 재시작하지 않음."
        break
    fi

    NOW=$(date +%s)
    crash_times+=("$NOW")

    # CRASH_WINDOW 이전 크래시 기록 제거
    filtered=()
    for t in "${crash_times[@]}"; do
        if (( NOW - t < CRASH_WINDOW )); then
            filtered+=("$t")
        fi
    done
    crash_times=("${filtered[@]}")

    if (( ${#crash_times[@]} >= MAX_CRASHES )); then
        echo "[run_bot] ${CRASH_WINDOW}초 내 ${MAX_CRASHES}회 크래시 감지. 봇 중단."
        echo "[run_bot] 로그를 확인하세요: logs/bot.log"
        exit 1
    fi

    echo "[run_bot] 봇 비정상 종료 (exit $EXIT_CODE). ${RESTART_DELAY}초 후 재시작..."
    sleep "$RESTART_DELAY"
done

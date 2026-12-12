# [Bug] OOM · 메모리 한도 도달과 강제 종료

## 1. Description (현상 설명)

판정 · 확인　/　Linux x86　/　2026-12-12

CPU 설정 30%, 멀티스레드 false로 고정했다. PID 20의 RSS가 16.25에서 91.26 MiB로 변했다. 앱이 출력한 힙 크기와 물리 메모리 사용량을 함께 추적했다.

## 2. Evidence & Logs (증거 자료)

시간은 2026-12-12 기준 현지 시각(+09:00). monitor.sh에서 기동 첫 1초를 제외하고 작업 PID만 발췌했다. CPU는 한 코어 기준 구간값, 전체는 /proc/stat 기준, B는 콘솔 누적 바이트다.

| 구간 | 시각 | PID | RSS MiB | CPU % | 전체 % | 로그 B |
| --- | --- | --- | --- | --- | --- | --- |
| before | 17:09:09.418 | 20 | 16.25 | 0.0 | 0.0 | 1358 |
| before | 17:09:10.694 | 20 | 41.25 | 11.48 | 1.7 | 1423 |
| before | 17:09:13.783 | 20 | 66.26 | 7.87 | 1.75 | 1488 |
| before | 17:09:16.841 | 20 | 91.26 | 15.21 | 1.7 | 1553 |
| before | 17:09:19.635 | 20 | 91.26 | 0.0 | 0.44 | 1553 |
| after | 17:09:20.994 | 87 | 16.39 | 0.0 | 0.0 | 1357 |
| after | 17:09:22.273 | 87 | 41.4 | 3.78 | 0.84 | 1422 |
| after | 17:09:25.070 | 87 | 66.4 | 3.95 | 0.0 | 1487 |
| after | 17:09:28.383 | 87 | 91.41 | 7.67 | 1.28 | 1552 |
| after | 17:09:31.431 | 87 | 116.41 | 19.73 | 2.2 | 1618 |
| after | 17:09:34.484 | 87 | 141.41 | 26.94 | 3.83 | 1684 |
| after | 17:09:37.531 | 87 | 166.42 | 31.58 | 3.93 | 1750 |
| after | 17:09:40.586 | 87 | 191.42 | 11.41 | 2.12 | 1816 |
| after | 17:09:43.384 | 87 | 191.42 | 0.0 | 0.0 | 1816 |

### ps -ef 및 ps -L 발췌 · 변경 전

```text
2026-12-12T17:09:18.614+09:00
agent         20      13  1 17:09 ?        00:00:00 /workspace/scratch/4aba98de3d17/linux-lab/bin/agent-leak-app-x86
    PID    PPID     LWP STAT %CPU   RSS WCHAN                  COMMAND
     20      13      20 SN    1.4 93452 do_select              agent-leak-app-
```

### 실행 로그 · Before / After

```text
2026-12-12 17:09:10,548 [INFO] [MemoryWorker] Current Heap: 25MB
2026-12-12 17:09:13,582 [INFO] [MemoryWorker] Current Heap: 50MB
2026-12-12 17:09:16,634 [INFO] [MemoryWorker] Current Heap: 75MB
2026-12-12 17:09:19,703 [INFO] [MemoryWorker] Current Heap: 100MB
2026-12-12 17:09:19,703 [CRITICAL] [MemoryGuard] Memory limit exceeded (100MB >= 100MB) / (Recommend Over 256MB)
2026-12-12 17:09:19,704 [CRITICAL] [MemoryGuard] Self-terminating process 20 to prevent system instability.
>>> [SYSTEM] SELF-TERMINATED (Memory Limit Exceeded) <<<
--- After ---
2026-12-12 17:09:43,471 [INFO] [MemoryWorker] Current Heap: 200MB
2026-12-12 17:09:43,471 [CRITICAL] [MemoryGuard] Memory limit exceeded (200MB >= 200MB) / (Recommend Over 256MB)
2026-12-12 17:09:43,471 [CRITICAL] [MemoryGuard] Self-terminating process 87 to prevent system instability.
>>> [SYSTEM] SELF-TERMINATED (Memory Limit Exceeded) <<<
```

## 3. Root Cause Analysis (원인 분석)

힙이 일정한 간격으로 커지고 RSS도 계단식으로 증가했다. MemoryGuard가 한도 도달과 자체 종료를 기록했고 실행 프로세스의 반환값은 -9(SIGKILL)였다. 커널 OOM Killer가 개입했다는 증거는 없다. 마지막 할당 직후 종료되므로 직전 RSS 표본은 한도와 다를 수 있다.

메모리가 계속 쌓이면 OS가 다른 페이지를 회수하고 스왑이 있는 경우 디스크 접근도 늘 수 있다. 보호 정책은 영향을 한 프로세스에 한정한다. 누수가 의심되지만 어떤 객체가 남는지는 소스나 힙 분석이 필요하다.

## 4. Workaround & Verification (조치 및 검증)

한도를 100에서 200 MB로 올리자 종료까지 12.24초 더 걸렸다. 두 번 모두 종료되어 한도 증가는 임시 조치다. 보관 개수에 상한을 두고 처리한 객체의 참조를 해제한 뒤 장시간 RSS 추세를 다시 측정한다.

| 항목 | Before | After |
| --- | --- | --- |
| MEMORY_LIMIT | 100 | 200 |
| 부모 → 작업 PID | 13 → 20 | 80 → 87 |
| 관찰 시간(초) | 11.352 | 23.591 |
| 관찰 결과 | SIGKILL | SIGKILL |
| 마지막 관측 RSS(MiB) | 91.26 | 191.42 |
| 프로세스 구간 최고 CPU(%) | 15.21 | 31.58 |

생존 표시는 관찰 직후 실험 도구가 정리한 경우다. 원본은 oom_before 및 oom_after 폴더의 console.log, monitor.csv, ps.log, meta.json에서 확인할 수 있다.

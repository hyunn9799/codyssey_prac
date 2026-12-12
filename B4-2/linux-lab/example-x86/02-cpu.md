# [Bug] CPU · 부하 상승과 Watchdog 종료

## 1. Description (현상 설명)

판정 · 확인　/　Linux x86　/　2026-12-12

메모리 512 MB, 멀티스레드 false 조건에서 앱 Current Load는 5.0% → 최고 54.9%였다. 작업 PID 220의 실제 구간 CPU는 0.0%에서 최고 23.67%까지 올랐다. 그 순간 시스템 전체는 3.93%였다.

## 2. Evidence & Logs (증거 자료)

시간은 2026-12-12 기준 현지 시각(+09:00). monitor.sh에서 기동 첫 1초를 제외하고 작업 PID만 발췌했다. CPU는 한 코어 기준 구간값, 전체는 /proc/stat 기준, B는 콘솔 누적 바이트다.

| 구간 | 시각 | PID | RSS MiB | CPU % | 전체 % | 로그 B |
| --- | --- | --- | --- | --- | --- | --- |
| before | 17:09:44.737 | 220 | 16.4 | 0.0 | 0.0 | 1357 |
| before | 17:09:54.432 | 220 | 16.46 | 0.0 | 0.44 | 1621 |
| before | 17:10:04.117 | 220 | 16.46 | 0.0 | 0.0 | 1813 |
| before | 17:10:13.799 | 220 | 16.46 | 0.0 | 0.43 | 2005 |
| before | 17:10:23.256 | 220 | 16.46 | 23.67 | 3.93 | 2261 |
| after | 17:10:24.607 | 440 | 16.1 | 0.0 | 0.0 | 1330 |
| after | 17:10:29.702 | 440 | 66.38 | 35.53 | 3.93 | 3112 |
| after | 17:10:38.112 | 440 | 116.38 | 0.0 | 2.9 | 3371 |
| after | 17:10:51.603 | 440 | 241.4 | 7.89 | 0.87 | 4108 |
| after | 17:11:05.097 | 440 | 341.41 | 0.0 | 0.0 | 4721 |
| after | 17:11:18.315 | 440 | 466.43 | 3.95 | 1.3 | 5394 |

### ps -ef 및 ps -L 발췌 · 변경 전

```text
2026-12-12T17:10:22.477+09:00
agent        220     213  0 17:09 ?        00:00:00 /workspace/scratch/4aba98de3d17/linux-lab/bin/agent-leak-app-x86
    PID    PPID     LWP STAT %CPU   RSS WCHAN                  COMMAND
    220     213     220 SN    0.8 16860 do_select              agent-leak-app-
```

### 실행 로그 · Before / After

```text
2026-12-12 17:09:45,814 [INFO] [CpuWorker] Current Load: 5.00%
2026-12-12 17:10:16,966 [INFO] [CpuWorker] Current Load: 43.35%
2026-12-12 17:10:20,083 [INFO] [CpuWorker] Current Load: 47.23%
2026-12-12 17:10:23,199 [INFO] [CpuWorker] Current Load: 54.90%
2026-12-12 17:10:23,300 [CRITICAL] [CpuWorker] CPU Threshold Violated! (54.9%).
>>> [SYSTEM] WATCHDOG: INITIATING EMERGENCY ABORT (SIGTERM) <<<
--- After ---
2026-12-12 17:10:41,075 [INFO] [CpuWorker] Peak reached (30.00%). Starting cooldown...
2026-12-12 17:10:56,652 [INFO] [CpuWorker] Cooldown complete (5.00%). Resuming load increase...
2026-12-12 17:11:16,328 [INFO] [CpuWorker] Current Load: 22.83%
```

## 3. Root Cause Analysis (원인 분석)

앱이 임계 위반을 기록한 뒤 Watchdog이 SIGTERM을 요청했고 반환값은 -15였다. CPU_MAX_OCCUPY는 이 실험에서 올릴 수 있는 부하의 목표 상한으로 보인다. 경고가 발생한 부하와 설정값은 다르다. 한 번의 위반 로그로 정확한 보호 기준을 확정할 수 없다.

앱 부하와 OS 구간 CPU는 측정 기준이 다르다. 짧은 연산과 대기가 섞이면 구간 평균은 낮아진다. CPU를 오래 독점하면 다른 실행 가능 작업의 대기 시간이 늘어난다. 이번 측정으로 서버 전체 포화나 실제 요청 지연을 입증할 수는 없다.

## 4. Workaround & Verification (조치 및 검증)

설정을 90%에서 30%로 낮췄다. 이후 앱 부하는 5.0% → 최고 30.0%였고 관찰 중 보호 종료가 없었다. 변경 후에는 MemoryWorker도 동작하므로 OS 순간 최고치가 더 높을 수 있다. 비교 기준은 보호 종료 여부다. 운영 코드에는 작업 큐 상한과 동시 실행 제한을 두고 지연 시간도 측정한다.

| 항목 | Before | After |
| --- | --- | --- |
| CPU_MAX_OCCUPY | 90 | 30 |
| 부모 → 작업 PID | 213 → 220 | 433 → 440 |
| 관찰 시간(초) | 39.655 | 55.001 |
| 관찰 결과 | SIGTERM | 관찰 종료 시 생존 |
| 마지막 관측 RSS(MiB) | 16.46 | 466.43 |
| 프로세스 구간 최고 CPU(%) | 23.67 | 35.53 |

생존 표시는 관찰 직후 실험 도구가 정리한 경우다. 원본은 cpu_before 및 cpu_after 폴더의 console.log, monitor.csv, ps.log, meta.json에서 확인할 수 있다.

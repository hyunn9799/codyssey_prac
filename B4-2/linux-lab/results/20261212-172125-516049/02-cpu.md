# [Bug] CPU · 부하 상승과 Watchdog 종료

## 1. Description (현상 설명)

판정 · 확인　/　Linux x86　/　2026-12-12

메모리 512 MB, 멀티스레드 false 조건에서 앱 Current Load는 5.0% → 최고 53.4%였다. 작업 PID 1855의 실제 구간 CPU는 0.0%에서 최고 19.77%까지 올랐다. 그 순간 시스템 전체는 3.29%였다.

## 2. Evidence & Logs (증거 자료)

시간은 2026-12-12 기준 현지 시각(+09:00). monitor.sh에서 기동 첫 1초를 제외하고 작업 PID만 발췌했다. CPU는 한 코어 기준 구간값, 전체는 /proc/stat 기준, B는 콘솔 누적 바이트다.

| 구간 | 시각 | PID | RSS MiB | CPU % | 전체 % | 로그 B |
| --- | --- | --- | --- | --- | --- | --- |
| before | 17:22:01.961 | 1855 | 19.31 | 0.0 | 0.0 | 1380 |
| before | 17:22:11.785 | 1855 | 19.38 | 0.0 | 0.0 | 1646 |
| before | 17:22:21.470 | 1855 | 19.38 | 0.0 | 0.0 | 1838 |
| before | 17:22:31.147 | 1855 | 19.38 | 11.84 | 2.61 | 2094 |
| before | 17:22:37.502 | 1855 | 19.38 | 19.77 | 3.29 | 2222 |
| before | 17:22:40.559 | 1855 | 19.38 | 19.74 | 4.55 | 2286 |
| after | 17:22:41.892 | 2075 | 19.25 | 0.0 | 0.0 | 1353 |
| after | 17:22:50.052 | 2075 | 94.48 | 19.76 | 4.58 | 3265 |
| after | 17:22:55.410 | 2075 | 119.49 | 0.0 | 1.27 | 3395 |
| after | 17:23:08.953 | 2075 | 244.51 | 7.85 | 1.95 | 4132 |
| after | 17:23:22.482 | 2075 | 344.52 | 0.0 | 0.65 | 4651 |
| after | 17:23:35.769 | 2075 | 469.54 | 15.68 | 2.61 | 5329 |

### ps -ef 및 ps -L 발췌 · 변경 전

```text
2026-12-12T17:22:37.755+09:00
underwa+    1855    1848  1 17:22 ?        00:00:00 /Users/underwater05187808/Downloads/linux-lab/bin/agent-leak-app-x86
    PID    PPID     LWP STAT %CPU   RSS WCHAN                  COMMAND
   1855    1848    1855 SN    1.1 19840 do_select              agent-leak-app-
```

### 실행 로그 · Before / After

```text
2026-12-12 17:22:03,046 [INFO] [CpuWorker] Current Load: 5.00%
2026-12-12 17:22:34,232 [INFO] [CpuWorker] Current Load: 48.17%
2026-12-12 17:22:37,349 [INFO] [CpuWorker] Current Load: 48.68%
2026-12-12 17:22:40,469 [INFO] [CpuWorker] Current Load: 53.40%
2026-12-12 17:22:40,570 [CRITICAL] [CpuWorker] CPU Threshold Violated! (53.399999999999984%).
>>> [SYSTEM] WATCHDOG: INITIATING EMERGENCY ABORT (SIGTERM) <<<
--- After ---
2026-12-12 17:23:01,506 [INFO] [CpuWorker] Peak reached (30.00%). Starting cooldown...
2026-12-12 17:23:23,340 [INFO] [CpuWorker] Cooldown complete (5.00%). Resuming load increase...
2026-12-12 17:23:33,723 [INFO] [CpuWorker] Current Load: 8.74%
```

## 3. Root Cause Analysis (원인 분석)

앱이 임계 위반을 기록한 뒤 Watchdog이 SIGTERM을 요청했고 반환값은 -15였다. CPU_MAX_OCCUPY는 이 실험에서 올릴 수 있는 부하의 목표 상한으로 보인다. 경고가 발생한 부하와 설정값은 다르다. 한 번의 위반 로그로 정확한 보호 기준을 확정할 수 없다.

앱 부하와 OS 구간 CPU는 측정 기준이 다르다. 짧은 연산과 대기가 섞이면 구간 평균은 낮아진다. CPU를 오래 독점하면 다른 실행 가능 작업의 대기 시간이 늘어난다. 이번 측정으로 서버 전체 포화나 실제 요청 지연을 입증할 수는 없다.

## 4. Workaround & Verification (조치 및 검증)

설정을 90%에서 30%로 낮췄다. 이후 앱 부하는 5.0% → 최고 30.0%였고 관찰 중 보호 종료가 없었다. 변경 후에는 MemoryWorker도 동작하므로 OS 순간 최고치가 더 높을 수 있다. 비교 기준은 보호 종료 여부다. 운영 코드에는 작업 큐 상한과 동시 실행 제한을 두고 지연 시간도 측정한다.

| 항목 | Before | After |
| --- | --- | --- |
| CPU_MAX_OCCUPY | 90 | 30 |
| 부모 → 작업 PID | 1848 → 1855 | 2068 → 2075 |
| 관찰 시간(초) | 39.703 | 55.001 |
| 관찰 결과 | SIGTERM | 관찰 종료 시 생존 |
| 마지막 관측 RSS(MiB) | 19.38 | 469.54 |
| 프로세스 구간 최고 CPU(%) | 19.77 | 19.76 |

생존 표시는 관찰 직후 실험 도구가 정리한 경우다. 원본은 cpu_before 및 cpu_after 폴더의 console.log, monitor.csv, ps.log, meta.json에서 확인할 수 있다.

# [Bug] OOM · 메모리 한도 도달과 강제 종료

## 1. Description (현상 설명)

판정 · 확인　/　Linux x86　/　2026-12-12

CPU 설정 30%, 멀티스레드 false로 고정했다. PID 1655의 RSS가 19.31에서 94.32 MiB로 변했다. 앱이 출력한 힙 크기와 물리 메모리 사용량을 함께 추적했다.

## 2. Evidence & Logs (증거 자료)

시간은 2026-12-12 기준 현지 시각(+09:00). monitor.sh에서 기동 첫 1초를 제외하고 작업 PID만 발췌했다. CPU는 한 코어 기준 구간값, 전체는 /proc/stat 기준, B는 콘솔 누적 바이트다.

| 구간 | 시각 | PID | RSS MiB | CPU % | 전체 % | 로그 B |
| --- | --- | --- | --- | --- | --- | --- |
| before | 17:21:26.583 | 1655 | 19.31 | 0.0 | 0.0 | 1381 |
| before | 17:21:27.863 | 1655 | 44.31 | 15.35 | 3.18 | 1446 |
| before | 17:21:30.930 | 1655 | 69.32 | 11.77 | 3.25 | 1511 |
| before | 17:21:34.003 | 1655 | 94.32 | 15.32 | 2.56 | 1576 |
| before | 17:21:36.813 | 1655 | 94.32 | 0.0 | 0.65 | 1576 |
| after | 17:21:38.166 | 1722 | 19.26 | 0.0 | 0.0 | 1380 |
| after | 17:21:39.440 | 1722 | 44.27 | 11.58 | 2.56 | 1445 |
| after | 17:21:42.500 | 1722 | 69.27 | 15.68 | 2.61 | 1510 |
| after | 17:21:45.568 | 1722 | 94.27 | 15.36 | 3.18 | 1575 |
| after | 17:21:48.631 | 1722 | 119.28 | 19.75 | 2.63 | 1641 |
| after | 17:21:51.698 | 1722 | 144.28 | 11.55 | 2.56 | 1707 |
| after | 17:21:54.758 | 1722 | 169.29 | 15.73 | 2.63 | 1773 |
| after | 17:21:57.826 | 1722 | 194.29 | 15.41 | 2.56 | 1839 |
| after | 17:22:00.625 | 1722 | 194.29 | 0.0 | 0.65 | 1839 |

### ps -ef 및 ps -L 발췌 · 변경 전

```text
2026-12-12T17:21:35.789+09:00
underwa+    1655    1648  1 17:21 ?        00:00:00 /Users/underwater05187808/Downloads/linux-lab/bin/agent-leak-app-x86
    PID    PPID     LWP STAT %CPU   RSS WCHAN                  COMMAND
   1655    1648    1655 SN    1.5 96584 do_select              agent-leak-app-
```

### 실행 로그 · Before / After

```text
2026-12-12 17:21:27,715 [INFO] [MemoryWorker] Current Heap: 25MB
2026-12-12 17:21:30,769 [INFO] [MemoryWorker] Current Heap: 50MB
2026-12-12 17:21:33,824 [INFO] [MemoryWorker] Current Heap: 75MB
2026-12-12 17:21:36,879 [INFO] [MemoryWorker] Current Heap: 100MB
2026-12-12 17:21:36,880 [CRITICAL] [MemoryGuard] Memory limit exceeded (100MB >= 100MB) / (Recommend Over 256MB)
2026-12-12 17:21:36,880 [CRITICAL] [MemoryGuard] Self-terminating process 1655 to prevent system instability.
>>> [SYSTEM] SELF-TERMINATED (Memory Limit Exceeded) <<<
--- After ---
2026-12-12 17:22:00,696 [INFO] [MemoryWorker] Current Heap: 200MB
2026-12-12 17:22:00,697 [CRITICAL] [MemoryGuard] Memory limit exceeded (200MB >= 200MB) / (Recommend Over 256MB)
2026-12-12 17:22:00,697 [CRITICAL] [MemoryGuard] Self-terminating process 1722 to prevent system instability.
>>> [SYSTEM] SELF-TERMINATED (Memory Limit Exceeded) <<<
```

## 3. Root Cause Analysis (원인 분석)

힙이 일정한 간격으로 커지고 RSS도 계단식으로 증가했다. MemoryGuard가 한도 도달과 자체 종료를 기록했고 실행 프로세스의 반환값은 -9(SIGKILL)였다. 커널 OOM Killer가 개입했다는 증거는 없다. 마지막 할당 직후 종료되므로 직전 RSS 표본은 한도와 다를 수 있다.

메모리가 계속 쌓이면 OS가 다른 페이지를 회수하고 스왑이 있는 경우 디스크 접근도 늘 수 있다. 보호 정책은 영향을 한 프로세스에 한정한다. 누수가 의심되지만 어떤 객체가 남는지는 소스나 힙 분석이 필요하다.

## 4. Workaround & Verification (조치 및 검증)

한도를 100에서 200 MB로 올리자 종료까지 12.26초 더 걸렸다. 두 번 모두 종료되어 한도 증가는 임시 조치다. 보관 개수에 상한을 두고 처리한 객체의 참조를 해제한 뒤 장시간 RSS 추세를 다시 측정한다.

| 항목 | Before | After |
| --- | --- | --- |
| MEMORY_LIMIT | 100 | 200 |
| 부모 → 작업 PID | 1648 → 1655 | 1715 → 1722 |
| 관찰 시간(초) | 11.37 | 23.629 |
| 관찰 결과 | SIGKILL | SIGKILL |
| 마지막 관측 RSS(MiB) | 94.32 | 194.29 |
| 프로세스 구간 최고 CPU(%) | 15.35 | 19.75 |

생존 표시는 관찰 직후 실험 도구가 정리한 경우다. 원본은 oom_before 및 oom_after 폴더의 console.log, monitor.csv, ps.log, meta.json에서 확인할 수 있다.

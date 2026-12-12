# [Bug] Deadlock · 두 작업의 순환 대기

## 1. Description (현상 설명)

판정 · 확인　/　Linux x86　/　2026-12-12

메모리 512 MB, CPU 30%로 고정했다. PID 2385의 마지막 7.9초 동안 RSS 범위는 19.42~19.42 MiB, 구간 CPU 최고치는 0.0%였다. 마지막 관찰 구간에 콘솔 출력이 늘지 않았다.

## 2. Evidence & Logs (증거 자료)

시간은 2026-12-12 기준 현지 시각(+09:00). monitor.sh에서 기동 첫 1초를 제외하고 작업 PID만 발췌했다. CPU는 한 코어 기준 구간값, 전체는 /proc/stat 기준, B는 콘솔 누적 바이트다.

| 구간 | 시각 | PID | RSS MiB | CPU % | 전체 % | 로그 B |
| --- | --- | --- | --- | --- | --- | --- |
| before | 17:23:37.866 | 2385 | 19.33 | 0.0 | 0.0 | 1358 |
| before | 17:23:50.885 | 2385 | 19.42 | 0.0 | 0.65 | 2733 |
| before | 17:23:54.969 | 2385 | 19.42 | 0.0 | 0.0 | 2733 |
| before | 17:23:58.802 | 2385 | 19.42 | 0.0 | 0.0 | 2733 |
| after | 17:24:00.637 | 2516 | 19.26 | 0.0 | 0.65 | 1354 |
| after | 17:24:13.661 | 2516 | 119.44 | 0.0 | 0.0 | 3396 |
| after | 17:24:17.745 | 2516 | 146.06 | 0.0 | 0.0 | 3613 |
| after | 17:24:21.575 | 2516 | 194.45 | 0.0 | 0.0 | 3873 |

### ps -ef 및 ps -L 발췌 · 변경 전

```text
2026-12-12T17:23:57.267+09:00
underwa+    2385    2378  0 17:23 ?        00:00:00 /Users/underwater05187808/Downloads/linux-lab/bin/agent-leak-app-x86
    PID    PPID     LWP STAT %CPU   RSS WCHAN                  COMMAND
   2385    2378    2385 SNl   0.2 19884 futex_wait             agent-leak-app-
   2385    2378    2422 SNl   0.0 19884 futex_wait             agent-leak-app-
   2385    2378    2423 SNl   0.0 19884 futex_wait             agent-leak-app-
```

### 실행 로그 · Before / After

```text
2026-12-12 17:23:43,979 [INFO] [AgentWorker][Worker-Thread-1] LOCK ACQUIRED: [Shared_Memory_A]. (Holding...)
2026-12-12 17:23:43,979 [INFO] [AgentWorker][Worker-Thread-2] LOCK ACQUIRED: [Socket_Pool_B]. (Holding...)
2026-12-12 17:23:45,992 [INFO] [AgentWorker][Worker-Thread-2] WAITING for [Shared_Memory_A]... (Status: BLOCKED)
2026-12-12 17:23:45,992 [INFO] [AgentWorker][Worker-Thread-1] WAITING for [Socket_Pool_B]... (Status: BLOCKED)
--- After ---
2026-12-12 17:24:02,492 [INFO] [Scheduler] All tasks completed.
2026-12-12 17:24:20,835 [INFO] [MemoryWorker] Current Heap: 175MB
2026-12-12 17:24:21,255 [INFO] [CpuWorker] Current Load: 10.67%
```

## 3. Root Cause Analysis (원인 분석)

스레드 1은 Shared_Memory_A를 잡은 채 Socket_Pool_B를 기다린다. 스레드 2는 B를 잡은 채 A를 기다린다. 각 자원은 한 번에 하나의 스레드만 사용할 수 있다(상호 배제). 이미 가진 락을 유지하고 다음 락을 요청하며(점유 대기), 상대의 락을 빼앗지 못하면(비선점) 1 → 2 → 1의 순환 대기가 풀리지 않는다.

PID 존재와 낮은 CPU만으로는 유휴 상태도 가능하다. 두 락 획득 기록과 서로 반대인 BLOCKED 기록, 이후 진행 정체가 핵심 근거다. ps의 대기 위치만으로 락 소유자를 알 수는 없다.

## 4. Workaround & Verification (조치 및 검증)

true에서 false로 바꾸자 같은 순환 대기 로그 없이 작업이 진행됐다. 관찰 시간은 양쪽이 같고 판단 기준은 진행 여부다. 장기적으로는 모든 코드 경로에서 A 다음 B 순으로 획득하고 예외 시에도 해제한다.

| 항목 | Before | After |
| --- | --- | --- |
| MULTI_THREAD_ENABLE | true | false |
| 부모 → 작업 PID | 2378 → 2385 | 2509 → 2516 |
| 관찰 시간(초) | 22.002 | 22.001 |
| 관찰 결과 | 관찰 종료 시 생존 | 관찰 종료 시 생존 |
| 마지막 관측 RSS(MiB) | 19.42 | 194.45 |
| 프로세스 구간 최고 CPU(%) | 0.0 | 23.55 |

생존 표시는 관찰 직후 실험 도구가 정리한 경우다. 원본은 lock_before 및 lock_after 폴더의 console.log, monitor.csv, ps.log, meta.json에서 확인할 수 있다.

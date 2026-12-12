# [Analysis] 작업 로그로 본 스케줄링

## 1. 관찰 조건

cpu_after의 작업 PID 2075에서 시작과 완료 사이의 작업 이름, 진행률, 로그 간격을 비교했다. 등록 순서는 아래 첫 줄에서 확인한다.

## 2. 실행 로그

```text
2026-12-12 17:22:42,983 [INFO] [Scheduler] Registered Tasks: ['Thread-A', 'Thread-B', 'Thread-C']
2026-12-12 17:22:42,983 [INFO] [Thread-B] Task Started. Calculating... (20%)
2026-12-12 17:22:43,035 [INFO] [Thread-B] Calculating... (40%)
2026-12-12 17:22:43,086 [INFO] [Thread-B] Calculating... (60%)
2026-12-12 17:22:43,138 [INFO] [Thread-B] Calculating... (80%)
2026-12-12 17:22:43,190 [INFO] [Thread-B] Task Completed. (100%)
2026-12-12 17:22:43,241 [INFO] [Thread-C] Task Started. Calculating... (20%)
2026-12-12 17:22:43,293 [INFO] [Thread-C] Calculating... (40%)
2026-12-12 17:22:43,345 [INFO] [Thread-C] Calculating... (60%)
2026-12-12 17:22:43,397 [INFO] [Thread-C] Calculating... (80%)
2026-12-12 17:22:43,449 [INFO] [Thread-C] Task Completed. (100%)
2026-12-12 17:22:43,501 [INFO] [Thread-A] Task Started. Calculating... (20%)
2026-12-12 17:22:43,553 [INFO] [Thread-A] Calculating... (40%)
2026-12-12 17:22:43,605 [INFO] [Thread-A] Calculating... (60%)
2026-12-12 17:22:43,657 [INFO] [Thread-A] Calculating... (80%)
2026-12-12 17:22:43,709 [INFO] [Thread-A] Task Completed. (100%)
```

## 3. 순서와 간격

연속된 같은 이름을 한 번만 세면 B → C → A 순서다. 인접 로그 간격의 중앙값은 52.0 ms다. 로그 간격을 OS의 CPU 할당 시간으로 해석할 수는 없다.

등록 순서대로 완료하는 FCFS 패턴을 확정할 수 없다. 원본의 완료 시점과 작업 전환을 다시 확인한다. 짧은 할당량으로 돌아가며 처리하는 라운드 로빈이라면 완료 전에 다른 작업이 끼어드는 모습이 예상된다. 다만 할당량이 충분히 길거나 우선순위가 등록 순서와 같아도 같은 결과가 가능하다. 이 추론은 앱이 보여 준 작업 순서에 한정한다.

## 4. 어디에 적합한가

FCFS는 구현이 간단하고 순서가 예측 가능해 실행 시간이 비슷한 배치에 적합하다. 긴 작업 하나가 뒤의 짧은 작업까지 늦추는 호송 효과가 단점이다. 응답성이 중요한 웹 서비스라면 긴 작업을 별도 큐로 분리하고 짧은 요청의 대기 시간을 관리하겠다.

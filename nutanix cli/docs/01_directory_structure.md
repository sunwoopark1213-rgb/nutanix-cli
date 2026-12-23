# 01. 디렉토리 / 코드 구조

```
nutanix-cli-lab/
├─ README.md                      # 빠른 시작
├─ run.py                         # ★ 진입점 (VSCode F5)
├─ requirements.txt               # 외부 패키지 없음
├─ .vscode/
│  ├─ launch.json                 # 실행/테스트 디버그 설정
│  └─ settings.json
├─ docs/                          # 학습 문서 (01~08)
├─ tests/
│  └─ test_labs.py                # 14개 랩 모범풀이 자동검증
└─ nxlab/                         # 시뮬레이터 본체
   ├─ __main__.py                 # python -m nxlab
   ├─ shell.py                    # REPL, 컨텍스트(jump/cvm/ahv/ontap), 명령 디스패치, Guard
   ├─ state.py                    # 상태 엔진: 저장/로드, tick(시간), 용량·Resiliency 계산, NCC findings
   ├─ inventory.py                # ★ 실제 장비(HX3321×6, HX650 V3 CN×7, NetApp×11) + 가정값
   ├─ util.py                     # 표 출력, 인자 파서, 노드 검색
   ├─ lab.py                      # Lab 1~14 (setup/steps/hints/check/solve)
   └─ commands/
      ├─ jump.py                  # ping, ssh, prism(GUI대체), xcc, foundation, compat, license, change, ticket, field
      ├─ nutanix.py               # CVM: cluster, ncc, genesis, allssh, log_collector, cvm_shutdown, lcm, acli, ncli
      ├─ ahv.py                   # AHV: manage_ovs show_uplinks, virsh
      ├─ ontap.py                 # NetApp ONTAP: storage failover/disk/aggregate/shelf, volume, event log
      ├─ vmware.py                # 소스 VMware(vCenter/ESXi/NFS) 조회·정리 명령
      └─ move.py                  # Nutanix Move 시뮬레이션 (plan create→precheck→seed→cutover)
```

## 동작 개념
| 개념 | 설명 |
|---|---|
| **컨텍스트** | 프롬프트가 바뀌며 사용 가능한 명령이 달라짐. CVM 에서만 `acli/ncli`, AHV 에서만 `manage_ovs` |
| **tick / wait** | 시뮬레이션 시간. Remove Host·resync·Foundation·Move seed 같은 백그라운드 작업이 tick 마다 진행. `wait` = 전부 끝날 때까지 |
| **Guard** | 위험 명령은 `change approve`, `ncc`, `cluster status`, `log_collector`, `compat`, `license` 선행 기록이 없으면 차단 (`guard off` 로 해제 가능) |
| **violations** | 정상 디스크 오인 제거, DR 스냅샷 삭제, 원인 불명 재기동 등 → `lab check` 에서 FAIL 로 표시 |
| **상태 파일** | `.nxlab_state.json` (cwd). 환경변수 `NXLAB_STATE` 로 경로 변경 |

## 확장 방법
- **새 명령 추가**: `commands/*.py` 의 `COMMANDS` dict 에 `이름=함수(sh, args)` 추가
- **새 장애 시나리오**: `lab.py` 에 `setup(st)`(상태 변조) + `check(st)` + `solve(sh)` 작성 후 `LABS` 에 번호 등록
- **실제 값 반영**: `inventory.py` (IP/용량/시리얼/VM 목록) 수정

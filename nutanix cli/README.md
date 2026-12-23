# Nutanix / NetApp / Lenovo CLI 실습 시뮬레이터 (가산 센터)

제공된 자산 문서 + 유지보수 가이드를 기반으로 만든 **Python CLI 시뮬레이터**입니다.
실제 장비를 건드리지 않고 `ssh → CVM → acli/ncli → ONTAP` 흐름과 장애 대응 절차를 연습합니다.

> ⚠️ **학습용 시뮬레이터**입니다. 명령 구문/출력은 실제와 근사하지만 동일하지 않습니다.
> 운영 장비에서는 반드시 해당 AOS·ONTAP 버전의 공식 문서와 CLI help 로 재확인하세요.
> (문서 지침: *검증되지 않은 변경·삭제·강제 조치 명령은 실행하지 않는다*)

## 빠른 시작 (VSCode)
1. 압축 해제 → VSCode 로 `nutanix-cli-lab/` 폴더 열기
2. Python 3.9+ 확인 (외부 패키지 없음, 표준 라이브러리만 사용)
3. `run.py` 열고 **F5** (또는 터미널에서 `python run.py`)
4. 프롬프트에서:
```
jumphost:~$ help
jumphost:~$ lab list
jumphost:~$ lab start 1
jumphost:~$ lab steps        # 단계 보기
jumphost:~$ lab hint         # 힌트 (누를수록 구체적)
jumphost:~$ lab check        # 채점
jumphost:~$ lab solve        # 모범 풀이 자동 실행 (막힐 때)
```
상태는 `.nxlab_state.json` 에 자동 저장됩니다. `reset` 또는 `lab start N` 으로 초기화.

## 장비 구성 (문서 기준)
| 구분 | 모델 | 수량 | 시뮬레이터 ID |
|---|---|---|---|
| Lenovo 기존 노드 | ThinkAgile HX3321 (1U) | 6 | HW1~HW6 |
| Lenovo 신규 노드 | ThinkAgile HX650 V3 CN (2U) | 7 | HW7~HW13 |
| NetApp | FAS2552A ×5 / AFF-A200A ×2 / FAS8300 ×4 (각각 듀얼 컨트롤러 HA 시스템) | 11 | STG1~STG11 |
| Nutanix | AOS/NCI Pro, NCM Starter 라이선스 | SW1~SW6 | `license show` |

IP·용량·VM 목록·AOS 버전·시리얼·라이선스 번호는 **임의 더미/가정값**입니다 → `docs/08_devices_and_assumptions.md` 에서 교체 방법 확인.

## 구성 요소 한눈에
| 영역 | 내용 |
|---|---|
| 셸 컨텍스트 | jumphost → `ssh nutanix@<CVM>` → `ssh root@<AHV>` → `ssh admin@10.10.10.101`(ONTAP) |
| Nutanix CLI | `cluster status`, `ncc`, `genesis`, `allssh`, `log_collector`, `cvm_shutdown`, `acli *`, `ncli *`, `lcm` |
| 장애 주입 | 디스크 장애 / 업링크 Down / Drain 멈춤 / Pool Full / VM 무응답 / NetApp Giveback·Broken Disk |
| 마이그레이션 | **VMware→Nutanix(Move)**, **HX3321→HX650 V3 CN (경로A: 확장 후 Remove / 경로B: 신규 클러스터+PD)** |
| 안전장치(Guard) | 변경승인·NCC·cluster status 등 선행 절차 누락 시 위험 명령 차단 + 위반 기록 |

## 문서 순서
1. `docs/01_directory_structure.md` – 디렉토리/코드 구조
2. `docs/02_lab_order.md` – **실습 순서 (Lab 1~14)**
3. `docs/03_command_reference.md` – 명령어 참조 (시뮬레이터 지원 범위, 실제 사용 시 주의)
4. `docs/04_troubleshooting.md` – 트러블슈팅 (증상→진단→조치→금지→벤더연락)
5. `docs/05_variables_checklist.md` – 실무 변수 / 사전·사후 체크리스트
6. `docs/06_migration_vmware_to_nutanix.md` – VMware→Nutanix 이관
7. `docs/07_migration_old_to_new_hw.md` – 구장비→신장비 이관 (경로 A/B)
8. `docs/08_devices_and_assumptions.md` – 장비 인벤토리, 가정값, 문서 점검 메모

## 테스트
```
python -m tests.test_labs      # 14개 랩의 모범 풀이가 모두 PASS 하는지 검증
```

# 08. 장비 인벤토리, 가정값, 문서 점검 메모

## 1. 실제 장비 (문서 기준, 시뮬레이터 반영)
| ID | 모델 | 위치 | 비고 |
|---|---|---|---|
| HW1~HW6 | ThinkAgile HX3321 (1U) | 가산 | 기존 HCI 노드, 클러스터 GASAN-OLD |
| HW7~HW13 | ThinkAgile HX650 V3 CN (2U) | 가산 | 신규 확장 노드 (초기: 랙마운트·미이미징) |
| STG1~5 | NetApp FAS2552A | 가산 | 하이브리드 백업/데이터, 4hr SSP |
| STG6~7 | NetApp AFF-A200A | 가산 | 올플래시, 4hr SSP (VMware NFS 데이터스토어 가정) |
| STG8~11 | NetApp FAS8300 | 가산 | 메인 하이엔드, Post Warranty |
| SW1~6 | Nutanix AOS/NCI Pro/NCM Starter | 가산 | `license show` (SKU 는 문서 기재, **S/N 은 임의 더미값**) |

## 2. 가정값 (실제 값으로 교체 필요) — `nxlab/inventory.py`
| 항목 | 가정 | 비고 |
|---|---|---|
| XCC IP | HX3321 192.168.10.11~16 / HX650 192.168.10.21~27 | 문서 "192.168.x.11~16" 참조 |
| AHV IP | 10.10.10.11~16 / 10.10.10.31~37 | |
| CVM IP | 10.10.10.21~26 / 10.10.10.41~47 | |
| 클러스터 VIP | GASAN-OLD 10.10.10.10, GASAN-NEW 10.10.10.50 | |
| 노드 raw 용량 / 메모리 | HX3321 15.36TiB·512GB, HX650 30.72TiB·1024GB | 실제 구성으로 교체 |
| AOS | 6.8.1 (Lab2는 6.5.5.2→6.8.1 업그레이드), HX650 V3 지원 ≥6.8 | **HCL 확인 필요** |
| VM 23대, VLAN 이름, 스냅샷 | 예시 데이터 | |
| NetApp | 11개 항목 = 듀얼 컨트롤러(a/b) HA 시스템 11대 (예: `gasan-ntap-08a/08b`) | 섀시당 HA 쌍으로 가정 |
| 시리얼/랙 | Lenovo `J30xxxxXK`/`J3Axxxx HP`, NetApp `72100xxxxx`, 랙 `RACK-A01/U..` | **전부 임의 더미값** |
| 라이선스 S/N | `SIM-LIC-xxxxx-A~F` | 임의 더미값 |
| ONTAP 관리 IP / vCenter / Move | 10.10.10.101 / 10.10.20.10 / 10.10.10.200 | |
| 임계치 | 용량 경고 80% / 위험 90%, 제거 후 75% | **시뮬레이터 규칙**, 실제 공통 기준 아님 |

실제 값 반영: `inventory.py` 의 `make_node`, `VM_SPECS`, `build_ontap`, `build_vmware`, 상단 상수 수정 → `reset`.
시리얼/랙/라이선스 S/N 은 더미입니다. 자산대장 값으로 `make_node`, `build_ontap`, `jump.py: LICENSES` 를 수정하면 `xcc status`, `system node show`, `license show` 에 표시됩니다.

## 3. 원본 문서 명령어 반영 메모
1. 원본의 `acli vm.live_migrate`, `vm.live_migrate_all`, `vm.ureboot`, `ncli op list`, `host list`, `storage disk show -state broken` 은 시뮬레이터에서 **모두 실행 가능**하게 반영했습니다 (`03_command_reference.md` 표 참고).
2. 실제 AOS/ONTAP 에서의 지원 여부와 정확한 구문은 버전에 따라 다르므로, 운영 장비 적용 전 `acli help` / ONTAP `?` / 공식 문서로 확인하세요.
3. 라이선스 적용 기간은 문서 기재값을 그대로 사용 (날짜 경고 없음). NetApp 은 섀시당 듀얼 컨트롤러 HA 쌍으로 모델링.
4. 원본 일부 문장이 중간에 잘림("CVM을 정…") — 전원차단이 필요할 때만 CVM 종료한다는 의도로 구현.

## 4. 시뮬레이터 한계
- 출력 포맷은 근사치, 모든 서비스·옵션·에러를 재현하지 않음
- Move/PD/LCM/Foundation 은 단순화 모델 (이 환경에서 실제 장비 작업은 불가하므로 학습 흐름 중심)
- 성능/지연/대역폭은 모델링하지 않음 (tick 기반 진행률만)
- **실제 장비 작업 전 반드시 공식 문서/지원 채널로 구문·절차 재확인**

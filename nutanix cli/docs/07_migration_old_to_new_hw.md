# 07. 구장비 → 신장비 이관 (Nutanix HX3321 → HX650 V3 CN)

**현황(문서)**: 기존 `ThinkAgile HX3321` ×6 (1U) → 신규 `ThinkAgile HX650 V3 CN` ×7 (2U). 위치 가산.
**선결 질문**: *두 모델을 같은 클러스터에서 혼합 운영/확장할 수 있는가?* → 문서 지침: **모델명만으로 확정 금지**, Nutanix HCL·AOS·하이퍼바이저 호환성·지원 확장 경로 확인.

```
                 ┌─ 혼합 지원 ─▶ [경로 A] 기존 클러스터 확장 → VM 이동 → HX3321 Remove Host
호환성 확인(compat) ┤
                 └─ 혼합 불가/비권장 ▶ [경로 B] 신규 클러스터(7노드) 구축 → PD/DR 복제 이관 → 구 클러스터 폐기
```
시뮬레이터: `compat check` → (공식 문서 확인) → `compat confirm supported|unsupported "<근거>"`.

---
## 공통 사전 준비
| 항목 | 내용 |
|---|---|
| 호환성/AOS | HX650 V3 CN 지원 최소 AOS (시뮬레이터 가정 ≥ 6.8) → 필요 시 **기존 클러스터 AOS 업그레이드 선행** (`lcm aos-upgrade`) |
| 라이선스 | NCI Pro 코어/플래시 수량, 적용 기간, 클러스터 UUID, 신규 7노드 수량, Prism Central (`license show/check/verify`) |
| 네트워크 | 노드별 XCC/AHV/CVM IP, VLAN, MTU, 스위치 포트, 데이터·관리망 분리, IP 중복 |
| 용량 | 이관 후 usable, RF, 장애 여유 (`prism storage`) |
| 백업 | 이관 전 백업/DR 스냅샷 (DR 스냅샷 삭제 금지) |
| 로그 | `log_collector`, XCC Service Data |
| 자산대장 | 신규 7대 시리얼/랙/U/스위치 포트 기입 |

---
# [경로 A] 확장 → VM 이동 → 구노드 Remove  (Lab 2 → Lab 13)
### A-1. 확장 (Lab 2)
1. 호환성/라이선스 기록 → 2. 변경 승인 → 3. 기존 클러스터 건강 확인(cluster status, NCC, Resiliency)
4. 필요 시 AOS 업그레이드 → 5. 랙 장착/케이블링 (전원, 데이터, 관리, XCC)
6. **Foundation 이미징** (`foundation image --nodes all-new --aos <클러스터와 지원되는 조합>`)
7. `ncli cluster discover-nodes` → `ncli cluster add-node node-uuid=...` (노드별)
8. 검수: cluster status, `host ls`, Resiliency, 용량, Alerts/Tasks, VM

### A-2. VM 이동 (Lab 3)
- `acli vm.migrate vm_list=... host=<신규 AHV IP>` (중요 VM 은 순차, 메모리 큰 VM/DB 는 동시 이동 제한)
- **CPU passthrough VM**: 세대 상이로 라이브 불가 → 담당자 협의 후 정지 → `cpu_passthrough=false` → 기동 → 이동
- 완료 후 `vm.get` 으로 실제 호스트/전원, 서비스 확인

### A-3. 구노드 제거 (Lab 13) — 노드마다 반복
```
change approve "CHG-010"
cluster status ; ncc health_checks run_all ; (Resiliency OK 확인)
(노드의 VM 0개 확인)  acli host.list_vms <AHV IP>
ncli host remove-start id=HW1          # 시뮬레이터 precheck: VM 잔존/용량/Resiliency
ncli host get-remove-status ; wait
ncli host ls ; ncli cluster get-domain-fault-tolerance-status type=node
→ 다음 노드 (Resiliency OK 복귀 후)
```
**물리 철거 승인**: `05_variables_checklist.md` D 절 체크리스트 전부 충족 후.
**변수**: ① VM 이동≠데이터 이동 ② 제거 후 용량(시뮬레이터 규칙 75%) ③ 한 번에 한 노드 ④ 제거 중 CVM 종료/전원차단 금지 ⑤ 완료 시간 보장 불가.

---
# [경로 B] 신규 클러스터 + PD Migrate  (Lab 14)
### B-1. 신규 클러스터 구축
```
compat check ; compat confirm unsupported "<근거>"
change approve "CHG-011"
foundation image --nodes all-new --aos 6.8.1 --hypervisor ahv ; wait
ssh nutanix@10.10.10.41                       # 신규 노드 CVM
cluster -s 10.10.10.41,...,10.10.10.47 create # 클러스터 생성 (GASAN-NEW, VIP 10.10.10.50)
acli net.create VLAN100-SERVICE vlan=100      # ★ 대상 네트워크 준비
acli net.create VLAN200-DB vlan=200
ncli container create name=ctr-nonprod        # ★ 대상 컨테이너 준비
(실무: DNS/NTP, Prism Central 등록, 라이선스 적용, 알림 설정)
```
### B-2. 복제/이관 (Protection Domain)
```
ssh nutanix@10.10.10.21                       # 구 클러스터 CVM
ncli remote-site create name=NEW address-list=10.10.10.50:2009
ncli pd create name=PD-MIG1
ncli pd protect name=PD-MIG1 vm-names=WEB-01,WEB-02,...
ncli pd migrate name=PD-MIG1 remote-site=NEW  # VM 정지→최종복제→대상 기동 (컷오버 정지시간 발생)
wait ; 대상에서 VM/네트워크/서비스 검증
```
**변수**: 대상 네트워크·컨테이너 미존재(precheck 실패) / 대상 용량·Resiliency / 포트(2009/2020)·방화벽 / 중요 VM 정지시간 협의 / CPU passthrough 는 신규 클러스터에서 재설정 / 라이선스(신규 클러스터 적용) / 구 클러스터 폐기 전 보존 기간.
> 시뮬레이터의 PD/remote-site 는 개념 단순화 버전입니다. 실제 이관은 환경에 따라 Prism Central DR(Protection Policy), Async DR, Move 등 지원 방식을 선택하세요.

### B-3. 구 클러스터 폐기
VM 0개/백업 확인 → 데이터 소거 정책 → 라이선스 재할당/반납 → 자산대장 갱신.

---
## 경로 선택 가이드
| 기준 | 경로 A (확장+Remove) | 경로 B (신규 클러스터) |
|---|---|---|
| 호환성 | 혼합 지원 확인 필수 | 불필요(7노드 동일 모델) |
| 정지시간 | 대부분 라이브 이동(예외 VM 제외) | VM 단위 컷오버 정지 발생 |
| 위험 | 제거 시 리밸런스·용량 | 이관 중 이중 운영·복제 |
| 라이선스 | 단일 클러스터 갱신 | 신규 클러스터 적용 + 구 폐기 |
| 롤백 | 어려움(노드 제거 후) | 구 클러스터 유지로 용이 |

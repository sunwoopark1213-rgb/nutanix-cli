# 02. 실습 순서 (Lab 1 ~ 14)

권장 순서: **기초 → 일상 유지보수 → 장애 대응 → NetApp → 마이그레이션**.
각 Lab 은 `lab start N` → `lab steps` → 직접 수행 → `lab check` → 막히면 `lab hint` → 마지막에 `lab solve`.

| Phase | Lab | 주제 | 핵심 학습 |
|---|---|---|---|
| A. 기초 | 1 | 기본 점검 (Ping/cluster status/NCC) | 작업 전·후 점검 3종 세트 |
| B. 증설/이동 | 2 | 신규 7노드 확장 (호환성→라이선스→AOS→Foundation→Expand) | 이종 모델 혼합 사전확인 |
| | 3 | VM Live Migration (HX3321→HX650 V3) | CPU passthrough 변수 |
| C. 유지보수 | 4 | 디스크 장애 Hot-Swap 교체 | 오인 교체 방지, resync |
| | 5 | Maintenance Mode 정석 + CVM 종료 + 복귀 | 선행 절차, 로그 수집 |
| | 6 | Drain 멈춤(Pending) | 강제종료 전에 원인 진단 |
| D. 장애 | 7 | Pool Full | DR 스냅샷 보호, 티켓 기준 |
| | 8 | CVM 통신 불능 | 재기동 금지, XCC 로 원인 분리 |
| | 9 | VM 무응답 | shutdown→승인→off→on 순서 |
| E. NetApp | 10 | 파트 교체 후 Aggr/Vol Offline | Giveback 먼저, 수동 online 금지 |
| | 11 | Broken Disk / RAID Degraded | 증적 수집 → 파트너 4hr 지원 |
| F. 이관 | 12 | **VMware → Nutanix (Move)** | precheck 변수 해결 |
| | 13 | **구→신 경로 A**: 확장 후 HX3321 Remove | VM 이동 ≠ 데이터 이동 |
| | 14 | **구→신 경로 B**: 신규 클러스터 + PD Migrate | 대상 준비(VLAN/컨테이너) |

---
## Lab 1. 기본 점검
```
ping -c 5 192.168.10.11            # XCC (OOB 관리망)
ping -c 5 10.10.10.11              # AHV
ping -c 5 10.10.10.1               # 게이트웨이
ssh nutanix@10.10.10.21            # HW1 CVM
allssh ping -c 3 10.10.10.22       # 모든 CVM 에서 "한 IP" 로 핑 (전 쌍 검증 아님)
cluster status
ncc health_checks run_all
ncli cluster get-domain-fault-tolerance-status type=node
```
**합격 기준**: 응답/손실/지연 기록, 모든 서비스 UP, NCC FAIL 없음 또는 원인 파악, Resiliency FT=1.

## Lab 2. 신규 7노드 확장 (가정: 기존 AOS 6.5.5.2 → 업그레이드 필요)
```
compat check                                    # 확인 항목 출력 (판정 안 함)
compat confirm supported "<HCL/케이스 근거>"     # 실제 문서 확인 후 기록
license show / license check / license verify "<근거>"
change approve "CHG-001 신규 7노드 확장"
ssh nutanix@10.10.10.21 ; cluster status ; ncc health_checks run_all
lcm aos-upgrade 6.8.1 ; wait ; exit
foundation discover
foundation image --nodes all-new --aos 6.8.1 --hypervisor ahv ; wait
ssh nutanix@10.10.10.21 ; ncli cluster discover-nodes
ncli cluster add-node node-uuid=<UUID 앞 8자리>     # 7회
wait ; cluster status ; ncli host ls ; ncli cluster get-domain-fault-tolerance-status type=node
```
**변수**: AOS 불일치(add-node 차단), 이종 모델 호환 미확인, 라이선스 미적용, Resiliency 비정상 시 확장 금지.

## Lab 3. Live Migration + CPU passthrough
```
acli host.list
acli vm.live_migrate WEB-01 host=10.10.10.31     # 원본 표기 (vm.migrate 와 동일 동작)
acli vm.migrate vm_list=WEB-02,WAS-01 host=10.10.10.32
acli vm.migrate DB-ORA-01 host=10.10.10.31     # ← 실패: CPU 세대 상이 + passthrough
```
복구: `change approve` + `change owner-ok DB-ORA-01` → `vm.shutdown` → `vm.update DB-ORA-01 cpu_passthrough=false` → `vm.on` → 재이동.
원본 가이드 표기인 `acli vm.live_migrate`, `vm.live_migrate_all host=<비울 호스트>`(위험: 승인 필요), `vm.ureboot`(=하드 재부팅) 모두 시뮬레이터에서 실행됩니다.
실제 장비에서는 AOS 버전별 지원 구문(`vm.migrate`, `vm.reset` 등)을 `acli help` 로 확인 후 사용하세요.

## Lab 4. 디스크 장애 교체
`prism alerts` → `xcc events HW3` → `ncli disk ls`(슬롯 2중 식별) → `log_collector` → `change approve` → `field replace-disk HW3 2` → `wait` → Resiliency OK.
**트랩**: `field replace-disk HW3 1` (정상 디스크) → Degraded + 위반.

## Lab 5. Maintenance Mode 정석 (HW2 DIMM 교체)
```
change approve "CHG-004"
ssh nutanix@10.10.10.21 ; cluster status ; ncc health_checks run_all
acli host.enter_maintenance_mode 10.10.10.12 ; acli host.list     # kMaintenance 확인
exit ; ssh nutanix@10.10.10.22
log_collector run --start_time=-4h ; cvm_shutdown -P now          # 세션 종료됨
field power-on HW2 ; wait                                          # 부품교체 후 기동
ssh nutanix@10.10.10.21 ; acli host.exit_maintenance_mode 10.10.10.12
cluster status ; ncli cluster get-domain-fault-tolerance-status type=node
```

## Lab 6. Drain 멈춤
`enter_maintenance_mode 10.10.10.14` → Pending → `acli vm.get WAS-01` (`cdrom_iso_attached: true`) → `acli vm.disk_update WAS-01 ide.0 empty=true` → `tick` → 진입 완료 → exit.
**금지**: 멈춘 VM 즉시 `vm.off`.

## Lab 7. Pool Full
`prism alerts` → `ncli storagepool ls / container ls` → `acli snapshot.list`(DR 컬럼 확인) → `change approve` → **비DR 스냅샷만** `acli snapshot.delete` → 사용률 재확인 → `ticket open kolon "증설 협의"`.

## Lab 8. CVM 통신 불능
`ping` CVM/AHV(실패) vs XCC(성공) → `xcc events HW4`(NIC link down) → `cluster status`(CVM Down) → `ticket open` → `field reseat-cable HW4` → `cluster status` / `ncc` / Resiliency.
**금지**: `genesis restart`, 브리지 설정 임의 변경.

## Lab 9. VM 무응답
`acli vm.get ERP-APP-01` → `vm.shutdown`(실패) → `change approve` → `change owner-ok ERP-APP-01` → `vm.off` → `vm.on` (대안: `vm.ureboot` 하드 재부팅) → 게스트/DB 정합성.

## Lab 10. NetApp Giveback
```
ssh admin@10.10.10.101
storage failover show              # Waiting for giveback
storage aggregate show -state offline ; volume show -state offline ; event log show
change approve "CHG-008"
storage aggregate online -aggregate aggr1_gasan-ntap-08   # ← Error (트랩)
storage failover giveback -ofnode gasan-ntap-08a
storage failover show ; storage aggregate show ; volume show
```

## Lab 11. NetApp Broken Disk
`storage failover show` → `storage disk show -broken` → `storage aggregate show-status` → `storage shelf show` → `event log show` → `autosupport invoke ...` → `ticket open netapp "..."`.
**금지**: 디스크 즉시 인출, Takeover/Giveback 강제.

## Lab 12 ~ 14
→ `06_migration_vmware_to_nutanix.md`, `07_migration_old_to_new_hw.md`.

---
## 진행 팁
- 막혔을 때: `status`(현재 상태/선행기록/위반), `prism alerts|tasks|resiliency|storage`.
- 가드 때문에 막히면 메시지에 나온 선행 명령을 수행 (실무의 승인/사전점검 습관화).
- 같은 랩을 `lab solve` 로 본 뒤, `lab start N` 으로 다시 **직접** 풀어보기.

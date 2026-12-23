# 03. 명령어 참조 (시뮬레이터 지원 범위 + 실제 사용 시 주의)

## 컨텍스트
| 위치 | 접속 | 프롬프트 |
|---|---|---|
| 점프호스트 | (시작) | `jumphost:~$` |
| CVM | `ssh nutanix@<CVM IP>` | `nutanix@NTNX-HX3321-01-CVM:~$` |
| AHV | `ssh root@<AHV IP>` (또는 CVM에서 `hostssh`) | `[root@...-AHV ~]#` |
| ONTAP | `ssh admin@10.10.10.101` | `gasan-ntap::>` |

## 네트워크/점검
| 명령 | 설명 | 주의 |
|---|---|---|
| `ping -c N <ip>` | ICMP | 성공≠서비스 정상. 고정 50ms 기준 금지, 정상 측정값 기준 |
| `allssh <cmd>` | 모든 CVM 에서 cmd 실행 | `allssh ping <IP>` = 지정한 한 IP 로의 핑 (전 쌍 검증 아님) |
| `hostssh <cmd>` | 모든 AHV 호스트에서 실행 | |
| `cluster status` | 서비스 상태 | 네트워크 검증 명령 아님 |
| `genesis status` | 이 CVM 의 Genesis 상태 | 클러스터 전체 상태 대신 불가 |
| `ncc health_checks run_all` | 헬스체크 | 결과 심각도/원인 검토, "정상" 단정 금지 |
| `ncli cluster get-domain-fault-tolerance-status type=node` | Data Resiliency | 작업 전·후 필수 |
| `manage_ovs show_uplinks` | AHV 업링크 (AHV 전용) | 타 하이퍼바이저 적용 금지 |

## acli (CVM) — `acli help` 로 지원 목록 확인
`vm.list` `vm.get` `vm.on` `vm.off`(하드) `vm.shutdown`(ACPI) `vm.reboot` `vm.reset`(하드) `vm.migrate` `vm.update` `vm.disk_update`
`snapshot.list` `snapshot.delete` `vm.snapshot_list` `host.list` `host.get` `host.list_vms`
`host.enter_maintenance_mode` `host.exit_maintenance_mode` `net.list` `net.create`

| 원본 가이드 표기 | 시뮬레이터 동작 | 실제 장비 사용 시 |
|---|---|---|
| `acli vm.live_migrate <VM> host=<IP>` | 실행됨 (= `vm.migrate`) | AOS 버전별 지원 확인, 표준은 `vm.migrate` 계열 |
| `acli vm.live_migrate_all host=<IP>` | 실행됨 (호스트 VM 전체 이동, **승인 필요**) | 노드 비우기는 Maintenance/Remove Host 절차 우선 |
| `acli vm.ureboot <VM>` | 실행됨 (= 하드 재부팅 `vm.reset`, 승인 필요, high VM 은 담당자 협의) | `vm.reset`/`vm.reboot` 확인 |
| `ncli op list` | 실행됨 (백그라운드 작업 목록/진행률) | 정밀 완료율 지표 아님 → Resiliency/Tasks 병행 |
| `host list` | 실행됨 (= `acli host.list`) | `ncli host ls` / Prism |
| `storage disk show -state broken` (ONTAP) | 실행됨 (= `-broken`) | ONTAP 버전별 필터 확인 (`?`) |

## ncli
`cluster info|get-details` `cluster get-domain-fault-tolerance-status` `cluster discover-nodes` `cluster add-node node-uuid=` `cluster edit-params new-name=`
`storagepool ls` (`storage-pool ls`) `container ls|create name=` `disk ls` `host ls` `host remove-start id=` `host get-remove-status`
`pd create|protect|ls|migrate` `remote-site create|ls`

## 기타 CVM
`log_collector run --start_time=-4h` · `ls -lh /home/nutanix/data/log_collector/` · `cvm_shutdown -P now`(유지보수 모드+승인 필요) · `lcm aos-upgrade <ver>` · `cluster -s <ips> create`

## ONTAP
`storage failover show|giveback -ofnode|takeover -ofnode` · `storage disk show [-broken | -container-type broken|unassigned]` · `storage aggregate show [-state offline]|show-status|online -aggregate`
`storage shelf show` · `volume show [-state offline]` · `volume online -vserver -volume` · `event log show` · `system node show` · `autosupport invoke`
※ `-broken`/`-container-type` 등은 ONTAP 버전별로 지원 여부가 다름 → 실제 장비에서 `?` 로 확인.

## 도구 (시뮬레이터 전용 = 실무의 GUI/현장작업 대체)
| 명령 | 대체하는 실무 |
|---|---|
| `prism alerts|tasks|hardware|resiliency|storage|vms` | Prism Element 화면 |
| `xcc status|events <node>` | Lenovo XCC 웹 콘솔 |
| `foundation discover|image|status` | Foundation 이미징 |
| `compat check|confirm`, `license show|check|verify` | HCL/포털 대조 기록 |
| `change approve|owner-ok|close` | 변경승인/업무담당자 협의 |
| `ticket open <nutanix|kolon|lenovo|netapp>` | 벤더 지원 접수 |
| `field reseat-cable|replace-disk|power-on` | 현장 엔지니어 물리 작업 |
| `tick [n]`, `wait`, `status`, `guard on|off`, `reset` | 시뮬레이션 제어 |

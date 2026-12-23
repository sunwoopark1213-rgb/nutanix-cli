# 06. VMware → Nutanix(AHV) 마이그레이션 (Lab 12)

도구: **Nutanix Move** (시뮬레이터: `move ...`). 소스는 vCenter(`vcsa01.gasan.local`, 10.10.20.10) / ESXi 4대 / NetApp NFS 데이터스토어(`vmw_ds01` ← AFF-A200A STG6, `vmw_ds02` ← AFF-A200A STG7).
> 소스 VM 8대(`vm-web-a01` 등)와 ESXi 구성은 **가정 데이터**입니다. 실제 vCenter 인벤토리로 `inventory.py: build_vmware()` 교체.

## 전체 흐름
```
[0 사전조사] → [1 소스 정리] → [2 대상 준비] → [3 Plan/Precheck] → [4 Seed(초기복제)] → [5 컷오버] → [6 후속작업/검증] → [7 정리·롤백보존]
```

## 시뮬레이터 실습 순서
```
vmware vm list ; vmware ds list
move source add vc01 --address 10.10.20.10
move target add gasan --cluster GASAN-OLD
move plan create P1 --source vc01 --target gasan \
     --vms vm-web-a01,vm-was-a01,vm-db-a01,vm-ad-a01,vm-erp-a01,vm-fs-a01,vm-leg-a01,vm-mon-a01 \
     --container ctr-prod \
     --network-map VM-VLAN100=VLAN100-SERVICE,VM-VLAN200=VLAN200-DB,VM-VLAN10=VLAN10-MGMT
move plan precheck P1                    # → FAIL 3건 (스냅샷/Tools/RDM)
change approve "CHG-009"
vmware vm snapshot-remove vm-db-a01
vmware vm tools-fix vm-erp-a01           # 대안: plan create 시 --prep manual
vmware vm convert-rdm vm-leg-a01
move plan precheck P1                    # 통과
move plan seed P1 ; wait ; move plan status P1
change owner-ok vm-db-a01 ; change owner-ok vm-ad-a01 ; change owner-ok vm-erp-a01
move plan cutover P1
move plan postcheck P1 ; move plan post-fix P1
move plan cleanup P1                     # (롤백 필요 시 cutover 후 `move plan rollback P1`)
```

## 단계별 설명 & 변수
### 1. 소스(VMware) 정리
| 변수 | 영향 | 조치 |
|---|---|---|
| **스냅샷 존재** | CBT/seed 오류, 델타 디스크 | 삭제·통합 후 진행 (`snapshot-remove`) |
| **RDM(물리/가상 호환)** | Move 미지원 | VMDK 로 변환(Storage vMotion 등) |
| **VMware Tools 미동작** | 자동 게스트 준비·정적 IP 유지 불가 | Tools 복구, 또는 `--prep manual` 로 수동 준비 |
| 독립(Independent) 디스크, 공유 VMDK, 멀티라이터 | 일관성/복제 문제 | 사전 제거·재구성 검토 |
| vHW 버전/펌웨어(BIOS vs **UEFI**) | AHV VM 생성 방식 | UEFI→AHV UEFI VM, Secure Boot 확인 |
| 게스트 OS 지원 여부 | 부팅 실패 | Nutanix 지원 OS 목록 확인 |

### 2. 대상(Nutanix) 준비
- Data Resiliency 정상 / 용량 (이관 총량 + 성장 여유, 시뮬레이터 규칙: 사용+이관 ≤ usable 80%)
- **네트워크(VLAN) 정의**: `acli net.create <name> vlan=<id>` (없으면 precheck FAIL)
- **컨테이너**: 존재 여부, RF/압축/중복제거 정책
- IP 계획: 정적 IP VM 은 컷오버 후 IP 유지 여부 확인 (Tools 미동작 시 유실 → `169.254.x.x`)
- 방화벽/포트: Move ↔ vCenter/ESXi/AHV(CVM) 통신
- 라이선스: 신규 VM/코어 수가 AOS Pro 라이선스 범위 내인지 (`license check`)

### 3. Plan / Precheck
시뮬레이터 precheck 항목: 소스 존재, 스냅샷, RDM, Tools, 네트워크 매핑, 대상 네트워크 존재, 컨테이너, 용량, Resiliency, (Windows: VirtIO / Linux: initramfs·fstab·NIC 이름) 안내.

### 4. Seed (초기 복제)
소스 VM 은 **계속 서비스**. NetApp NFS 읽기 대역폭과 ESXi/네트워크 부하 → 업무시간 외 or 대역폭 제한. 동시 Plan 수는 환경 성능 기준.

### 5. 컷오버
- 필수: 변경 승인 + **중요(high) VM 업무담당자 협의** (정지 윈도우)
- 동작: 소스 VM 종료 → 최종 delta 동기화 → AHV VM 생성·기동 (Windows 는 VirtIO 드라이버 주입)
- **소스 VM 은 롤백용으로 Off 상태 보존**
- 대상 클러스터 Resiliency 비정상이면 컷오버 보류

### 6. 후속 작업 (`move plan postcheck / post-fix`)
| OS | 해야 할 일 |
|---|---|
| Windows | VMware Tools 제거, VirtIO/NGT 확인, **IP/DNS 재확인**, 디스크 온라인, 라이선스 재활성화 이슈 확인 |
| Linux | open-vm-tools 제거, NIC 이름(ens192→eth0 등)·ifcfg/netplan, fstab(UUID), initramfs virtio |
| 공통 | 애플리케이션 포트/로그인/배치/DB 정합성, 모니터링·백업 에이전트 재등록, 호스트명/DNS, Alerts·Tasks |

### 7. 롤백/정리
- 컷오버 직후 문제: `move plan rollback P1` (대상 VM 삭제, 소스 재기동)
- 안정화 기간 후: 소스 VM 삭제 → **NetApp 볼륨 용량 회수**, VMware 라이선스/호스트 정리

## 트러블슈팅
| 증상 | 원인 후보 | 조치 |
|---|---|---|
| precheck FAIL: 스냅샷 | 소스 스냅샷 잔존 | 삭제/통합 |
| precheck FAIL: 대상 네트워크 없음 | VLAN 미정의 | `acli net.create` |
| precheck FAIL: 용량 | 대상 여유 부족 | 단계 분할 이관/증설 |
| seed 매우 느림 | NFS/네트워크 대역폭, 동시 plan 과다 | 시간대/대역폭 조정 |
| 컷오버 후 IP 유실 | Tools 미동작 | 콘솔 접속해 IP 재설정 (`post-fix`) |
| 부팅 실패(Windows) | VirtIO 미주입, 디스크 컨트롤러 | 수동 준비/드라이버 주입 후 재시도 |
| 부팅 실패(Linux) | initramfs virtio 모듈, fstab | 복구 모드에서 initramfs 재생성 |

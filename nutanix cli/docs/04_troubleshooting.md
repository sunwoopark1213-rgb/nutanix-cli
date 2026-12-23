# 04. 트러블슈팅 (증상 → 진단 → 조치 → 금지 → 벤더 연락)

**공통 원칙** (원본 가이드의 "기본 운영 원칙" 요약)
1. 변경 승인·범위·영향 서비스·담당자·롤백 계획 확인 후 작업
2. 대상(노드/VM/디스크/Aggregate/Volume)을 **두 가지 이상 정보로 대조**
3. 버전(AOS/NCC/ONTAP/하이퍼바이저)과 모델 확인, **CLI 구문은 help 로 검증**
4. 삭제·강제종료·Takeover/Giveback·소유권 변경·Online 전환은 **원인 분석+승인** 후
5. 완료 판정은 명령 성공이 아니라 **클러스터 상태 + 데이터 보호 + 이벤트 + 실제 서비스**
6. 장애 시 **로그/오류 메시지 보존**, 원인 모른 채 반복 재시작·강제 조치 금지

---
## T1. Maintenance Mode 진입이 Pending 에서 멈춤 (Lab 6)
| 항목 | 내용 |
|---|---|
| 증상 | `host.enter_maintenance_mode` 후 kEnteringMaintenanceMode 유지, VM 이동 안 끝남 |
| 진단 순서 | ① `prism tasks` ② `acli host.list_vms <host>` ③ `acli vm.get <VM>` (전원/ISO/무응답/호스트) ④ 목적지 CPU·메모리·네트워크 ⑤ 이벤트/로그 ⑥ VM 별 수동 `vm.migrate` 가능 여부 |
| 대표 원인 | 로컬 ISO 마운트, 게스트 무응답, CPU passthrough/세대 상이, 목적지 메모리 부족, 호스트 어피니티 |
| 조치 | 원인별 해소(ISO 분리 `vm.disk_update ... empty=true`) → 자동 재시도(`tick`) 또는 수동 `vm.migrate` |
| 금지 | 즉시 `vm.off`, 조회 명령 실패 시 검증 안 된 대체 명령 연속 실행 |
| 에스컬레이션 | 호스트 자체 비정상/원인 불명 → Nutanix L3 / 코오롱베니트 |

## T2. 스토리지 Pool Full (Lab 7)
| 항목 | 내용 |
|---|---|
| 증상 | 사용률 급증, 작업 실패, 복구 여유 부족 경보 |
| 진단 | `ncli storagepool ls` / `container ls` → 컨테이너별 사용량, RF, 스냅샷·복제 용량, 진행 중 재구성, 신규 VM 증가분 |
| 조치 | 용량·보호상태 확인 → 스냅샷 **소유자/생성시각/보존정책/DR 연관** 확인 후 승인된 삭제 → 삭제 후 실제 용량·서비스 확인 → 증설/근본대책 티켓 |
| 금지 | 임의 대량 삭제, 내부 메타데이터·휴지통 직접 조작, 90/95% 를 공통 임계치로 사용 |
| **즉시 벤더** | CLI/Prism 접속 불가, 데이터 보호 비정상, 스냅샷 삭제 실패/`Disk Full Lock`, 메타데이터·파일시스템 오류 → **코오롱베니트 + Nutanix L3 긴급 티켓** |

## T3. CVM 통신 불능 / 네트워크 분할 의심 (Lab 8)
| 항목 | 내용 |
|---|---|
| 증상 | `cluster status` 에 CVM Down, `allssh ping` 패킷 유실 |
| 진단 | ① XCC Ping(OOB) vs AHV/CVM Ping 비교 ② `xcc events` (NIC link) ③ `manage_ovs show_uplinks` ④ 스위치 포트/오류 카운터/케이블·트랜시버/VLAN·MTU ⑤ IP 충돌 |
| 해석 | XCC O / AHV·CVM X → 서버는 살아있고 데이터망 문제 가능. XCC X → 관리망/IP/케이블/전원 모두 가능(전원 꺼짐 단정 금지) |
| 조치 | 티켓 개설 → 현장 케이블/트랜시버 재장착 → `cluster status`/NCC/Resiliency 재확인 |
| 금지 | `genesis restart`·서비스 재기동·노드 재부팅(벤더 통제 없이), 브리지 설정 임의 변경, "Ping 50ms 이상 = 케이블 불량/Loop" 단정 |
| 벤더 | 클러스터 붕괴/데이터 불일치 위험 → 코오롱베니트 또는 Nutanix 엔지니어 통제 하 복구 |

## T4. VM 무응답 (Lab 9)
1. Prism 에서 전원 상태/호스트/Tasks 확인 → 2. 게스트 OS·애플리케이션 응답 별도 확인 → 3. 업무 담당자 협의 → 4. `vm.shutdown`(정상 종료) 우선 → 5. 불가피할 때만 승인 후 `vm.off`/`vm.reset` → 6. `vm.on` 후 OS 부팅·파일시스템·DB 정합성·네트워크·애플리케이션 확인.
금지: 무응답 즉시 강제 종료, 상태 안 변한다고 반복 실행, "VM 켜짐 = 복구 완료".
호스트(AHV) 자체 무응답/`vm.off` 로도 안 꺼짐 → 하드웨어 이슈 가능 → 벤더.

## T5. 디스크 장애 (Lab 4)
진단: Prism Hardware, `ncli disk ls`, `xcc events`. 교체: 대상 슬롯 2중 확인 → Hot-Swap 지원/대기시간(모델별) 확인 → 교체 → 인식 확인 → **resync 완료까지** 모니터링.
금지: 정상 디스크 제거, 모든 장비 동일 대기시간 가정, 전원차단 필요 부품을 Hot-Swap 으로 교체.

## T6. 노드 철거(Remove Host) 중단/불명확 (Lab 13)
VM 이동 완료 ≠ 데이터 이동 완료. `ncli host get-remove-status`, `prism tasks`, Resiliency, 남은 노드 용량 확인. 결과 불명확/진행 중에는 **전원 차단 금지**, CVM 임의 종료 금지(시뮬레이터가 위반 기록), 판단 어려우면 지원 요청.

## T7. NetApp Aggregate/Volume Offline (Lab 10)
진단 순서: `storage failover show` → `storage aggregate show` → `volume show` → 디스크/쉘프 → 이벤트 → 데이터 보호·RAID → 수동 변경 가능 여부(공식 절차).
오프라인 원인 후보: RAID/디스크 비정상, 의도적 오프라인, Takeover/Giveback 문제, 종속성, 보호/복구 진행.
Aggregate 가 inconsistent 면 **일관성 복구 먼저(기술지원)**. 수동 online 은 원인 해결 + 제조사 절차 허용 시에만, 실행 후 실제 데이터 접근까지 확인.

## T8. NetApp Failover 고착 / Broken Disk 다수 (Lab 11)
`In takeover` 고착, 양쪽 비정상, broken 다수 → **자체 Takeover/Giveback 강제 금지**. 증적(AutoSupport, 이벤트, 컨트롤러 모델/ONTAP 버전/시리얼, HA 상태, 디스크·쉘프 위치) 수집 후 **PartnerChoice 4hr Parts Del and SSP** 접수.
※ STG8~11(FAS8300)은 Post Warranty → SLA 는 계약 조건 확인 (특정 시간을 전 장비 공통 적용 금지).

## T9. 이관(Move/PD) 실패 → `06`, `07` 문서의 변수 표 참고

---
## 벤더 접수 시 준비물
| 대상 | 준비 정보 |
|---|---|
| Lenovo | 모델/시리얼, XCC 이벤트 + Service Data, 부품·슬롯, LED/오류, 발생 시각, 직전 작업 |
| Nutanix | AOS/NCC 버전, Cluster UUID, 오류 메시지/시각, Alerts·Tasks, Log Collector 번들, 변경 내역 |
| NetApp | 컨트롤러 모델·ONTAP 버전, 시리얼, HA 상태, 장애 디스크/쉘프 위치, 이벤트, AutoSupport, 케이스 번호 |
> 라이선스 번호·계정·고객 식별정보는 공식 지원 채널에서만 제공. 외부 공유/AI 서비스에 붙여넣을 땐 **제거/마스킹**.

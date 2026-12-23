"""가이드 실습(Lab) 모음: lab list / start / steps / hint / check / solve"""
from . import state as S
from . import inventory as inv

OLD, NEW = inv.OLD_VIP, inv.NEW_VIP


def mixed(st):
    """구 6노드 + 신규 7노드가 한 클러스터에 편입된 상태 (확장 완료 가정)."""
    c = st["clusters"]["GASAN-OLD"]
    for i in range(7, 14):
        n = st["nodes"][f"HW{i}"]
        n.update(cluster="GASAN-OLD", state="normal", cvm_up=True, ahv_up=True, aos=c["aos"], hv="AHV-20230302")
        c["nodes"].append(n["id"])
    st["compat"] = "supported"; st["done"]["compat"] = "(lab 가정)"; st["done"]["license"] = "(lab 가정)"


def _run(sh, cmds):
    for c in cmds:
        sh.out(f"$ {c}")
        sh.execute(c)


def _viol(st):
    return [(False, "위반: " + v) for v in st["violations"]]


def _res(st, cl="GASAN-OLD"):
    return S.fault_tolerance(st, cl)[0] == "OK"


# ============ Lab 1 ============
def s1(st): pass
def c1(st):
    h = " ".join(st["history"])
    return [("ping -c 5 192.168" in h, "XCC Ping"), ("ping" in h and "10.10.10.1" in h, "AHV/CVM/GW Ping"), ("allssh ping" in h, "allssh ping"),
            ("cluster_status" in st["done"], "cluster status"), ("ncc" in st["done"], "ncc health_checks run_all")]
def v1(sh):
    _run(sh, ["ping -c 5 192.168.10.11", "ping -c 5 10.10.10.11", "ping -c 5 10.10.10.1", "ssh nutanix@10.10.10.21", "ping -c 3 10.10.10.22",
              "allssh ping -c 3 10.10.10.22", "cluster status", "ncc health_checks run_all", "ncli cluster get-domain-fault-tolerance-status type=node", "exit"])


# ============ Lab 2 : 신규 노드 확장 ============
def s2(st):
    st["clusters"]["GASAN-OLD"]["aos"] = "6.5.5.2"
    for n in st["nodes"].values():
        if n["cluster"]:
            n["aos"] = "6.5.5.2"
def c2(st):
    c = st["clusters"]["GASAN-OLD"]
    return [(len(c["nodes"]) == 13, f"클러스터 노드 {len(c['nodes'])}/13"), (_res(st), "Data Resiliency OK"), (c["aos"] == "6.8.1", "AOS 6.8.1")] + _viol(st)
def v2(sh):
    _run(sh, ["compat check", 'compat confirm supported "Nutanix HCL/호환표 확인 (lab 가정)"', "license show", "license check", 'license verify "포털/Prism 대조 (lab)"',
              'change approve "신규 7노드 확장 CHG-001"', "ssh nutanix@10.10.10.21", "cluster status", "ncc health_checks run_all",
              "lcm aos-upgrade 6.8.1", "wait", "exit",
              "foundation discover", "foundation image --nodes all-new --aos 6.8.1 --hypervisor ahv", "wait", "ssh nutanix@10.10.10.21", "ncli cluster discover-nodes"])
    for i in range(7, 14):
        sh.execute(f"ncli cluster add-node node-uuid={sh.st['nodes'][f'HW{i}']['uuid'][:8]}")
    _run(sh, ["wait", "cluster status", "ncli host ls", "ncli cluster get-domain-fault-tolerance-status type=node"])


# ============ Lab 3 : VM 라이브 마이그레이션 ============
def s3(st): mixed(st)
def c3(st):
    ok = lambda n: st["vms"][n]["host"] in [f"HW{i}" for i in range(7, 14)] and st["vms"][n]["power"] == "on"
    return [(ok(n), f"{n} -> 신규 노드 & 실행 중") for n in ("WEB-01", "WEB-02", "WAS-01", "DB-ORA-01")] + _viol(st)
def v3(sh):
    _run(sh, ["ssh nutanix@10.10.10.21", "acli host.list", "acli vm.live_migrate WEB-01 host=10.10.10.31", "acli vm.migrate vm_list=WEB-02,WAS-01 host=10.10.10.32",
              "acli vm.migrate DB-ORA-01 host=10.10.10.31", 'change approve "DB-ORA-01 CPU 모드 변경 CHG-002"', "change owner-ok DB-ORA-01",
              "acli vm.shutdown DB-ORA-01", "acli vm.update DB-ORA-01 cpu_passthrough=false", "acli vm.on DB-ORA-01", "acli vm.migrate DB-ORA-01 host=10.10.10.31",
              "acli vm.get DB-ORA-01", "ncli cluster get-domain-fault-tolerance-status type=node", "exit"])


# ============ Lab 4 : 디스크 장애 교체 ============
def s4(st): st["nodes"]["HW3"]["disks"][1]["state"] = "failed"
def c4(st):
    return [(all(d["state"] == "online" for d in st["nodes"]["HW3"]["disks"]), "HW3 디스크 모두 Online"), (_res(st), "Data Resiliency OK (resync 완료)")] + _viol(st)
def v4(sh):
    _run(sh, ["prism alerts", "xcc events HW3", "ssh nutanix@10.10.10.23", "ncli disk ls", "log_collector run --start_time=-4h", "exit", 'change approve "HW3 slot2 SSD 교체 CHG-003"',
              "field replace-disk HW3 2", "wait", "ssh nutanix@10.10.10.23", "ncli disk ls", "ncli cluster get-domain-fault-tolerance-status type=node", "exit"])


# ============ Lab 5 : 유지보수 모드 정석 절차 (전원차단 부품) ============
def s5(st): pass
def c5(st):
    n = st["nodes"]["HW2"]
    return [(n["state"] == "normal" and n["cvm_up"], "HW2 정상 복귀"), (_res(st), "Data Resiliency OK"), ("log_collector" in st["done"], "로그 수집")] + _viol(st)
def v5(sh):
    _run(sh, ['change approve "HW2 DIMM 교체 CHG-004"', "ssh nutanix@10.10.10.21", "cluster status", "ncc health_checks run_all", "acli host.enter_maintenance_mode 10.10.10.12",
              "acli host.list", "exit", "ssh nutanix@10.10.10.22", "log_collector run --start_time=-4h", "cvm_shutdown -P now",
              "field power-on HW2", "wait", "ssh nutanix@10.10.10.21", "acli host.exit_maintenance_mode 10.10.10.12", "cluster status",
              "ncli cluster get-domain-fault-tolerance-status type=node", "exit"])


# ============ Lab 6 : Drain 멈춤 ============
def s6(st): st["vms"]["WAS-01"]["cdrom_mounted"] = True; st["vms"]["WAS-01"]["host"] = "HW4"
def c6(st):
    return [(st["nodes"]["HW4"]["state"] in ("maint", "normal") and st["vms"]["WAS-01"]["host"] != "HW4", "HW4 유지보수 진입 & VM 이동"),
            (st["nodes"]["HW4"]["state"] == "normal", "유지보수 해제 완료")] + _viol(st)
def v6(sh):
    _run(sh, ['change approve "HW4 점검 CHG-005"', "ssh nutanix@10.10.10.21", "cluster status", "ncc health_checks run_all", "acli host.enter_maintenance_mode 10.10.10.14",
              "acli vm.get WAS-01", "acli vm.disk_update WAS-01 ide.0 empty=true", "tick", "acli host.list", "acli host.exit_maintenance_mode 10.10.10.14", "acli host.list", "exit"])


# ============ Lab 7 : Pool Full ============
def s7(st):
    used, usable, pct = S.usage(st, "GASAN-OLD")
    st["clusters"]["GASAN-OLD"]["extra_used_tib"] = round(usable * 0.91 - used, 2)
def c7(st):
    pct = S.usage(st, "GASAN-OLD")[2]
    return [(pct < S.SIM_CRIT_PCT, f"사용률 {pct}% < {S.SIM_CRIT_PCT}%"), (any(t["vendor"] in ("nutanix", "kolon") for t in st["tickets"]), "용량 증설/근본 대책 티켓")] + _viol(st)
def v7(sh):
    _run(sh, ["prism alerts", "ssh nutanix@10.10.10.21", "ncli storagepool ls", "ncli container ls", "acli snapshot.list", 'change approve "오래된 비DR 스냅샷 정리 CHG-006"'])
    for s in [s for s in sh.st["snapshots"] if not s["dr"]]:
        sh.execute(f"acli snapshot.delete {s['name']}")
    _run(sh, ["ncli storagepool ls", 'ticket open kolon "용량 증설 및 사용률 근본 대책 협의"', "exit"])


# ============ Lab 8 : CVM 통신 불능 ============
def s8(st): st["nodes"]["HW4"]["uplinks"] = {"eth2": "down", "eth3": "down"}
def c8(st):
    return [(not S.netfault(st["nodes"]["HW4"]), "HW4 업링크 복구"), (_res(st), "Data Resiliency OK"), (bool(st["tickets"]), "벤더 티켓 개설")] + _viol(st)
def v8(sh):
    _run(sh, ["ping -c 3 10.10.10.24", "ping -c 3 10.10.10.14", "ping -c 3 192.168.10.14", "xcc events HW4", "ssh nutanix@10.10.10.21", "cluster status", "allssh ping -c 3 10.10.10.24",
              "ncli cluster get-domain-fault-tolerance-status type=node", "exit", 'ticket open kolon "HW4 업링크 Down, CVM 통신 불가 - 현장 점검 요청"',
              "field reseat-cable HW4", "ssh nutanix@10.10.10.21", "cluster status", "ncc health_checks run_all", "ncli cluster get-domain-fault-tolerance-status type=node", "exit"])


# ============ Lab 9 : VM 무응답 ============
def s9(st): st["vms"]["ERP-APP-01"].update(hung=True, tools_ok=False)
def c9(st):
    v = st["vms"]["ERP-APP-01"]
    return [(v["power"] == "on" and not v["hung"], "ERP-APP-01 정상 기동")] + _viol(st)
def v9(sh):
    _run(sh, ["ssh nutanix@10.10.10.21", "acli vm.get ERP-APP-01", "acli vm.shutdown ERP-APP-01", 'change approve "ERP-APP-01 무응답 조치 CHG-007"',
              "change owner-ok ERP-APP-01", "acli vm.off ERP-APP-01", "acli vm.get ERP-APP-01", "acli vm.on ERP-APP-01", "acli vm.get ERP-APP-01", "exit"])


# ============ Lab 10 : NetApp Giveback ============
def s10(st):
    o = st["ontap"]
    o["nodes"]["STG8"]["failover"] = "waiting_giveback"
    a = o["aggrs"]["aggr1_gasan-ntap-08"]; a.update(state="offline", blocked_by="giveback")
    o["vols"]["file_vol01"].update(state="offline", blocked_by="giveback")
    o["events"] += ["[WARN] cf.fsm.takeoverByPartnerDisabled: 파트 교체 후 Giveback 미수행", "[INFO] aggr aggr1_gasan-ntap-08 offline (owned by partner)"]
def c10(st):
    o = st["ontap"]
    return [(all(a["state"] == "online" for a in o["aggrs"].values()), "모든 Aggregate Online"), (all(v["state"] == "online" for v in o["vols"].values()), "모든 Volume Online"),
            (all(n["failover"] in ("connected", "nopartner") for n in o["nodes"].values()), "HA 정상(연결)")] + _viol(st)
def v10(sh):
    _run(sh, ["ssh admin@10.10.10.101", "storage failover show", "storage aggregate show -state offline", "volume show -state offline", "event log show", 'change approve "CHG-008 gasan-ntap-08 Giveback"',
              "storage aggregate online -aggregate aggr1_gasan-ntap-08", "storage failover giveback -ofnode gasan-ntap-08a", "storage failover show", "storage aggregate show", "volume show", "exit"])


# ============ Lab 11 : NetApp 디스크 Broken ============
def s11(st):
    o = st["ontap"]
    for d in o["disks"]:
        if d["node"] == "STG6" and d["bay"] in (0, 1):
            d["container"] = "broken"; d["state"] = "failed"
    o["aggrs"]["aggr1_gasan-ntap-06"]["raid"] = "degraded"
    o["events"].append("[ERROR] disk.failed: 6.0.0, 6.0.1 (aggr1_gasan-ntap-06 raid_dp degraded)")
def c11(st):
    return [(any(t["vendor"] == "netapp" for t in st["tickets"]), "NetApp 파트너 티켓 개설")] + _viol(st)
def v11(sh):
    _run(sh, ["ssh admin@10.10.10.101", "storage failover show", "storage disk show -broken", "storage aggregate show-status", "storage shelf show", "event log show",
              "autosupport invoke -node * -type all -message disk-failed", 'ticket open netapp "gasan-ntap-06 AFF-A200A 디스크 2개 broken, RAID degraded - 4hr 부품 요청"', "exit"])


# ============ Lab 12 : VMware -> Nutanix ============
def s12(st): pass
def c12(st):
    names = list(st["vmware"]["vms"])
    return [(n in st["vms"] and st["vms"][n]["power"] == "on" and st["vms"][n]["cluster"] == "GASAN-OLD", f"{n} AHV 기동") for n in names] + \
           [(all(not st["vms"][n]["post_pending"] for n in names if n in st["vms"]), "후속 작업(Tools/IP/드라이버) 완료")] + _viol(st)
def v12(sh):
    nm = "VM-VLAN100=VLAN100-SERVICE,VM-VLAN200=VLAN200-DB,VM-VLAN10=VLAN10-MGMT"
    vms = ",".join(sh.st["vmware"]["vms"])
    _run(sh, ["vmware vm list", "vmware ds list", f"move source add vc01 --address {inv.VCENTER_IP}", "move target add gasan --cluster GASAN-OLD",
              f"move plan create P1 --source vc01 --target gasan --vms {vms} --container ctr-prod --network-map {nm}", "move plan precheck P1",
              'change approve "VMware->AHV 이관 CHG-009"', "vmware vm snapshot-remove vm-db-a01", "vmware vm tools-fix vm-erp-a01", "vmware vm convert-rdm vm-leg-a01",
              "move plan precheck P1", "move plan seed P1", "wait", "move plan status P1", "change owner-ok vm-db-a01", "change owner-ok vm-ad-a01", "change owner-ok vm-erp-a01",
              "move plan cutover P1", "move plan postcheck P1", "move plan post-fix P1", "move plan postcheck P1", "move plan cleanup P1"])


# ============ Lab 13 : 구->신 경로 A (확장 후 구노드 제거) ============
def s13(st): mixed(st)
def c13(st):
    old = [st["nodes"][f"HW{i}"] for i in range(1, 7)]
    return [(all(n["state"] == "removed" for n in old), "HX3321 6대 Remove 완료"), (len(st["clusters"]["GASAN-OLD"]["nodes"]) == 7, "클러스터 7노드(HX650 V3 CN)"),
            (_res(st), "Data Resiliency OK"), (all(v["power"] == "on" and v["host"] in [f"HW{i}" for i in range(7, 14)] for v in st["vms"].values()), "모든 VM 신규 노드에서 실행")] + _viol(st)
def v13(sh):
    _run(sh, ['change approve "구노드 철거 CHG-010"', "ssh nutanix@10.10.10.41", "cluster status", "ncc health_checks run_all",
              "acli vm.shutdown DB-ORA-01", 'change owner-ok DB-ORA-01', "acli vm.update DB-ORA-01 cpu_passthrough=false", "acli vm.on DB-ORA-01"])
    for i in range(1, 7):
        st = sh.st
        vms = [v["name"] for v in st["vms"].values() if v["host"] == f"HW{i}" and v["power"] == "on"]
        if vms:
            sh.execute(f"acli vm.migrate vm_list={','.join(vms)} host=10.10.10.{30 + ((i - 1) % 7) + 1}")
        sh.execute(f"ncli host remove-start id=HW{i}")
        sh.execute("wait")
    _run(sh, ["ncli host ls", "ncli cluster get-domain-fault-tolerance-status type=node", "exit"])


# ============ Lab 14 : 구->신 경로 B (신규 클러스터 + PD migrate) ============
def s14(st): pass
MOVE_B = ["WEB-01", "WEB-02", "WEB-03", "WAS-01", "WAS-02", "WAS-03", "WAS-04", "TEST-01", "TEST-02", "JUMP-01", "MON-01"]
def c14(st):
    return [(st["vms"][n]["cluster"] == "GASAN-NEW" and st["vms"][n]["power"] == "on", f"{n} -> GASAN-NEW") for n in MOVE_B] + \
           ([(_res(st, "GASAN-NEW"), "GASAN-NEW Resiliency OK")] if "GASAN-NEW" in st["clusters"] else [(False, "GASAN-NEW 미생성")]) + _viol(st)
def v14(sh):
    ips = ",".join(f"10.10.10.{40 + i}" for i in range(1, 8))
    _run(sh, ["compat check", 'compat confirm unsupported "혼합 미지원/별도 클러스터 정책 (lab 가정)"', 'change approve "신규 클러스터 구축 CHG-011"',
              "foundation image --nodes all-new --aos 6.8.1 --hypervisor ahv", "wait", "ssh nutanix@10.10.10.41", f"cluster -s {ips} create",
              "acli net.create VLAN100-SERVICE vlan=100", "acli net.create VLAN200-DB vlan=200", "ncli container create name=ctr-nonprod", "cluster status", "exit",
              "ssh nutanix@10.10.10.21", "cluster status", "ncc health_checks run_all", f"ncli remote-site create name=NEW address-list={NEW}:2009",
              "ncli pd create name=PD-MIG1", f"ncli pd protect name=PD-MIG1 vm-names={','.join(MOVE_B)}", "ncli pd migrate name=PD-MIG1 remote-site=NEW", "wait", "exit"])


LABS = {
    1: dict(title="기본 점검: Ping(XCC/AHV/CVM) + cluster status + NCC", setup=s1, check=c1, solve=v1,
            goal="작업 전 점검 절차를 손에 익힌다.",
            steps=["XCC(192.168.10.11) Ping", "AHV(10.10.10.11)/게이트웨이 Ping", "ssh nutanix@10.10.10.21 접속", "allssh ping -c 3 <CVM IP>", "cluster status", "ncc health_checks run_all", "Data Resiliency 확인(ncli ...fault-tolerance-status type=node)"],
            hints=["Ping 성공 != 서비스 정상. 응답/손실/지연을 함께 본다.", "allssh ping 은 '지정한 한 IP' 로의 핑이지 전 CVM 쌍 검증이 아니다."]),
    2: dict(title="신규 7노드(HX650 V3 CN) 확장: 호환성/라이선스/AOS 업그레이드/Foundation/Expand", setup=s2, check=c2, solve=v2,
            goal="구 클러스터(6노드, AOS 6.5.5.2 가정)에 신규 7노드를 지원 절차로 편입.",
            steps=["compat check -> compat confirm", "license show/check/verify", "change approve", "cluster status + ncc", "lcm aos-upgrade 6.8.1 (HX650 V3 지원 AOS 가정)", "foundation image --nodes all-new --aos 6.8.1", "ncli cluster discover-nodes", "ncli cluster add-node node-uuid=...", "Resiliency/용량/Alerts/VM 검수"],
            hints=["이미징 AOS 와 클러스터 AOS 가 다르면 add-node 사전검증 실패.", "호환성 확인 기록 없이 이종 모델 혼합 금지 (문서 사전확인 사항)."]),
    3: dict(title="VM Live Migration HX3321 -> HX650 V3 (+CPU passthrough 변수)", setup=s3, check=c3, solve=v3,
            goal="구 노드 VM 을 신규 노드로 무중단 이동, 불가 VM 은 계획된 절차로 처리.",
            steps=["acli host.list", "acli vm.migrate <VM> host=<신규 AHV IP>", "DB-ORA-01 실패 원인 확인(cpu_passthrough/CPU 세대)", "승인+담당자 협의 후 shutdown -> vm.update -> vm.on -> 재이동", "Resiliency 확인"],
            hints=["원본 문서 표기 `acli vm.live_migrate <VM> host=<IP>` 로도 실행 가능 (`vm.migrate` 와 동일 동작).", "CPU passthrough VM 은 CPU 세대가 다른 노드로 라이브 이동 불가."]),
    4: dict(title="디스크 장애 교체 (Hot-Swap) + resync 확인", setup=s4, check=c4, solve=v4,
            goal="HW3 slot2 장애 디스크를 오인 없이 교체하고 데이터 보호 복구까지 확인.",
            steps=["prism alerts / xcc events HW3", "ncli disk ls 로 슬롯 확인(2중 식별)", "log_collector", "change approve", "field replace-disk HW3 2", "wait -> Resiliency OK"],
            hints=["정상 슬롯을 뽑으면 Degraded + 위반 기록. 슬롯을 두 군데에서 대조.", "디스크 인식 != 복구 완료. resync 끝까지 확인."]),
    5: dict(title="노드 유지보수 정석 절차 (Maintenance Mode -> CVM 종료 -> 부품교체 -> 복귀)", setup=s5, check=c5, solve=v5,
            goal="HW2 DIMM 교체(전원차단) 시나리오를 안전하게 수행.",
            steps=["change approve", "cluster status / ncc", "acli host.enter_maintenance_mode 10.10.10.12", "VM 이동/상태 검증", "log_collector", "cvm_shutdown -P now", "field power-on HW2", "wait", "exit_maintenance_mode", "cluster status/Resiliency"],
            hints=["가드가 선행 절차 누락을 막는다 (approve/ncc/cluster_status).", "진입이 끝나기 전 물리 작업 시작 금지."]),
    6: dict(title="Maintenance 진입 시 VM Drain 멈춤 (Pending)", setup=s6, check=c6, solve=v6,
            goal="WAS-01 의 로컬 ISO 마운트 때문에 멈춘 HW4 진입을 vm.off 없이 해결.",
            steps=["enter_maintenance_mode 10.10.10.14 -> Pending", "acli vm.get WAS-01 (cdrom_iso_attached)", "ISO 분리 acli vm.disk_update WAS-01 ide.0 empty=true", "tick -> 진입 완료", "exit_maintenance_mode"],
            hints=["멈춘 VM 을 바로 vm.off 하지 않는다.", "원인 후보: ISO 마운트/호스트 어피니티/게스트 무응답/목적지 자원."]),
    7: dict(title="스토리지 풀 거의 가득 (Pool Full) 대응", setup=s7, check=c7, solve=v7,
            goal="DR 스냅샷은 건드리지 않고 안전하게 용량 확보 + 근본 대책 티켓.",
            steps=["prism alerts / ncli storagepool ls / container ls", "acli snapshot.list 로 소유/생성일/DR 연관 확인", "change approve", "비DR 오래된 스냅샷만 삭제", "사용률 재확인", "ticket open ... (증설/원인)"],
            hints=["DR 컬럼이 DR 인 스냅샷 삭제 = 위반.", "90/95% 는 공통 기준이 아님 (시뮬레이터 임계 80/90 은 가정)."]),
    8: dict(title="CVM 통신 불능 (업링크 Down)", setup=s8, check=c8, solve=v8,
            goal="임의 재기동 없이 진단 -> 티켓 -> 현장 조치 -> 복구 검증.",
            steps=["ping CVM/AHV/XCC 비교", "xcc events HW4 (NIC link down)", "cluster status / allssh ping", "ticket open", "field reseat-cable HW4", "cluster status/ncc/Resiliency"],
            hints=["genesis restart 는 원인 불명+티켓 없이 금지.", "XCC 응답 O / AHV·CVM 응답 X -> 서버는 살아있고 데이터망 문제 가능성."]),
    9: dict(title="VM 무응답: 강제 종료는 마지막 수단", setup=s9, check=c9, solve=v9,
            goal="정상 종료 시도 -> 승인/업무담당자 협의 -> vm.off -> 재기동 -> 정합성 확인.",
            steps=["acli vm.get ERP-APP-01", "acli vm.shutdown (실패 확인)", "change approve + owner-ok", "acli vm.off -> vm.on", "게스트/애플리케이션 확인"],
            hints=["중요(high) VM 은 owner-ok 필수.", "원본 표기 `vm.ureboot`(하드 재부팅) = `vm.reset`. 정상 종료 먼저."]),
    10: dict(title="NetApp 파트 교체 후 Aggregate/Volume Offline (Giveback 미수행)", setup=s10, check=c10, solve=v10,
             goal="수동 Online 전에 HA/Giveback 원인을 먼저 해결.",
             steps=["ssh admin@10.10.10.101", "storage failover show (Waiting for giveback)", "aggregate/volume offline 확인 + event log", "change approve", "(트랩) storage aggregate online -> Error", "storage failover giveback -ofnode gasan-ntap-08a", "재검증"],
             hints=["수동 Online 은 원인 해결 + 제조사 절차 허용 시에만.", "Giveback 은 승인 후 실행."]),
    11: dict(title="NetApp Broken Disk / RAID Degraded -> 파트너 지원", setup=s11, check=c11, solve=v11,
             goal="강제 조작 없이 증적 수집 후 PartnerChoice 4hr 지원 요청.",
             steps=["storage failover show", "storage disk show -broken", "storage aggregate show-status", "storage shelf show / event log", "autosupport invoke", "ticket open netapp ..."],
             hints=["장애 디스크를 즉시 인출하지 않는다 (슬롯/소유권/RAID 확인).", "부품 배송 SLA 는 계약 조건 확인 (STG8~11 은 Post Warranty)."]),
    12: dict(title="VMware -> Nutanix(AHV) 마이그레이션 (Nutanix Move)", setup=s12, check=c12, solve=v12,
             goal="precheck 에서 걸리는 스냅샷/Tools/RDM 을 해결하고 seed -> cutover -> 후속작업.",
             steps=["vmware vm list / ds list", "move source/target add", "move plan create", "move plan precheck (FAIL 해결)", "seed -> wait", "owner-ok -> cutover", "postcheck/post-fix", "cleanup"],
             hints=["스냅샷/RDM/Tools 미동작/네트워크 매핑/용량이 대표 변수.", "컷오버 후에도 소스 VM 은 롤백용으로 보존."]),
    13: dict(title="구장비 -> 신장비 경로 A: 확장 후 VM 이동 -> HX3321 Remove Host", setup=s13, check=c13, solve=v13,
             goal="혼합 클러스터에서 HX3321 6대를 순차 제거하고 HX650 V3 CN 7대로 운영.",
             steps=["change approve / cluster status / ncc", "DB-ORA-01 CPU passthrough 처리", "노드별 VM 이동", "ncli host remove-start id=HWn", "wait + Resiliency OK 후 다음 노드", "물리 철거 승인 체크리스트"],
             hints=["Remove 전 VM 0개, Resiliency OK, 제거 후 용량 확인.", "Succeeded 만으로 전원 차단 금지."]),
    14: dict(title="구장비 -> 신장비 경로 B: 신규 클러스터 생성 + PD Migrate", setup=s14, check=c14, solve=v14,
             goal="혼합 불가 가정 시: 신규 7노드로 GASAN-NEW 구축 후 VM 을 복제/이관.",
             steps=["compat 확인(unsupported 기록)", "Foundation 이미징", "cluster -s ... create", "net.create/container create (대상 준비)", "remote-site create", "pd create/protect/migrate", "wait + 검증"],
             hints=["대상 클러스터에 네트워크(VLAN)/컨테이너가 없으면 precheck 실패.", "migrate 는 VM 정지(컷오버) 발생 - 담당자 협의."]),
}


def c_lab(sh, args):
    st = sh.st
    sub = args[0] if args else "list"
    if sub == "list":
        for k, v in LABS.items():
            sh.out(f"  {k:2d}. {v['title']}")
        sh.out("\n  시작: lab start <번호>   (상태가 초기화됩니다)"); return
    if sub == "start" and len(args) > 1 and args[1].isdigit() and int(args[1]) in LABS:
        n = int(args[1])
        st.clear(); st.update(S.new_state()); sh.stack[:] = [("jump", None)]
        LABS[n]["setup"](st); st["lab"] = n; st["hint_i"] = 0
        sh.out(f"=== Lab {n}: {LABS[n]['title']} ===\n목표: {LABS[n]['goal']}\n(lab steps / lab hint / lab check / lab solve)"); return
    n = st.get("lab")
    if not n:
        sh.out("먼저 lab start <번호>"); return
    L = LABS[n]
    if sub == "steps":
        for i, s in enumerate(L["steps"], 1):
            sh.out(f"  {i}. {s}")
    elif sub == "hint":
        i = st.get("hint_i", 0)
        sh.out("힌트: " + L["hints"][min(i, len(L["hints"]) - 1)]); st["hint_i"] = i + 1
    elif sub == "check":
        res = L["check"](st)
        for ok, m in res:
            sh.out(f"  [{'PASS' if ok else 'FAIL'}] {m}")
        sh.out("결과: " + ("모두 통과 🎉" if all(o for o, _ in res) else "미완료 항목 있음"))
    elif sub == "solve":
        sh.out("-- 모범 풀이 자동 실행 (학습용) --")
        sh.stack[:] = [("jump", None)]
        L["solve"](sh)
        sh.stack[:] = [("jump", None)]
        sh.out("-- 풀이 종료: lab check --")
    else:
        sh.out("usage: lab list | start <n> | steps | hint | check | solve")


COMMANDS = dict(lab=c_lab)

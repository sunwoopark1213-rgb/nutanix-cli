"""CVM 안에서 쓰는 명령: cluster / ncc / genesis / allssh / log_collector / cvm_shutdown / ncli / acli / lcm."""
import datetime

from .. import state as S
from ..util import table, kv, find_node
from . import jump

SERVICES = ["Zeus", "Scavenger", "Medusa", "Pithos", "Stargate", "Cerebro", "Chronos", "Curator", "Prism", "Acropolis", "Uhura", "ClusterHealth"]


def _cl(sh):
    cl = sh.cur_cluster()
    if not cl:
        sh.out("이 노드는 클러스터에 속해 있지 않습니다 (unconfigured). `cluster -s <CVM IPs> create` 또는 expand 필요")
    return cl


# ====================== cluster / ncc / genesis ======================
def c_cluster(sh, args):
    st = sh.st
    if args[:1] == ["status"]:
        cl = _cl(sh)
        if not cl:
            return
        sh.out("The state of the cluster: start\nLockdown mode: Disabled\n")
        for n in S.cl_nodes(st, cl):
            ok = n["cvm_up"] and not S.netfault(n) and n["id"] != "x"
            if not ok:
                sh.out(f"\tCVM: {n['cvm_ip']} Down"); continue
            sh.out(f"\tCVM: {n['cvm_ip']} Up")
            for i, s in enumerate(SERVICES):
                down = s in n["svc_down"]
                sh.out(f"{s:>30}   {'DOWN' if down else 'UP':<5} {'[]' if down else '[%d]' % (3000 + i * 7)}")
        st["done"]["cluster_status"] = True
    elif args[:1] == ["-s"] and args[-1:] == ["create"] and len(args) >= 3:
        return _cluster_create(sh, args[1].split(","))
    else:
        sh.out("usage: cluster status | cluster -s <cvm1,cvm2,cvm3,...> create")


def _cluster_create(sh, ips):
    st = sh.st
    nodes = [find_node(st, i) for i in ips]
    if any(n is None for n in nodes) or len(nodes) < 3:
        sh.out("CVM IP 오류 또는 3노드 미만 (RF2 최소 3노드)"); return
    for n in nodes:
        if n["cluster"] or n["state"] != "unconfigured":
            sh.out(f"{n['cvm_ip']}: unconfigured 상태가 아님 (Foundation 이미징 필요 또는 이미 클러스터 소속)"); return
        if not n["cvm_up"]:
            sh.out(f"{n['cvm_ip']}: CVM 응답 없음"); return
    if len({n["aos"] for n in nodes}) > 1:
        sh.out("노드 간 AOS 버전 불일치: " + str({n["cvm_ip"]: n["aos"] for n in nodes})); return
    if len({n["model"] for n in nodes}) > 1 and st["compat"] != "supported":
        sh.out("혼합 모델 - `compat check` / `compat confirm` 선행"); return
    if not sh.need("클러스터 생성", ("approve",)):
        return
    name = "GASAN-NEW"
    st["clusters"][name] = dict(name=name, uuid=jump.inv.uid("cl-new"), vip=jump.inv.NEW_VIP, aos=nodes[0]["aos"], rf=2,
                                nodes=[n["id"] for n in nodes], extra_used_tib=0.0,
                                networks={"VLAN10-MGMT": 10}, containers=["ctr-prod"])
    for n in nodes:
        n["cluster"] = name; n["state"] = "normal"
    sh.out(f"Cluster {name} 생성 완료 (RF2, VIP {jump.inv.NEW_VIP}). 다음: net.create 로 VM 네트워크(VLAN) 구성, container 생성, DNS/NTP, 라이선스 적용")


def _findings_print(sh):
    f = S.findings(sh.st)
    fails = [a for a in f if a["sev"] == "critical"]
    warns = [a for a in f if a["sev"] == "warn"]
    return f, fails, warns


def c_ncc(sh, args):
    if args[:2] != ["health_checks", "run_all"]:
        sh.out("usage: ncc health_checks run_all"); return
    f, fails, warns = _findings_print(sh)
    sh.out("Running : health_checks run_all\n[==================================================]  100%")
    for a in fails + warns:
        sh.out(f"Detailed information for {a['check']}:\nNode {a['node']}:\n{'FAIL' if a['sev'] == 'critical' else 'WARN'}: {a['msg']}\n")
    sh.out(f"+-----------------------+\n| State         | Count |\n| Pass          | {120 - len(f)}   |\n| Warning       | {len(warns)}     |\n| Fail          | {len(fails)}     |\n+-----------------------+")
    sh.out("※ NCC 결과만으로 모든 하드웨어/네트워크/애플리케이션 정상을 단정하지 않는다. 심각도·원인·작업 관련성 검토.")
    sh.st["done"]["ncc"] = True
    sh.st["done"]["ncc_clean"] = not fails


def c_genesis(sh, args):
    n = sh.cur_node()
    if args[:1] == ["status"]:
        sh.out(f"Services running on this node ({n['cvm_ip']}):")
        for s in ["zookeeper", "genesis", "cassandra", "stargate", "acropolis", "prism", "cluster_health"]:
            down = s.capitalize() in n["svc_down"]
            sh.out(f"   {s}: {'[]' if down else '[%d]' % (2000 + len(s))}")
        sh.out("※ genesis status = 이 CVM 의 Genesis 관리 서비스 상태. 클러스터 전체 상태를 대신하지 않음.")
    elif args[:1] == ["restart"]:
        if not sh.need("genesis restart (서비스 재기동)", ("approve", "ticket")):
            S.violate(sh.st, "원인 불명 상태에서 서비스 임의 재기동 시도")
            return
        n["svc_down"] = []
        sh.out("genesis restart: 벤더 통제 하 재기동 완료")
    else:
        sh.out("usage: genesis status")


def c_allssh(sh, args):
    if not args:
        sh.out("usage: allssh <command>"); return
    cl = _cl(sh)
    if not cl:
        return
    for n in S.cl_nodes(sh.st, cl):
        sh.out(f"================== {n['cvm_ip']} =================")
        if not n["cvm_up"] or S.netfault(n):
            sh.out(f"ssh: connect to host {n['cvm_ip']} port 22: No route to host"); continue
        sh.run_in(("cvm", n["id"]), args)


def c_hostssh(sh, args):
    cl = _cl(sh)
    if not cl or not args:
        return
    for n in S.cl_nodes(sh.st, cl):
        sh.out(f"================== {n['ahv_ip']} =================")
        if not n["ahv_up"] or S.netfault(n):
            sh.out("unreachable"); continue
        sh.run_in(("ahv", n["id"]), args)


def c_log_collector(sh, args):
    if args[:1] != ["run"]:
        sh.out('usage: log_collector run --start_time="-4h"'); return
    n = sh.cur_node()
    name = f"NTNX-log-{n['cvm_ip']}-{datetime.datetime.now():%Y%m%d-%H%M}.tar.gz"
    sh.st["files"].append(name)
    sh.st["done"]["log_collector"] = True
    sh.out(f"Collecting logs... done\n번들 생성: /home/nutanix/data/log_collector/{name}")
    sh.out("※ 외부 전달 전 고객명/IP/호스트명/계정 등 민감정보 포함 여부 확인. 경로는 버전별로 다를 수 있음.")


def c_ls(sh, args):
    if any("log_collector" in a for a in args):
        for f in sh.st["files"]:
            sh.out(f"-rw-r--r-- 1 nutanix nutanix 182M {f}")
        if not sh.st["files"]:
            sh.out("(비어 있음)")
    else:
        sh.out("(시뮬레이터: ls 는 log_collector 경로만 지원)")


def c_cvm_shutdown(sh, args):
    n = sh.cur_node()
    st = sh.st
    if n["state"] == "removing":
        S.violate(st, "Remove Host 진행 중 CVM 종료 시도"); sh.out("[중단] 노드 제거 작업 중에는 CVM 을 임의 종료하지 않는다."); return
    if n["state"] != "maint":
        sh.out("[GUARD] 호스트가 유지보수 모드(kMaintenance)가 아님. Hot-swap 부품이면 CVM 종료 불필요, 전원차단 작업이면 먼저 Maintenance Mode."); return
    if not sh.need("cvm_shutdown", ("approve",)):
        return
    if "log_collector" not in st["done"]:
        sh.out("[권고] 부품 교체 전 log_collector 로 로그 번들을 먼저 확보하세요 (이번엔 진행).")
    n["cvm_up"] = False
    sh.stack.pop()
    sh.out("CVM shutdown 완료. SSH 세션 종료됨 -> `field power-on` 은 부품교체/재기동 시.")


def c_lcm(sh, args):
    if args[:1] != ["aos-upgrade"] or len(args) < 2:
        sh.out("usage: lcm aos-upgrade <version>"); return
    cl = _cl(sh)
    if not cl:
        return
    if args[1] not in jump.SUPPORTED_AOS or jump._vt(args[1]) <= jump._vt(st_aos(sh, cl)):
        sh.out("업그레이드 대상 버전 오류 (상위 버전만, 지원 목록: %s)" % jump.SUPPORTED_AOS); return
    if not sh.need("AOS 업그레이드", ("approve", "ncc", "cluster_status")):
        return
    S.start_bg(sh.st, "lcm", cluster=cl, aos=args[1])
    sh.out(f"LCM: {cl} AOS {st_aos(sh, cl)} -> {args[1]} 롤링 업그레이드 시작 -> `wait`")


def st_aos(sh, cl):
    return sh.st["clusters"][cl]["aos"]


def c_host(sh, args):
    if args[:1] == ["list"]:
        return c_acli(sh, ["host.list"])
    sh.out("usage: host list")


def c_hostname(sh, args):
    sh.out(sh.cur_node()["name"] + "-CVM")


def c_ip(sh, args):
    n = sh.cur_node()
    sh.out(f"eth0: inet {n['cvm_ip']}/24 (CVM)   eth1: 192.168.5.2/25 (내부)")


# ====================== acli ======================
ACLI_CMDS = ["vm.list", "vm.get", "vm.on", "vm.off", "vm.shutdown", "vm.reboot", "vm.reset", "vm.migrate", "vm.update",
             "vm.disk_update", "vm.live_migrate", "vm.live_migrate_all", "vm.ureboot", "vm.snapshot_list", "snapshot.list", "snapshot.delete", "host.list", "host.get", "host.list_vms",
             "host.enter_maintenance_mode", "host.exit_maintenance_mode", "net.list", "net.create"]


def _vm(sh, name):
    cl = _cl(sh)
    v = sh.st["vms"].get(name)
    if not v or v["cluster"] != cl:
        sh.out(f"{name}: kNotFound (이 클러스터에 없는 VM)"); return None
    return v


def _hostname(sh, nid):
    return sh.st["nodes"][nid]["ahv_ip"]


def c_acli(sh, args):
    st = sh.st
    if not args:
        sh.out("<acropolis>  usage: acli <command>  (acli help)"); return
    cmd, a = args[0], args[1:]
    cl = _cl(sh)
    if not cl:
        return
    d, pos = kv(a)
    if cmd == "help":
        sh.out("\n".join(ACLI_CMDS))
        sh.out("※ vm.live_migrate / vm.live_migrate_all / vm.ureboot 는 원본 가이드 표기 명령 (vm.migrate / 호스트 비우기 / vm.reset 과 동일 동작).")
        sh.out("※ 실제 장비에서는 AOS 버전별 지원 구문을 `acli help` 로 재확인하세요."); return
    if cmd not in ACLI_CMDS:
        sh.out(f"Unknown command: {cmd}   (acli help 로 지원 구문 확인)"); return
    if cmd == "vm.live_migrate":
        cmd = "vm.migrate"
    if cmd == "vm.ureboot":
        cmd = "vm.reset"
    if cmd == "vm.live_migrate_all":
        src = find_node(st, d.get("host", ""))
        if not src or src["cluster"] != cl:
            sh.out("usage: acli vm.live_migrate_all host=<비울 호스트 IP>"); return
        if not sh.need("vm.live_migrate_all (노드 전체 VM 이동, 위험)", ("approve",)):
            return
        for v in S.vms_on(st, src["id"]):
            ok, err, hid = S.try_migrate(st, v, exclude=src["id"])
            if ok:
                v["host"] = hid; sh.out(f"{v['name']}: complete -> {_hostname(sh, hid)}")
            else:
                sh.out(f"{v['name']}: kInvalidArgument: {err}")
        sh.out("※ 노드 전체를 비우는 작업은 Maintenance/Remove Host 절차 병행 권장. 이후 호스트 VM 목록/서비스 재확인"); return
    if cmd == "vm.list":
        sh.out(table([[v["name"], v["uuid"]] for v in st["vms"].values() if v["cluster"] == cl], ["VM name", "VM UUID"]))
    elif cmd == "vm.get":
        v = _vm(sh, pos[0]) if pos else None
        if v:
            sh.out(f"{v['name']} {{\n  uuid: \"{v['uuid']}\"\n  state: {'kOn' if v['power'] == 'on' else 'kOff'}\n  host_name: \"{_hostname(sh, v['host'])}\"\n"
                   f"  num_vcpus: {v['vcpu']}\n  memory: {v['mem_gb']}G\n  disk: {v['disk_gb']}GB\n  nic: {v['net']} ip={v['ip']}\n"
                   f"  cpu_passthrough: {str(v['cpu_passthrough']).lower()}\n  cdrom_iso_attached: {str(v['cdrom_mounted']).lower()}\n"
                   f"  guest_tools: {'running' if v['tools_ok'] else 'not running'}\n  responsive: {'false' if v['hung'] else 'true'}\n}}")
            if v["post_pending"]:
                sh.out("  post_migration_todo: " + ", ".join(v["post_pending"]))
    elif cmd == "host.list":
        rows = []
        for n in S.cl_nodes(st, cl):
            rows.append([n["ahv_ip"], n["name"] + "-AHV", n["uuid"][:8], "kNormal" if n["state"] == "normal" else {"entering": "kEnteringMaintenanceMode", "maint": "kMaintenance", "removing": "kBeingRemoved"}[n["state"]], n["model"]])
        sh.out(table(rows, ["Hypervisor IP", "Hypervisor DNS Name", "Host UUID", "State", "Model"]))
    elif cmd in ("host.get", "host.list_vms"):
        n = find_node(st, pos[0]) if pos else None
        if not n or n["cluster"] != cl:
            sh.out("host not found"); return
        if cmd == "host.get":
            sh.out(f"{n['name']}-AHV state={n['state']} cpu_gen={n['cpu_gen']} mem_free={S.free_mem(st, n)}GB vms={len(S.vms_on(st, n['id']))}")
        else:
            sh.out(table([[v["name"], v["power"], v["mem_gb"], v["crit"]] for v in S.vms_on(st, n["id"])], ["VM name", "Power", "MemGB", "Crit"]))
    elif cmd == "vm.migrate":
        names = d["vm_list"].split(",") if "vm_list" in d else pos
        tgt = find_node(st, d["host"]) if "host" in d else None
        if "host" in d and not tgt:
            sh.out("host 를 찾을 수 없음"); return
        for nm in names:
            v = _vm(sh, nm)
            if not v:
                continue
            ok, err, hid = S.try_migrate(st, v, tgt)
            if ok:
                v["host"] = hid; sh.out(f"{nm}: complete  -> {_hostname(sh, hid)}")
            else:
                sh.out(f"{nm}: kInvalidArgument: {err}")
        sh.out("※ 이동 후 확인: vm.get(호스트/전원), 서비스 포트, Alerts, Resiliency")
    elif cmd in ("vm.on", "vm.off", "vm.shutdown", "vm.reboot", "vm.reset"):
        v = _vm(sh, pos[0]) if pos else None
        if not v:
            return
        risky = cmd in ("vm.off", "vm.reset")
        if risky:
            if not sh.need(f"acli {cmd} {v['name']}", ("approve",)):
                return
            if v["crit"] == "high" and st["guard"] and ("owner:" + v["name"]) not in st["done"]:
                sh.out(f"[GUARD] {v['name']} 는 중요(high) VM - 업무 담당자 협의 필요: change owner-ok {v['name']}"); return
            if v["power"] == "on" and not v["hung"] and v["tools_ok"] and cmd == "vm.off":
                sh.out("[경고] 응답하는 VM 입니다. 정상 종료(vm.shutdown)를 먼저 사용하세요."); S.violate(st, f"응답하는 VM 강제 종료: {v['name']}")
        if cmd == "vm.on":
            v["power"] = "on"; v["hung"] = False; sh.out(f"{v['name']}: pending -> complete (kOn)")
        elif cmd == "vm.off":
            v["power"] = "off"; v["hung"] = False; sh.out(f"{v['name']}: complete (kOff, 하드 전원차단)")
        elif cmd == "vm.reset":
            v["hung"] = False; v["power"] = "on"; sh.out(f"{v['name']}: complete (hard reset)")
        else:
            if v["hung"] or not v["tools_ok"]:
                sh.out(f"{v['name']}: ACPI 요청 전달됨 - 게스트 무응답, 종료 미완료 (Tasks/게스트 확인). 즉시 vm.off 금지, 원인 확인"); return
            v["power"] = "off" if cmd == "vm.shutdown" else "on"
            sh.out(f"{v['name']}: complete")
    elif cmd == "vm.update":
        v = _vm(sh, pos[0]) if pos else None
        if v and "cpu_passthrough" in d:
            if v["power"] != "off":
                sh.out("kInvalidArgument: VM 이 꺼져 있어야 변경 가능"); return
            v["cpu_passthrough"] = d["cpu_passthrough"].lower() == "true"; sh.out("complete")
    elif cmd == "vm.disk_update":
        v = _vm(sh, pos[0]) if pos else None
        if v and d.get("empty") == "true":
            v["cdrom_mounted"] = False; sh.out("complete (ISO 분리)")
    elif cmd in ("snapshot.list", "vm.snapshot_list"):
        rows = [[s["name"], s["vm"], s["created"], "DR" if s["dr"] else "-", s["owner"], s["size_gb"]] for s in st["snapshots"]
                if st["vms"].get(s["vm"], {}).get("cluster") == cl and (cmd == "snapshot.list" or (pos and s["vm"] == pos[0]))]
        sh.out(table(rows, ["Snapshot", "VM", "Created", "DR/Repl", "Owner", "GB"]))
    elif cmd == "snapshot.delete":
        s = next((x for x in st["snapshots"] if pos and x["name"] == pos[0]), None)
        if not s:
            sh.out("snapshot not found"); return
        if not sh.need("스냅샷 삭제", ("approve",)):
            return
        if s["dr"]:
            S.violate(st, f"DR/복제 연관 스냅샷 삭제: {s['name']}")
            sh.out("[경고] DR/복제 정책에 연결된 스냅샷입니다 - 복구 지점 손실!")
        st["snapshots"].remove(s); sh.out(f"{s['name']}: deleted")
        used, usable, pct = S.usage(st, cl)
        sh.out(f"(현재 사용률 {pct}%)")
    elif cmd == "host.enter_maintenance_mode":
        n = find_node(st, pos[0]) if pos else None
        if not n or n["cluster"] != cl:
            sh.out("host not found"); return
        if not sh.need("Maintenance Mode 진입", ("approve", "ncc", "cluster_status")):
            return
        lab, ft, why = S.fault_tolerance(st, cl)
        if lab != "OK":
            sh.out(f"kInvalidArgument: Data Resiliency {lab} ({why}) - 해결 전 유지보수 진입 금지"); S.violate(st, "Resiliency 비정상 상태에서 유지보수 진입 시도"); return
        if not st["done"].get("ncc_clean", True):
            sh.out("[경고] 마지막 NCC 에 FAIL 이 있었습니다 - 원인 해결 후 진행 권고"); 
        stuck = []
        n["state"] = "entering"
        for v in S.vms_on(st, n["id"]):
            if v["power"] == "on":
                ok, err, hid = S.try_migrate(st, v, exclude=n["id"])
                if ok:
                    v["host"] = hid
                else:
                    stuck.append((v["name"], err))
        if stuck:
            sh.out("Pending: kEnteringMaintenanceMode (VM drain 미완료)")
            for nm, e in stuck:
                sh.out(f"   stuck VM {nm}: {e}")
            sh.out("-> 진단: prism tasks / host.list_vms / vm.get / 목적지 자원. 강제종료(vm.off) 먼저 금지")
        else:
            n["state"] = "maint"; sh.out(f"{n['ahv_ip']}: kMaintenance (VM 이동 완료). 실제 상태/VM 위치를 별도 검증하세요.")
    elif cmd == "host.exit_maintenance_mode":
        n = find_node(st, pos[0]) if pos else None
        if not n or n["cluster"] != cl:
            sh.out("host not found"); return
        if not (n["cvm_up"] and n["ahv_up"]):
            sh.out("kInvalidArgument: CVM/AHV 가 아직 정상 복귀하지 않음 - 복귀·클러스터 안정화 확인 후 해제"); return
        n["state"] = "normal"; sh.out(f"{n['ahv_ip']}: kNormal. 이후 cluster status / Resiliency / VM 서비스 확인")
    elif cmd == "net.list":
        sh.out(table([[k, v] for k, v in st["clusters"][cl]["networks"].items()], ["Network", "VLAN"]))
    elif cmd == "net.create":
        if pos and "vlan" in d:
            st["clusters"][cl]["networks"][pos[0]] = int(d["vlan"]); sh.out(f"{pos[0]}: complete (vlan {d['vlan']})")


# ====================== ncli ======================
def finish_pd_migrate(st, t, msgs):
    for nm in t["vms"]:
        v = st["vms"][nm]
        v["cluster"] = t["target"]
        v["host"] = S.place_new_vm(st, t["target"])
        v["power"] = "on"
    msgs.append(f"[task] PD {t['pd']} 마이그레이션 완료: {len(t['vms'])}개 VM -> {t['target']} 기동")


def c_ncli(sh, args):
    st = sh.st
    if len(args) < 2:
        sh.out("<ncli> usage: ncli <entity> <action> [key=value]"); return
    ent, act = args[0], args[1]
    d, pos = kv(args[2:])
    cl = _cl(sh)
    if not cl and not (ent == "cluster" and act == "discover-nodes"):
        return
    c = st["clusters"].get(cl) if cl else None
    if ent == "cluster" and act in ("info", "get-details"):
        sh.out(f"    Cluster Id           : {c['uuid']}\n    Cluster Name         : {cl}\n    Cluster Version      : {c['aos']}\n"
               f"    Cluster VIP          : {c['vip']}\n    Nodes                : {len(c['nodes'])}\n    Replication Factor   : {c['rf']}")
    elif ent == "cluster" and act == "get-domain-fault-tolerance-status":
        lab, ft, why = S.fault_tolerance(st, cl)
        for comp in ["STATIC_CONFIGURATION", "ZOOKEEPER", "METADATA", "OPLOG", "EXTENT_GROUPS"]:
            sh.out(f"    Domain Type: NODE  Component Type: {comp:22s} Current Fault Tolerance: {ft}")
        sh.out(f"※ Data Resiliency = {lab} {why}")
    elif ent == "cluster" and act == "discover-nodes":
        rows = [[n["uuid"], n["cvm_ip"], n["model"], n["aos"], n["state"]] for n in st["nodes"].values() if n["state"] == "unconfigured" and n["cvm_up"]]
        sh.out(table(rows, ["Node UUID", "CVM IP", "Model", "AOS", "State"]) if rows else "(발견된 unconfigured 노드 없음 - Foundation 이미징 확인)")
    elif ent == "cluster" and act == "add-node":
        return _add_node(sh, cl, d)
    elif ent == "cluster" and act == "edit-params" and "new-name" in d:
        nn = d["new-name"]
        st["clusters"][nn] = st["clusters"].pop(cl); st["clusters"][nn]["name"] = nn
        for n in st["nodes"].values():
            if n["cluster"] == cl:
                n["cluster"] = nn
        for v in st["vms"].values():
            if v["cluster"] == cl:
                v["cluster"] = nn
        sh.out(f"Cluster name -> {nn}")
    elif ent in ("storagepool", "storage-pool") and act == "ls":
        used, usable, pct = S.usage(st, cl)
        sh.out(f"    Name                      : default-storage-pool-{c['uuid'][:6]}\n    Capacity (Usable)         : {usable} TiB\n"
               f"    Used (Logical)            : {used} TiB ({pct}%)\n    Free                      : {round(usable - used, 2)} TiB\n    RF                        : {c['rf']}")
        sh.out("※ 임계치는 환경/RF/장애복구 여유/스냅샷·복제 용량으로 판단. 90/95% 공통 기준 아님.")
    elif ent == "container" and act == "create" and "name" in d:
        c["containers"].append(d["name"]); sh.out(f"container {d['name']} created (RF{c['rf']})")
    elif ent == "container" and act == "ls":
        for ct in c["containers"]:
            u = sum(v["disk_gb"] for v in st["vms"].values() if v["cluster"] == cl and v["container"] == ct) / 1024
            sh.out(f"    Name: {ct}   Used: {round(u, 2)} TiB   RF: {c['rf']}   Compression: on")
    elif ent == "disk" and act == "ls":
        rows = [[n["name"], dk["slot"], dk["type"], dk["serial"], dk["state"].upper()] for n in S.cl_nodes(st, cl) for dk in n["disks"]]
        sh.out(table(rows, ["Host", "Slot", "Tier", "Serial", "Status"]))
    elif ent == "host" and act == "ls":
        sh.out(table([[n["id"], n["uuid"][:8], n["ahv_ip"], n["cvm_ip"], n["state"]] for n in S.cl_nodes(st, cl)], ["ID", "UUID", "Hypervisor IP", "CVM IP", "State"]))
    elif ent == "host" and act == "remove-start":
        return _remove_host(sh, cl, d)
    elif ent == "host" and act == "get-remove-status":
        for t in S.bg_active(st, "remove_host"):
            sh.out(f"{st['nodes'][t['node']]['name']}: Remove 진행 {t['progress']}%")
        if not S.bg_active(st, "remove_host"):
            sh.out("진행 중인 Remove 작업 없음 (완료 여부는 host ls / Resiliency 로 재확인)")
    elif ent in ("protection-domain", "pd"):
        return _pd(sh, cl, act, d)
    elif ent in ("remote-site",):
        return _remote_site(sh, cl, act, d)
    elif ent == "op" and act == "list":
        rows = [[t["id"], t["kind"], t.get("node") or t.get("plan") or t.get("cluster") or "-", f"{t['progress']}%", "Completed" if t["done"] else "Running"] for t in st["bg"]]
        sh.out(table(rows, ["Op ID", "Operation", "Target", "Progress", "Status"]) if rows else "(진행/최근 오퍼레이션 없음)")
        sh.out("※ 시뮬레이터의 백그라운드 작업 목록. 스토리지 블록 이동량/완료율의 정밀 지표는 아님 -> Resiliency/Tasks/Curator 와 함께 판단")
    else:
        sh.out(f"Error: unknown ncli syntax '{ent} {act}'  (ncli help 확인 / 추측 실행 금지)")


def _add_node(sh, cl, d):
    st = sh.st
    n = next((x for x in st["nodes"].values() if x["uuid"] == d.get("node-uuid") or x["uuid"][:8] == d.get("node-uuid")), None)
    if not n or n["state"] != "unconfigured":
        sh.out("node-uuid 오류 또는 unconfigured 상태 아님 (discover-nodes)"); return
    c = st["clusters"][cl]
    if n["aos"] != c["aos"]:
        sh.out(f"Precheck FAIL: AOS 불일치 (node {n['aos']} / cluster {c['aos']}). 지원되는 조합으로 재이미징 또는 클러스터 업그레이드"); return
    models = {x["model"] for x in S.cl_nodes(st, cl)}
    if n["model"] not in models and st["compat"] != "supported":
        sh.out(f"Precheck FAIL: 이종 모델 혼합 ({n['model']} + {sorted(models)}) - 호환성 미확인/미지원. `compat check` -> `compat confirm supported ...` 또는 신규 클러스터 경로(docs/07)"); return
    if not sh.need("노드 확장(Expand Cluster)", ("approve", "compat", "license", "ncc", "cluster_status")):
        return
    lab, ft, why = S.fault_tolerance(st, cl)
    if lab != "OK":
        sh.out(f"Precheck FAIL: Data Resiliency {lab} - 해결 후 확장"); return
    n.update(cluster=cl, state="normal"); c["nodes"].append(n["id"])
    S.start_bg(st, "resync", cluster=None, desc=f"{n['name']} 편입 후 디스크 재분배(Curator)")
    sh.out(f"{n['name']} 편입 완료. 편입 후 확인: cluster status / host ls / Resiliency / 용량 / Alerts / VM")


def _remove_host(sh, cl, d):
    st = sh.st
    n = find_node(st, d.get("id", ""))
    if not n or n["cluster"] != cl:
        sh.out("id 오류 (ncli host ls)"); return
    rem = [x for x in S.cl_nodes(st, cl) if x["id"] != n["id"] and x["state"] != "removing"]
    if len(rem) < 3:
        sh.out("Precheck FAIL: 제거 후 노드 3개 미만"); return
    left = [v for v in S.vms_on(st, n["id"]) if v["power"] == "on"]
    if left:
        sh.out(f"Precheck FAIL: 호스트에 VM {len(left)}개 존재 ({', '.join(v['name'] for v in left[:4])}...) - 먼저 이동"); return
    lab, ft, why = S.fault_tolerance(st, cl)
    if lab != "OK":
        sh.out(f"Precheck FAIL: Data Resiliency {lab}"); return
    used, usable, pct = S.usage(st, cl)
    after = sum(x["raw_tib"] for x in rem) / st["clusters"][cl]["rf"]
    if used > after * 0.75:
        sh.out(f"Precheck FAIL: 제거 후 용량 부족 (사용 {used} TiB / 제거 후 usable {round(after, 1)} TiB, 시뮬레이터 규칙 75%). 용량 계획 재검토"); return
    if not sh.need("Remove Host", ("approve", "ncc", "cluster_status")):
        return
    n["state"] = "removing"
    S.start_bg(st, "remove_host", node=n["id"], cluster=cl)
    sh.out(f"Remove Host 시작: {n['name']}.  `ncli host get-remove-status` / `prism tasks`. 완료 전 전원차단·분리 금지")


def _pd(sh, cl, act, d):
    st = sh.st
    if act == "create" and "name" in d:
        st["pds"][d["name"]] = dict(name=d["name"], vms=[], cluster=cl); sh.out(f"PD {d['name']} created")
    elif act == "protect":
        pd = st["pds"].get(d.get("name"))
        if not pd:
            sh.out("PD not found"); return
        for nm in d.get("vm-names", "").split(","):
            if nm not in st["vms"] or st["vms"][nm]["cluster"] != cl:
                sh.out(f"{nm}: VM not found"); return
            pd["vms"].append(nm)
        sh.out(f"protected: {pd['vms']}")
    elif act == "ls":
        for p in st["pds"].values():
            sh.out(f"{p['name']}: {', '.join(p['vms'])}")
    elif act == "migrate":
        pd, rs = st["pds"].get(d.get("name")), st["remote_sites"].get(d.get("remote-site"))
        if not pd or not rs:
            sh.out("PD 또는 remote-site 없음"); return
        tgt = st["clusters"][rs["cluster"]]
        errs = []
        for nm in pd["vms"]:
            v = st["vms"][nm]
            if v["net"] not in tgt["networks"]:
                errs.append(f"{nm}: 대상 클러스터에 네트워크 {v['net']} 없음 (acli net.create)")
            if v["container"] not in tgt["containers"]:
                errs.append(f"{nm}: 대상 클러스터에 컨테이너 {v['container']} 없음")
        gb = sum(st["vms"][n]["disk_gb"] for n in pd["vms"])
        u, us, pct = S.usage(st, rs["cluster"])
        if u + gb / 1024 > us * 0.8:
            errs.append("대상 클러스터 용량 부족")
        lab, ft, why = S.fault_tolerance(st, rs["cluster"])
        if lab != "OK":
            errs.append(f"대상 클러스터 Resiliency {lab}")
        if errs:
            sh.out("Precheck FAIL:\n  " + "\n  ".join(errs)); return
        if not sh.need("PD Migrate (VM 전원 Off 발생)", ("approve",)):
            return
        for nm in pd["vms"]:
            v = st["vms"][nm]
            if v["crit"] == "high" and st["guard"] and "owner:" + nm not in st["done"]:
                sh.out(f"[GUARD] {nm} 중요 VM - 컷오버 정지시간 협의: change owner-ok {nm}"); return
        for nm in pd["vms"]:
            st["vms"][nm]["power"] = "off"
        t = S.start_bg(st, "pd_migrate", pd=pd["name"], vms=list(pd["vms"]), target=rs["cluster"])
        t["speed"] = max(5, int(60000 / max(gb, 1)))
        sh.out(f"PD {pd['name']} migrate 시작: VM 종료 -> 최종 복제 -> 대상 기동.  `wait`  (예상 gb={gb})")
    else:
        sh.out("usage: ncli pd create|protect|ls|migrate")


def _remote_site(sh, cl, act, d):
    st = sh.st
    if act == "create" and "name" in d and "address-list" in d:
        ip = d["address-list"].split(":")[0]
        tgt = next((k for k, c in st["clusters"].items() if c["vip"] == ip and k != cl), None)
        if not tgt:
            sh.out(f"remote site {ip} 접속 실패: 대상 클러스터 VIP 확인 (포트 2009/2020, 방화벽)"); return
        if not jump.reach(sh, ip):
            sh.out("대상 VIP 통신 불가"); return
        st["remote_sites"][d["name"]] = dict(name=d["name"], address=ip, cluster=tgt)
        sh.out(f"remote-site {d['name']} -> {tgt} ({ip}) 생성")
    elif act == "ls":
        for r in st["remote_sites"].values():
            sh.out(f"{r['name']}  {r['address']}  cluster={r['cluster']}")
    else:
        sh.out("usage: ncli remote-site create name=<n> address-list=<VIP:2009> | ls")


COMMANDS = dict(cluster=c_cluster, ncc=c_ncc, genesis=c_genesis, allssh=c_allssh, hostssh=c_hostssh,
                log_collector=c_log_collector, ls=c_ls, cvm_shutdown=c_cvm_shutdown, lcm=c_lcm, hostname=c_hostname,
                ip=c_ip, ifconfig=c_ip, acli=c_acli, ncli=c_ncli, host=c_host)

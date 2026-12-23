"""점프호스트 레벨 도구: ping/ssh/Foundation/XCC/Prism(GUI 대체)/호환성/라이선스/변경승인/티켓/현장작업."""
import uuid

from .. import state as S
from .. import inventory as inv
from ..util import table, flags, find_node, rtt

SUPPORTED_AOS = ["6.5.5.2", "6.8.1", "6.10"]  # 시뮬레이터 가정 (실제는 Nutanix HCL/Release Notes 확인)


def _vt(v):
    return tuple(int(x) for x in v.split(".") if x.isdigit())


# ---------------- 네트워크 ----------------
def reach(sh, ip):
    st = sh.st
    src = sh.cur_node()
    if src and (S.netfault(src) or not src["cvm_up"] and sh.ctx[0] == "cvm"):
        return False
    for n in st["nodes"].values():
        if ip == n["xcc_ip"]:
            return n["xcc_up"]
        if ip == n["ahv_ip"]:
            return n["ahv_up"] and not S.netfault(n)
        if ip == n["cvm_ip"]:
            return n["cvm_up"] and not S.netfault(n)
    known = {inv.GATEWAY, inv.ONTAP_MGMT, inv.VCENTER_IP, inv.MOVE_IP}
    known |= {c["vip"] for c in st["clusters"].values()}
    known |= {h["ip"] for h in st["vmware"]["hosts"].values()}
    known |= {v["ip"] for v in st["vms"].values() if v["power"] == "on" and not v["hung"]}
    return ip in known


def c_ping(sh, args):
    cnt, target, i = 4, None, 0
    while i < len(args):
        if args[i] == "-c" and i + 1 < len(args):
            cnt = int(args[i + 1]); i += 2; continue
        target = args[i]; i += 1
    if not target:
        sh.out("usage: ping [-c count] <ip>"); return
    ok = reach(sh, target)
    sh.out(f"PING {target} ({target}) 56(84) bytes of data.")
    if ok:
        base = 1.0 if target.startswith("192.168.") else 0.4
        for s in range(1, cnt + 1):
            sh.out(f"64 bytes from {target}: icmp_seq={s} ttl=63 time={rtt(target + str(s), base)} ms")
        sh.out(f"\n--- {target} ping statistics ---\n{cnt} packets transmitted, {cnt} received, 0% packet loss")
    else:
        sh.out(f"From {target} icmp_seq=1 Destination Host Unreachable")
        sh.out(f"\n--- {target} ping statistics ---\n{cnt} packets transmitted, 0 received, 100% packet loss")
        sh.out("※ Ping 실패 = ICMP 차단/VLAN/라우팅/방화벽/장비 다운 중 하나. 원인 단정 금지 (docs/04 참고)")


def c_ssh(sh, args):
    if not args or "@" not in args[0]:
        sh.out("usage: ssh <user>@<ip>"); return
    user, ip = args[0].split("@", 1)
    st = sh.st
    if ip == inv.ONTAP_MGMT and user == "admin":
        sh.stack.append(("ontap", None)); sh.out("Password: ****\n(ONTAP 클러스터 관리 LIF)"); return
    n = find_node(st, ip)
    if not n or ip in (n["xcc_ip"],):
        sh.out(f"ssh: connect to host {ip} port 22: Connection timed out"); return
    if ip == n["cvm_ip"] and user == "nutanix":
        if not reach(sh, ip):
            sh.out(f"ssh: connect to host {ip} port 22: No route to host"); return
        sh.stack.append(("cvm", n["id"])); sh.out("nutanix@%s's password: ****\nNutanix Controller VM" % ip); return
    if ip == n["ahv_ip"] and user in ("root", "admin", "nutanix"):
        if not reach(sh, ip):
            sh.out(f"ssh: connect to host {ip} port 22: No route to host"); return
        sh.stack.append(("ahv", n["id"])); sh.out("root@%s's password: ****\nAcropolis Hypervisor (AHV)" % ip); return
    sh.out(f"Permission denied (publickey,password).  (user/ip 조합 확인: nutanix@<CVM>, root@<AHV>, admin@{inv.ONTAP_MGMT})")


# ---------------- 시간/상태 ----------------
def c_tick(sh, args):
    n = int(args[0]) if args else 1
    for m in S.tick(sh.st, n):
        sh.out(m)
    sh.out(f"(clock={sh.st['clock']})")


def c_wait(sh, args):
    for _ in range(80):
        if not S.bg_active(sh.st):
            break
        for m in S.tick(sh.st, 1):
            sh.out(m)
    sh.out(f"(모든 백그라운드 작업 완료, clock={sh.st['clock']})" if not S.bg_active(sh.st) else "(아직 진행 중 - 80 tick 초과)")


def c_status(sh, args):
    st = sh.st
    sh.out(f"clock={st['clock']}  guard={'ON' if st['guard'] else 'OFF'}  lab={st['lab']}  approve={st['done'].get('approve', '-')}")
    for cl in st["clusters"]:
        lab, ft, why = S.fault_tolerance(st, cl)
        used, usable, pct = S.usage(st, cl)
        sh.out(f"[{cl}] AOS {st['clusters'][cl]['aos']} nodes={len(st['clusters'][cl]['nodes'])} "
               f"resiliency={lab} used={used}/{usable} TiB ({pct}%)")
    act = S.bg_active(st)
    sh.out("진행 중 작업: " + (", ".join(f"{t['kind']}({t['progress']}%)" for t in act) or "-"))
    sh.out("선행절차 기록: " + (", ".join(k for k in st["done"]) or "-"))
    sh.out(f"위반 {len(st['violations'])}건 / 티켓 {len(st['tickets'])}건")


def c_reset(sh, args):
    sh.st.clear(); sh.st.update(S.new_state()); sh.stack[:] = [("jump", None)]
    sh.out("상태 초기화 완료 (기본 구성: HX3321 6대 클러스터 + HX650 V3 CN 7대 랙마운트 대기)")


def c_guard(sh, args):
    sh.st["guard"] = (args[:1] == ["on"]) if args else sh.st["guard"]
    sh.out(f"guard = {'ON' if sh.st['guard'] else 'OFF'}")


def c_history(sh, args):
    for i, h in enumerate(sh.st["history"][-50:], 1):
        sh.out(f"{i:3d}  {h}")


# ---------------- 변경승인/티켓 ----------------
def c_change(sh, args):
    st = sh.st
    if args[:1] == ["approve"] and len(args) > 1:
        st["done"]["approve"] = " ".join(args[1:]); sh.out(f"[변경승인 기록] {st['done']['approve']}")
    elif args[:1] == ["owner-ok"] and len(args) > 1:
        st["done"]["owner:" + args[1]] = True; sh.out(f"[업무담당자 협의 기록] {args[1]}")
    elif args[:1] == ["close"]:
        for k in [k for k in st["done"] if k == "approve" or k.startswith("owner:")]:
            del st["done"][k]
        sh.out("변경 종료 - 승인 기록 삭제")
    else:
        sh.out('usage: change approve "<사유>" | change owner-ok <VM> | change close')


def c_ticket(sh, args):
    st = sh.st
    if args[:1] == ["open"] and len(args) >= 3:
        vendor = args[1]
        names = {"nutanix": "Nutanix L3 Support", "kolon": "코오롱베니트 유지보수팀", "lenovo": "Lenovo 서비스",
                 "netapp": "NetApp PartnerChoice 4hr Parts Del and SSP"}
        if vendor not in names:
            sh.out("vendor: nutanix | kolon | lenovo | netapp"); return
        no = "TKT-" + str(uuid.uuid4())[:6].upper()
        st["tickets"].append(dict(no=no, vendor=vendor, summary=" ".join(args[2:])))
        st["done"]["ticket"] = True
        sh.out(f"[{names[vendor]}] 티켓 {no} 개설: {' '.join(args[2:])}")
        sh.out("  준비물: 모델/시리얼, 로그번들(Log Collector/XCC Service Data/AutoSupport), 발생시각, 직전 변경이력")
    elif args[:1] == ["list"]:
        for t in st["tickets"]:
            sh.out(f"{t['no']}  {t['vendor']:8s} {t['summary']}")
    else:
        sh.out('usage: ticket open <nutanix|kolon|lenovo|netapp> "<요약>" | ticket list')


# ---------------- 현장 작업 ----------------
def c_field(sh, args):
    st = sh.st
    if len(args) < 2:
        sh.out("usage: field reseat-cable <node> | replace-disk <node> <slot> | reinsert-disk <node> <slot> | power-on <node>"); return
    act = args[0]
    n = find_node(st, args[1])
    if not n:
        sh.out("node not found"); return
    if act == "reseat-cable":
        n["uplinks"] = {k: "up" for k in n["uplinks"]}
        sh.out(f"[현장] {n['name']} 케이블/트랜시버 재장착, 업링크 Up")
    elif act in ("replace-disk", "reinsert-disk") and len(args) >= 3:
        slot = int(args[2])
        d = next((x for x in n["disks"] if x["slot"] == slot), None)
        if not d:
            sh.out("slot not found"); return
        if act == "reinsert-disk":
            d["state"] = "online"; sh.out("[현장] 디스크 재장착"); S.start_bg(st, "resync", cluster=n["cluster"], desc="디스크 재장착 resync"); return
        if not sh.need("디스크 교체", ("approve",)):
            return
        if d["state"] == "online":
            d["state"] = "offline"
            S.violate(st, f"정상 디스크 오인 제거: {n['name']} slot{slot}")
            sh.out(f"[현장][경고] {n['name']} slot{slot} 은(는) 정상 디스크였습니다! 오인 제거 -> Degraded. `field reinsert-disk` 로 복구")
            return
        d.update(state="online", serial=d["serial"] + "-R")
        S.start_bg(st, "resync", cluster=n["cluster"], desc=f"{n['name']} slot{slot} 디스크 resync")
        sh.out(f"[현장] {n['name']} slot{slot} 교체 완료 (hot-swap). 재구성 진행 -> `wait` 후 데이터 보호 상태 확인")
    elif act == "power-on":
        if not n["ahv_up"]:
            n["ahv_up"] = True
        if not n["cvm_up"]:
            S.start_bg(st, "cvm_boot", node=n["id"])
        sh.out(f"[현장] {n['name']} 전원/CVM 기동 시작 -> `wait`")
    else:
        sh.out("unknown field action")


# ---------------- XCC ----------------
def c_xcc(sh, args):
    st = sh.st
    if len(args) < 2:
        sh.out("usage: xcc status|events <node|xcc-ip>"); return
    n = find_node(st, args[1])
    if not n or not n["xcc_up"]:
        sh.out("XCC 접속 불가 (관리망/IP/케이블 확인 - XCC 무응답 = 서버 전원 꺼짐 으로 단정 금지)"); return
    sh.out(f"XCC {n['xcc_ip']}  {n['model']}  S/N {n['serial']}  Rack {n['rack']}")
    if args[0] == "status":
        pw = "On" if n["ahv_up"] else "Off"
        sh.out(f"Power: {pw}   System Health: {'Warning' if any(d['state'] != 'online' for d in n['disks']) else 'Normal'}")
        for d in n["disks"]:
            sh.out(f"  Drive slot{d['slot']:<2} {d['type']:5s} {d['serial']:14s} {d['state']}")
    else:
        ev = [f"Drive slot{d['slot']} {d['state']} ({d['serial']})" for d in n["disks"] if d["state"] != "online"]
        ev += [f"NIC {k} link down" for k, v in n["uplinks"].items() if v == "down"]
        sh.out("Event log: " + ("; ".join(ev) if ev else "(최근 이상 이벤트 없음)"))
        sh.out("※ 부품 교체/지원요청 시 'Service Data' 수집 필요")


# ---------------- Prism (GUI 대체) ----------------
def c_prism(sh, args):
    st = sh.st
    what = args[0] if args else ""
    if what == "alerts":
        f = S.findings(st)
        sh.out(table([[a["sev"], a["check"], a["node"], a["msg"]] for a in f], ["Severity", "Check", "Entity", "Message"]) if f else "(알림 없음)")
    elif what == "tasks":
        rows = [[t["kind"], t.get("node") or t.get("plan") or t.get("cluster") or "-", f"{t['progress']}%", "Succeeded" if t["done"] else "Running"] for t in st["bg"]]
        sh.out(table(rows, ["Operation", "Target", "Progress", "Status"]) if rows else "(Tasks 없음)")
        sh.out("※ Tasks 에 안 보여도 백그라운드 작업이 없다고 단정 금지. Succeeded 만으로 정상 판정 금지.")
    elif what == "hardware":
        rows = []
        for n in st["nodes"].values():
            rows.append([n["id"], n["name"], n["model"], n["cluster"] or "-", n["state"], n["ahv_ip"], n["cvm_ip"], n["xcc_ip"]])
        sh.out(table(rows, ["ID", "Host", "Model", "Cluster", "State", "AHV IP", "CVM IP", "XCC IP"]))
    elif what == "resiliency":
        for cl in st["clusters"]:
            lab, ft, why = S.fault_tolerance(st, cl)
            sh.out(f"[{cl}] Data Resiliency: {lab} (Node FT={ft}) {why}")
    elif what == "storage":
        for cl in st["clusters"]:
            used, usable, pct = S.usage(st, cl)
            sh.out(f"[{cl}] used {used} TiB / usable {usable} TiB ({pct}%)  RF{st['clusters'][cl]['rf']}")
    elif what == "vms":
        rows = [[v["name"], v["cluster"], st["nodes"][v["host"]]["name"] if v["host"] else "-", v["power"], v["crit"], v["mem_gb"], v["disk_gb"]] for v in st["vms"].values()]
        sh.out(table(rows, ["VM", "Cluster", "Host", "Power", "Crit", "MemGB", "DiskGB"]))
    else:
        sh.out("usage: prism alerts|tasks|hardware|resiliency|storage|vms   (Prism GUI 화면 대체)")


# ---------------- Foundation ----------------
def c_foundation(sh, args):
    st = sh.st
    sub = args[0] if args else ""
    if sub == "discover":
        rows = [[n["id"], n["model"], n["xcc_ip"], n["ahv_ip"], n["cvm_ip"], n["state"], n["aos"] or "-"]
                for n in st["nodes"].values() if n["state"] in ("racked", "unconfigured", "removed")]
        sh.out(table(rows, ["Node", "Model", "XCC IP(계획)", "AHV IP(계획)", "CVM IP(계획)", "State", "AOS"]))
    elif sub == "image":
        f, _ = flags(args[1:])
        aos, hv = f.get("aos"), f.get("hypervisor", "ahv")
        ids = [n["id"] for n in st["nodes"].values() if n["state"] in ("racked", "removed")] if f.get("nodes") == "all-new" else str(f.get("nodes", "")).split(",")
        if not aos or not ids or ids == [""]:
            sh.out("usage: foundation image --nodes HW7,HW8,...|all-new --aos <ver> [--hypervisor ahv]"); return
        if aos not in SUPPORTED_AOS:
            sh.out(f"AOS {aos} 이미지 없음. 사용 가능: {SUPPORTED_AOS}"); return
        for i in ids:
            n = st["nodes"].get(i)
            if not n:
                sh.out(f"{i}: 노드 없음"); return
            if n["cluster"]:
                sh.out(f"{i}: 이미 클러스터({n['cluster']}) 소속 - 이미징 대상 아님 (Remove Host 선행)"); return
            if not n["xcc_up"]:
                sh.out(f"{i}: XCC 통신 불가 - 관리망/IP 확인"); return
            if "HX650" in n["model"] and _vt(aos) < (6, 8):
                sh.out(f"{i}: {n['model']} 은 AOS {aos} 미지원 (시뮬레이터 가정: >=6.8, 실제는 HCL 확인)"); return
        if not sh.need("Foundation 이미징", ("approve",)):
            return
        for i in ids:
            n = st["nodes"][i]; n["state"] = "imaging"
            S.start_bg(st, "foundation", node=i, aos=aos)
        sh.out(f"Foundation 이미징 시작: {','.join(ids)} AOS {aos}/{hv}  -> `wait` 또는 `tick 3`")
    elif sub == "status":
        for t in st["bg"]:
            if t["kind"] == "foundation":
                sh.out(f"{t['node']}  {t['progress']}%  {'done' if t['done'] else 'imaging'}")
    else:
        sh.out("usage: foundation discover | image --nodes ... --aos <ver> | status")


# ---------------- 호환성 / 라이선스 ----------------
def c_compat(sh, args):
    st = sh.st
    if args[:1] == ["check"]:
        sh.out("[혼합 클러스터 호환성 사전확인] 시뮬레이터는 판정하지 않습니다. 아래를 공식 자료로 직접 확인하세요.")
        sh.out("  구 노드: ThinkAgile HX3321 (1U) x6   신규: ThinkAgile HX650 V3 CN (2U) x7")
        for i, t in enumerate(["현재 AOS 버전이 HX650 V3 CN 을 지원하는가 (HCL/Release Notes)",
                               "AHV 버전/펌웨어(XCC, UEFI, NIC, 디스크 FW) 요구사항",
                               "HX3321 + HX650 V3 CN 동일 클러스터 혼합 허용 여부 (CPU 세대/스토리지 구성)",
                               "노드 확장 vs 신규 클러스터 생성 중 지원 경로",
                               "라이선스 코어/플래시 용량 충족 여부"], 1):
            sh.out(f"  {i}) {t}")
        sh.out('  확인 후: compat confirm supported|unsupported "<근거: 문서/케이스번호>"')
    elif args[:1] == ["confirm"] and len(args) >= 3 and args[1] in ("supported", "unsupported"):
        st["compat"] = args[1]; st["done"]["compat"] = " ".join(args[2:])
        sh.out(f"[기록] 혼합 호환성 = {args[1]} / 근거: {' '.join(args[2:])}")
    else:
        sh.out('usage: compat check | compat confirm supported|unsupported "<근거>"')


LICENSES = [  # (구분, 설비, SKU, 더미 S/N, 기간, 시작, 종료, 역할)  ※ S/N 은 임의 더미값
    ("SW1", "Nutanix 1", "R-SW-AOS-PRO-PRD", "SIM-LIC-21001-A", "12개월", None, None, "AOS Pro 가상화/스토리지 엔진"),
    ("SW2", "Nutanix 2", "R-SW-AOS-PRO-PRD", "SIM-LIC-21002-B", "12개월", None, None, "AOS Pro 가상화/스토리지 엔진"),
    ("SW3", "Nutanix 3", "R-SW-AOS-PRO-L3-PRD", "SIM-LIC-22003-C", "12개월", None, None, "Level 3 기술지원 포함 서브스크립션"),
    ("SW4", "Nutanix 4", "RSW-NCI-PRO-PR", "SIM-LIC-25004-D", "11개월", "2027-02-01", "2027-12-31", "NCI Pro 신규 클러스터 라이선스"),
    ("SW5", "Nutanix 5", "RSW-NCI-PRO-PR", "SIM-LIC-24005-E", "3개월", "2027-09-23", "2027-12-31", "NCI Pro 추가 라이선스"),
    ("SW6", "Nutanix 6", "RSW-NCM-STR-PR", "SIM-LIC-24006-F", "3개월", "2027-09-23", "2027-12-31", "Prism Central(NCM Starter) 중앙 관리"),
]


def c_license(sh, args):
    st = sh.st
    if args[:1] == ["show"]:
        sh.out(table([[a, c, d, f"{f or '-'} ~ {g or '-'}", h] for a, b, c, d, e, f, g, h in LICENSES], ["구분", "SKU", "S/N(더미)", "적용기간", "역할"]))
        sh.out("※ 실제 적용 여부는 포털/Prism License 화면과 대조 (`license verify`)")
    elif args[:1] == ["check"]:
        for a, b, c, d, e, f, g, h in LICENSES:
            sh.out(f"  {a} {c:22s} {e:6s} 문서 기재 기간 기준 사용   {h}")
        sh.out("체크: SKU/유형 일치, 코어·TiB 수량, 클러스터 UUID, 시작/종료일, L3 지원 대상 장비, 신규 7노드 수량 충족, Prism Central 적용")
    elif args[:1] == ["verify"] and len(args) > 1:
        st["done"]["license"] = " ".join(args[1:]); sh.out("[기록] 라이선스 대조 완료: " + st["done"]["license"])
    else:
        sh.out('usage: license show | check | verify "<근거>"')


def c_help(sh, args):
    sh.out("""
[점프호스트] ping, ssh nutanix@<CVM IP> | root@<AHV IP> | admin@%s(ONTAP)
[도구]  prism alerts|tasks|hardware|resiliency|storage|vms   xcc status|events <node>
        foundation discover|image|status   compat check|confirm   license show|check|verify
        change approve|owner-ok|close   ticket open|list   field reseat-cable|replace-disk|power-on
        vmware vm list|get|snapshot-remove|...   move source|target|plan ...
        tick [n] | wait | status | guard on|off | history | reset | exit
[랩]    lab list | lab start <번호> | lab steps | lab hint | lab check | lab solve
[CVM]   cluster status, ncc health_checks run_all, genesis status, allssh <cmd>, hostssh <cmd>,
        log_collector run, cvm_shutdown -P now, ncli ..., acli ..., lcm ..., ls
[AHV]   manage_ovs show_uplinks, virsh list|start
[ONTAP] storage failover|disk|aggregate|shelf ..., volume show|online, event log show, system node show
""" % inv.ONTAP_MGMT)


COMMANDS = dict(ping=c_ping, ssh=c_ssh, tick=c_tick, wait=c_wait, status=c_status, reset=c_reset, guard=c_guard,
                history=c_history, change=c_change, ticket=c_ticket, field=c_field, xcc=c_xcc, prism=c_prism,
                foundation=c_foundation, compat=c_compat, license=c_license, help=c_help)

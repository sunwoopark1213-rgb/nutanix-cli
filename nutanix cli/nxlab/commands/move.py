"""VMware -> Nutanix(AHV) 마이그레이션 (Nutanix Move 동작 시뮬레이션)."""
from .. import state as S
from .. import inventory as inv
from ..util import table, flags
from . import jump


def _plan(sh, name):
    p = sh.st["move"]["plans"].get(name)
    if not p:
        sh.out(f"plan '{name}' 없음")
    return p


def precheck(sh, p):
    st = sh.st
    tgt = st["clusters"][p["target"]]
    res = []
    ok = lambda m: res.append(("OK  ", m))
    warn = lambda m: res.append(("WARN", m))
    fail = lambda m: res.append(("FAIL", m))
    total = 0
    for nm in p["vms"]:
        v = st["vmware"]["vms"].get(nm)
        if not v:
            fail(f"{nm}: 소스 vCenter 에 없음"); continue
        total += sum(v["disks"])
        if v["snapshots"] > 0:
            fail(f"{nm}: 스냅샷 {v['snapshots']}개 존재 -> 삭제/통합 후 진행 (CBT/seed 오류 위험)")
        if v["rdm"]:
            fail(f"{nm}: RDM 디스크 -> 미지원. VMDK 변환 필요 (vmware vm convert-rdm)")
        if not v["tools_ok"]:
            (warn if p["prep"] == "manual" else fail)(f"{nm}: VMware Tools 미동작 -> 자동 게스트 준비/정적 IP 유지 불가 (tools-fix 또는 --prep manual)")
        if v["net"] not in p["netmap"]:
            fail(f"{nm}: 네트워크 매핑 없음 ({v['net']})")
        elif p["netmap"][v["net"]] not in tgt["networks"]:
            fail(f"{nm}: 대상 클러스터에 네트워크 {p['netmap'][v['net']]} 없음 -> acli net.create")
        if v["os"] == "Windows":
            warn(f"{nm}: Windows - VirtIO 드라이버 주입, 컷오버 후 VMware Tools 제거/IP 확인 필요")
        else:
            warn(f"{nm}: Linux - initramfs virtio 모듈, fstab(UUID)/NIC 이름 변경 확인")
        if v["fw"] == "efi":
            warn(f"{nm}: UEFI VM -> AHV UEFI 로 생성 (Secure Boot 설정 확인)")
    if p["container"] not in tgt["containers"]:
        fail(f"대상 컨테이너 {p['container']} 없음")
    u, us, pct = S.usage(st, p["target"])
    if u + total / 1024 > us * 0.8:
        fail(f"대상 용량 부족: 현재 {u}TiB + 이관 {round(total / 1024, 2)}TiB > usable {us}TiB 의 80%")
    else:
        ok(f"대상 용량 여유 확인 ({u}+{round(total / 1024, 2)} / {us} TiB)")
    lab, ft, why = S.fault_tolerance(st, p["target"])
    (ok if lab == "OK" else fail)(f"대상 클러스터 Data Resiliency: {lab}")
    ok("소스 NFS 데이터스토어(NetApp) 읽기 대역폭 - 업무시간 seed 는 대역폭 제한 권고")
    return res


def c_move(sh, args):
    st = sh.st
    mv = st["move"]
    if not jump.reach(sh, inv.MOVE_IP):
        sh.out("Move 어플라이언스 접속 불가"); return
    sub, rest = (args[0] if args else ""), args[1:]
    if sub == "source" and rest[:1] == ["add"]:
        f, pos = flags(rest[1:])
        if f.get("address") != inv.VCENTER_IP:
            sh.out(f"vCenter 접속 실패: --address {inv.VCENTER_IP} 확인"); return
        mv["sources"][pos[0]] = dict(name=pos[0], address=f["address"]); sh.out(f"source {pos[0]} 등록 (vCenter {st['vmware']['vcenter']})")
    elif sub == "target" and rest[:1] == ["add"]:
        f, pos = flags(rest[1:])
        if f.get("cluster") not in st["clusters"]:
            sh.out("대상 클러스터 없음: " + str(list(st["clusters"]))); return
        mv["targets"][pos[0]] = dict(name=pos[0], cluster=f["cluster"]); sh.out(f"target {pos[0]} -> {f['cluster']}")
    elif sub == "plan":
        return _plan_cmd(sh, rest)
    else:
        sh.out("usage: move source add <n> --address <vcenter> | move target add <n> --cluster <GASAN-OLD|GASAN-NEW> | move plan create|precheck|seed|status|cutover|postcheck|post-fix|rollback|cleanup")


def _plan_cmd(sh, rest):
    st = sh.st
    mv = st["move"]
    act = rest[0] if rest else ""
    f, pos = flags(rest[1:])
    if act == "create":
        if len(pos) < 1 or f.get("source") not in mv["sources"] or f.get("target") not in mv["targets"]:
            sh.out("usage: move plan create <name> --source <s> --target <t> --vms a,b --container <ctr> --network-map SRC=DST[,..] [--prep auto|manual]"); return
        vms = f.get("vms", "").split(",")
        missing = [v for v in vms if v not in st["vmware"]["vms"]]
        if missing:
            sh.out(f"소스에 없는 VM: {missing}"); return
        nm = {}
        for pair in str(f.get("network-map", "")).split(","):
            if "=" in pair:
                a, b = pair.split("=", 1); nm[a] = b
        mv["plans"][pos[0]] = dict(name=pos[0], target=mv["targets"][f["target"]]["cluster"], vms=vms, container=f.get("container", ""),
                                   netmap=nm, prep=f.get("prep", "auto"), state="created", progress=0, prechecked=False)
        sh.out(f"plan {pos[0]} 생성: {len(vms)} VM -> {mv['targets'][f['target']]['cluster']}"); return
    p = _plan(sh, pos[0]) if pos else None
    if act == "status" and not pos:
        sh.out(table([[p["name"], p["target"], len(p["vms"]), p["state"], f"{p['progress']}%"] for p in mv["plans"].values()], ["Plan", "Target", "VMs", "State", "Progress"])); return
    if not p:
        return
    if act == "precheck":
        res = precheck(sh, p)
        for lv, m in res:
            sh.out(f"[{lv}] {m}")
        p["prechecked"] = not any(l == "FAIL" for l, _ in res)
        sh.out("=> Precheck " + ("통과" if p["prechecked"] else "실패 - FAIL 항목 해결 후 재실행"))
    elif act == "seed":
        if not p["prechecked"]:
            sh.out("precheck 통과 필요"); return
        if not sh.need("seed(초기 복제)", ("approve",)):
            return
        gb = sum(sum(st["vmware"]["vms"][v]["disks"]) for v in p["vms"])
        t = S.start_bg(st, "move_seed", plan=p["name"]); t["speed"] = max(4, min(50, int(30000 / max(gb, 1))))
        p["state"] = "seeding"; sh.out(f"seed 시작 ({gb} GB). 소스 VM 은 계속 서비스 중. `wait` 후 status")
    elif act == "status":
        sh.out(f"{p['name']}: {p['state']} {p['progress']}%")
    elif act == "cutover":
        if p["state"] != "seeded":
            sh.out("seed 완료(seeded) 후 컷오버 가능 (`move plan status`)"); return
        if not sh.need("컷오버(소스 VM 정지)", ("approve",)):
            return
        for nm in p["vms"]:
            if st["vmware"]["vms"][nm]["crit"] == "high" and st["guard"] and "owner:" + nm not in st["done"]:
                sh.out(f"[GUARD] {nm} 중요 VM - 정지 시간/컷오버 윈도우 협의: change owner-ok {nm}"); return
        lab, ft, why = S.fault_tolerance(st, p["target"])
        if lab != "OK":
            sh.out(f"대상 클러스터 Resiliency {lab} - 컷오버 보류"); return
        for nm in p["vms"]:
            s = st["vmware"]["vms"][nm]
            s["power"] = "off"
            pend = ["VMware Tools 제거", "VirtIO/NGT 확인"] if s["os"] == "Windows" else ["open-vm-tools 제거", "NIC 이름/ifcfg 확인"]
            ip = s["ip"]
            if not s["tools_ok"]:
                pend.append("IP 재설정(정적 IP 유실)"); ip = "169.254.x.x"
            st["vms"][nm] = dict(name=nm, uuid=inv.uid("mv-" + nm), cluster=p["target"], host=S.place_new_vm(st, p["target"]), power="on",
                                 vcpu=s["vcpu"], mem_gb=s["mem_gb"], disk_gb=sum(s["disks"]), crit=s["crit"], os=s["os"], net=p["netmap"][s["net"]],
                                 container=p["container"], ip=ip, tools_ok=True, cdrom_mounted=False, cpu_passthrough=False, hung=False,
                                 origin="vmware-move", post_pending=pend)
        p["state"] = "cutover"
        sh.out(f"컷오버 완료: {len(p['vms'])} VM 이 {p['target']} 에서 기동. 소스 VM 은 Off(롤백용 보존). `move plan postcheck {p['name']}`")
    elif act == "postcheck":
        for nm in p["vms"]:
            v = st["vms"].get(nm)
            sh.out(f"{nm}: host={st['nodes'][v['host']]['name'] if v and v['host'] else '-'} ip={v['ip'] if v else '-'} 남은 작업: {v['post_pending'] or '없음'}" if v else f"{nm}: -")
        sh.out("최종 확인: 애플리케이션 포트/로그인/배치/DB 정합성, 모니터링·백업 에이전트 재등록, 호스트명/DNS, Alerts")
    elif act == "post-fix":
        for nm in p["vms"]:
            v = st["vms"].get(nm)
            if v:
                v["post_pending"] = []; v["ip"] = st["vmware"]["vms"][nm]["ip"]
        sh.out("후속 작업 완료 처리 (Tools 제거/드라이버/IP 복구)")
    elif act == "rollback":
        if p["state"] != "cutover":
            sh.out("cutover 상태에서만 롤백"); return
        if not sh.need("롤백", ("approve",)):
            return
        for nm in p["vms"]:
            st["vms"].pop(nm, None); st["vmware"]["vms"][nm]["power"] = "on"
        p["state"] = "rolled-back"; sh.out("롤백 완료: 대상 VM 삭제, 소스 VM 재기동")
    elif act == "cleanup":
        p["state"] = "completed"; sh.out("plan 완료 처리. 소스 VM 은 보존 기간 후 삭제(데이터스토어 용량 회수)")
    else:
        sh.out("unknown plan action")


COMMANDS = dict(move=c_move)

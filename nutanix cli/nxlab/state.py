"""시뮬레이터 상태 엔진: 저장/로드, 시간(tick), 용량·데이터 복원력 계산, 헬스 findings."""
import json
import os
import uuid

from . import inventory as inv

STATE_FILE = os.environ.get("NXLAB_STATE", os.path.join(os.getcwd(), ".nxlab_state.json"))

# 시뮬레이터 임계치 (※ 실제 환경 공통 기준이 아님 - 문서 지침: 90/95%를 공통 기준으로 쓰지 말 것)
SIM_WARN_PCT = 80
SIM_CRIT_PCT = 90
SPEED = dict(remove_host=12, resync=25, foundation=34, move_seed=20, pd_migrate=25, cvm_boot=50, lcm=10)


def new_state():
    return inv.build_all()


def load_or_new():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return new_state()


def save(st):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)


def violate(st, msg):
    st["violations"].append(msg)


# ---------- 조회 헬퍼 ----------
def vms_on(st, nid):
    return [v for v in st["vms"].values() if v["host"] == nid]


def cl_nodes(st, cl):
    return [st["nodes"][i] for i in st["clusters"][cl]["nodes"]]


def netfault(n):
    return all(s == "down" for s in n["uplinks"].values())


def free_mem(st, n):
    return n["mem_gb"] - sum(v["mem_gb"] for v in vms_on(st, n["id"]) if v["power"] == "on")


def usage(st, cl):
    c = st["clusters"][cl]
    used = sum(v["disk_gb"] for v in st["vms"].values() if v["cluster"] == cl) / 1024
    used += sum(s["size_gb"] for s in st["snapshots"] if st["vms"].get(s["vm"], {}).get("cluster") == cl) / 1024
    used += c.get("extra_used_tib", 0)
    raw = sum(n["raw_tib"] for n in cl_nodes(st, cl) if n["state"] != "removing")
    usable = raw / c["rf"]
    return round(used, 2), round(usable, 2), round(used / usable * 100, 1) if usable else 0


def bg_active(st, kind=None, cluster=None):
    return [t for t in st["bg"] if not t["done"] and (kind is None or t["kind"] == kind)
            and (cluster is None or t.get("cluster") == cluster)]


def fault_tolerance(st, cl):
    """(label, FT 값, 사유)"""
    bad = [n["name"] for n in cl_nodes(st, cl) if (not n["cvm_up"]) or netfault(n) or n["svc_down"]]
    disks = [f"{n['name']}:slot{d['slot']}" for n in cl_nodes(st, cl) for d in n["disks"] if d["state"] != "online"]
    if bad or disks:
        return "Degraded", 0, "CVM/네트워크/서비스 이상 노드=%s, 이상 디스크=%s" % (bad or "-", disks or "-")
    act = bg_active(st, "remove_host", cl) + bg_active(st, "resync", cl)
    if act:
        return "Rebuilding", 0, "%d개 백그라운드 복구/제거 작업 진행 중" % len(act)
    return "OK", 1, ""


def findings(st):
    """NCC / Prism Alerts 가 보여줄 이상 항목 생성 (상태 기반 + 시나리오 주입)."""
    f = []
    for cl in st["clusters"]:
        lab, ft, why = fault_tolerance(st, cl)
        if lab != "OK":
            f.append(dict(sev="critical" if lab == "Degraded" else "warn", check="data_resiliency_check", node=cl,
                          msg=f"Data Resiliency {lab}: {why}"))
        used, usable, pct = usage(st, cl)
        if pct >= SIM_CRIT_PCT:
            f.append(dict(sev="critical", check="storage_pool_space_check", node=cl,
                          msg=f"스토리지 사용률 {pct}% ({used}/{usable} TiB) - 시뮬레이터 임계 {SIM_CRIT_PCT}%"))
        elif pct >= SIM_WARN_PCT:
            f.append(dict(sev="warn", check="storage_pool_space_check", node=cl, msg=f"스토리지 사용률 {pct}%"))
        for n in cl_nodes(st, cl):
            if not n["cvm_up"]:
                f.append(dict(sev="critical", check="cvm_health_check", node=n["name"], msg=f"CVM {n['cvm_ip']} 응답 없음"))
            if netfault(n):
                f.append(dict(sev="critical", check="host_uplink_check", node=n["name"], msg="AHV 물리 업링크 전체 Down"))
            for s in n["svc_down"]:
                f.append(dict(sev="critical", check="cluster_services_down_check", node=n["name"], msg=f"서비스 {s} Down"))
            for d in n["disks"]:
                if d["state"] != "online":
                    f.append(dict(sev="critical", check="disk_online_check", node=n["name"],
                                  msg=f"디스크 slot{d['slot']} ({d['serial']}) 상태={d['state']}"))
            if n["state"] in ("entering",):
                f.append(dict(sev="warn", check="host_maintenance_check", node=n["name"], msg="유지보수 모드 진입 대기(Pending)"))
    for a in st["extra_alerts"]:
        f.append(a)
    return f


# ---------- VM 배치 / 마이그레이션 ----------
def try_migrate(st, vm, target=None, exclude=None):
    """(ok, err, host_id)"""
    if vm["power"] != "on":
        return False, "VM is not powered on", None
    if vm["cdrom_mounted"]:
        return False, "VM has ISO attached from a local resource (Cannot live migrate)", None
    if vm["hung"]:
        return False, "VM unresponsive: migration task timed out", None
    src = st["nodes"][vm["host"]]
    cands = [target] if target else [n for n in cl_nodes(st, vm["cluster"])]
    best = None
    err = "no suitable host"
    for n in cands:
        if n is None:
            return False, "target host not found in the VM's cluster", None
        if n["id"] == vm["host"] or n["id"] == exclude:
            continue
        if n["cluster"] != vm["cluster"]:
            err = f"host {n['ahv_ip']} is not in cluster {vm['cluster']}"
            continue
        if n["state"] != "normal" or not n["cvm_up"] or not n["ahv_up"] or netfault(n):
            err = f"host {n['ahv_ip']} is not schedulable (state={n['state']})"
            continue
        if vm["cpu_passthrough"] and n["cpu_gen"] != src["cpu_gen"]:
            err = (f"Cannot live migrate: cpu_passthrough enabled and host CPU generation differs "
                   f"({src['model']} -> {n['model']})")
            continue
        if free_mem(st, n) < vm["mem_gb"]:
            err = f"host {n['ahv_ip']} has insufficient memory ({free_mem(st, n)} GB free)"
            continue
        if best is None or free_mem(st, n) > free_mem(st, best):
            best = n
    if best is None:
        return False, err, None
    return True, "", best["id"]


def place_new_vm(st, cl):
    c = [n for n in cl_nodes(st, cl) if n["state"] == "normal" and n["cvm_up"]]
    return max(c, key=lambda n: free_mem(st, n))["id"] if c else None


def retry_entering(st, msgs):
    for n in st["nodes"].values():
        if n["state"] == "entering":
            stuck = False
            for vm in vms_on(st, n["id"]):
                if vm["power"] == "on":
                    ok, _, tgt = try_migrate(st, vm, exclude=n["id"])
                    if ok:
                        vm["host"] = tgt
                    else:
                        stuck = True
            if not stuck:
                n["state"] = "maint"
                msgs.append(f"[task] {n['name']}: 유지보수 모드 진입 완료 (kMaintenance)")


# ---------- 백그라운드 작업 ----------
def start_bg(st, kind, **kw):
    t = dict(id=str(uuid.uuid4())[:8], kind=kind, progress=0, done=False, speed=SPEED.get(kind, 20), **kw)
    st["bg"].append(t)
    return t


def _finish(st, t, msgs):
    k = t["kind"]
    if k == "remove_host":
        n = st["nodes"][t["node"]]
        c = st["clusters"][t["cluster"]]
        c["nodes"].remove(n["id"])
        n.update(cluster=None, state="removed", cvm_up=False, ahv_up=False, aos=None)
        msgs.append(f"[task] Remove Host {n['name']} 완료 - 클러스터 구성에서 제거됨")
    elif k == "foundation":
        n = st["nodes"][t["node"]]
        n.update(state="unconfigured", cvm_up=True, ahv_up=True, aos=t["aos"], hv="AHV-" + t.get("hv", "20230302"))
        msgs.append(f"[task] Foundation 이미징 완료: {n['name']} AOS {t['aos']}")
    elif k == "cvm_boot":
        n = st["nodes"][t["node"]]
        n["cvm_up"] = True
        msgs.append(f"[task] {n['name']} CVM 기동 완료")
    elif k == "lcm":
        c = st["clusters"][t["cluster"]]
        c["aos"] = t["aos"]
        for n in cl_nodes(st, t["cluster"]):
            n["aos"] = t["aos"]
        msgs.append(f"[task] {t['cluster']} AOS {t['aos']} 업그레이드 완료")
    elif k == "move_seed":
        p = st["move"]["plans"][t["plan"]]
        p["state"] = "seeded"
        msgs.append(f"[task] Move plan {p['name']} 초기 복제(seed) 완료 - 컷오버 대기")
    elif k == "pd_migrate":
        from .commands import nutanix
        nutanix.finish_pd_migrate(st, t, msgs)
    elif k == "resync":
        msgs.append(f"[task] {t.get('desc', 'resync')} 완료")


def tick(st, n=1):
    msgs = []
    for _ in range(n):
        st["clock"] += 1
        for t in st["bg"]:
            if t["done"]:
                continue
            t["progress"] = min(100, t["progress"] + t["speed"])
            if t["kind"] == "move_seed":
                st["move"]["plans"][t["plan"]]["progress"] = t["progress"]
            if t["progress"] >= 100:
                t["done"] = True
                _finish(st, t, msgs)
        retry_entering(st, msgs)
    return msgs

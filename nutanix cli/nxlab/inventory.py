"""실제 장비 인벤토리 (제공된 자산 문서 기준).

장비 모델/수량/위치는 문서 그대로이고, IP·용량·AOS 버전·VM 목록은 **실습용 가정값**입니다.
실제 값은 이 파일(또는 inventory_override.json)에서 교체하세요.
시리얼/라이선스 번호는 문서 지침(외부 공유·AI 붙여넣기 시 제거)에 따라 넣지 않았습니다.
"""
import uuid

SITE = "가산"
OLD_MODEL = "ThinkAgile HX3321"
NEW_MODEL = "ThinkAgile HX650 V3 CN"

# raw_tib / mem_gb / slots 는 가정값 (실제 구성으로 교체)
SPEC = {
    OLD_MODEL: dict(form="1U", raw_tib=15.36, mem_gb=512, cpu_gen="old", slots=4, disk="SSD", short="HX3321"),
    NEW_MODEL: dict(form="2U", raw_tib=30.72, mem_gb=1024, cpu_gen="new", slots=6, disk="NVMe", short="HX650V3"),
}
OLD_AOS = "6.8.1"        # 가정값
GATEWAY = "10.10.10.1"
OLD_VIP = "10.10.10.10"
NEW_VIP = "10.10.10.50"
ONTAP_MGMT = "10.10.10.101"
VCENTER_IP = "10.10.20.10"
MOVE_IP = "10.10.10.200"


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, "nxlab-" + key))


def make_node(idx, model, in_cluster):
    sp = SPEC[model]
    old = model == OLD_MODEL
    n = idx if old else idx - 6
    nid = f"HW{idx}"
    name = f"NTNX-{sp['short']}-{n:02d}"
    disks = [dict(slot=s, serial=f"DSK-{idx:02d}-{s}", type=sp["disk"], state="online",
                  size_tib=round(sp["raw_tib"] / sp["slots"], 2)) for s in range(1, sp["slots"] + 1)]
    return dict(
        id=nid, name=name, model=model, form=sp["form"], cpu_gen=sp["cpu_gen"], mem_gb=sp["mem_gb"],
        raw_tib=sp["raw_tib"], serial=(f"J30{idx:04d}XK" if old else f"J3A{idx:04d}HP"), loc=SITE,
        rack=f"RACK-A{(idx - 1) // 6 + 1:02d}/U{1 + ((idx - 1) % 6) * (1 if old else 2) + (0 if old else 10)}",
        xcc_ip=f"192.168.10.{10 + idx}" if old else f"192.168.10.{20 + n}",
        ahv_ip=f"10.10.10.{10 + idx}" if old else f"10.10.10.{30 + n}",
        cvm_ip=f"10.10.10.{20 + idx}" if old else f"10.10.10.{40 + n}",
        uuid=uid(nid), cluster="GASAN-OLD" if in_cluster else None,
        state="normal" if in_cluster else "racked",
        cvm_up=in_cluster, ahv_up=in_cluster, xcc_up=True,
        uplinks={"eth2": "up", "eth3": "up"}, svc_down=[],
        aos=OLD_AOS if in_cluster else None, hv="AHV-20230302" if in_cluster else None,
        disks=disks,
    )


VM_SPECS = [  # name, vcpu, mem, disk_gb, crit, os, net, container
    ("WEB-01", 4, 8, 100, "low", "Linux", "VLAN100-SERVICE", "ctr-prod"),
    ("WEB-02", 4, 8, 100, "low", "Linux", "VLAN100-SERVICE", "ctr-prod"),
    ("WEB-03", 4, 8, 100, "low", "Linux", "VLAN100-SERVICE", "ctr-prod"),
    ("WAS-01", 8, 16, 200, "mid", "Linux", "VLAN100-SERVICE", "ctr-prod"),
    ("WAS-02", 8, 16, 200, "mid", "Linux", "VLAN100-SERVICE", "ctr-prod"),
    ("WAS-03", 8, 16, 200, "mid", "Linux", "VLAN100-SERVICE", "ctr-prod"),
    ("WAS-04", 8, 16, 200, "mid", "Linux", "VLAN100-SERVICE", "ctr-prod"),
    ("DB-ORA-01", 16, 64, 2000, "high", "Linux", "VLAN200-DB", "ctr-prod"),
    ("DB-ORA-02", 16, 64, 2000, "high", "Linux", "VLAN200-DB", "ctr-prod"),
    ("DB-MS-01", 8, 32, 800, "high", "Windows", "VLAN200-DB", "ctr-prod"),
    ("AD-01", 2, 8, 100, "high", "Windows", "VLAN10-MGMT", "ctr-prod"),
    ("AD-02", 2, 8, 100, "high", "Windows", "VLAN10-MGMT", "ctr-prod"),
    ("DNS-01", 2, 4, 60, "high", "Linux", "VLAN10-MGMT", "ctr-prod"),
    ("MON-01", 4, 16, 500, "low", "Linux", "VLAN10-MGMT", "ctr-nonprod"),
    ("LOG-01", 4, 16, 1500, "low", "Linux", "VLAN10-MGMT", "ctr-nonprod"),
    ("BAK-01", 4, 16, 3000, "low", "Windows", "VLAN10-MGMT", "ctr-nonprod"),
    ("FILE-01", 4, 16, 4000, "mid", "Windows", "VLAN100-SERVICE", "ctr-prod"),
    ("ERP-APP-01", 8, 32, 400, "high", "Windows", "VLAN100-SERVICE", "ctr-prod"),
    ("ERP-APP-02", 8, 32, 400, "high", "Windows", "VLAN100-SERVICE", "ctr-prod"),
    ("BATCH-01", 4, 16, 300, "mid", "Linux", "VLAN100-SERVICE", "ctr-prod"),
    ("JUMP-01", 2, 4, 60, "low", "Linux", "VLAN10-MGMT", "ctr-nonprod"),
    ("TEST-01", 4, 8, 200, "low", "Linux", "VLAN100-SERVICE", "ctr-nonprod"),
    ("TEST-02", 4, 8, 200, "low", "Linux", "VLAN100-SERVICE", "ctr-nonprod"),
]


def build_vms():
    vms = {}
    for i, (name, cpu, mem, disk, crit, os_, net, ctr) in enumerate(VM_SPECS):
        vms[name] = dict(
            name=name, uuid=uid("vm-" + name), cluster="GASAN-OLD", host=f"HW{(i % 6) + 1}", power="on",
            vcpu=cpu, mem_gb=mem, disk_gb=disk, crit=crit, os=os_, net=net, container=ctr,
            ip=f"10.10.{100 if 'SERVICE' in net else 200 if 'DB' in net else 10}.{50 + i}",
            tools_ok=True, cdrom_mounted=False, cpu_passthrough=(name == "DB-ORA-01"),
            hung=False, origin="native", post_pending=[],
        )
    return vms


def build_snapshots():
    s = []
    for vm, d, dr in [("WEB-01", "2026-03-02", False), ("WEB-02", "2026-03-02", False), ("TEST-01", "2026-04-11", False),
                      ("TEST-02", "2026-04-11", False), ("LOG-01", "2026-05-20", False), ("BAK-01", "2026-06-01", False),
                      ("DB-ORA-01", "2026-10-21", True), ("DB-ORA-02", "2026-10-21", True),
                      ("DB-MS-01", "2026-10-21", True), ("ERP-APP-01", "2026-10-21", True)]:
        s.append(dict(name=f"snap-{vm}-{d}", vm=vm, created=d, dr=dr, size_gb=(800 if dr else 300),
                      owner="dr-policy" if dr else "ops-team"))
    return s


def build_ontap():
    models = {**{i: "NetApp FAS2552A" for i in range(1, 6)}, 6: "NetApp AFF-A200A", 7: "NetApp AFF-A200A",
              **{i: "NetApp FAS8300" for i in range(8, 12)}}
    nodes, aggrs, disks, shelves, vols = {}, {}, [], {}, {}
    for i in range(1, 12):
        nm = f"gasan-ntap-{i:02d}"
        # 각 항목 = 듀얼 컨트롤러(a/b) HA 시스템 1대 (FAS2552A/AFF-A200A/FAS8300 모두 섀시당 HA 쌍)
        nodes[f"STG{i}"] = dict(id=f"STG{i}", name=nm, model=models[i], serial=f"72100{i:05d}", loc=SITE,
                                partner=None, failover="connected",
                                maint="Post Warranty" if i >= 8 else "PartnerChoice 4hr Parts Del and SSP")
        aggrs[f"aggr1_{nm}"] = dict(name=f"aggr1_{nm}", owner=f"STG{i}", state="online", raid="normal", size_tib=20)
        shelves[f"SH{i}"] = dict(id=f"SH{i}", node=f"STG{i}", state="ok")
        for b in range(6):
            disks.append(dict(name=f"{i}.0.{b}", node=f"STG{i}", shelf=f"SH{i}", bay=b,
                              container="aggregate" if b < 4 else "spare",
                              aggr=f"aggr1_{nm}" if b < 4 else "-", state="ok"))
    for nm, stg, size in [("vmw_ds01", 6, 8), ("vmw_ds02", 7, 8), ("file_vol01", 8, 12), ("arch_vol01", 10, 10),
                          ("db_bak01", 1, 6), ("bak_vol02", 3, 6)]:
        vols[nm] = dict(name=nm, svm="svm_nx", aggr=f"aggr1_gasan-ntap-{stg:02d}", state="online", size_tib=size, used_pct=55)
    return dict(cluster="gasan-ntap", nodes=nodes, aggrs=aggrs, disks=disks, shelves=shelves, vols=vols,
                events=[], giveback_pending=[])


def build_vmware():
    hosts = {f"esxi-{i:02d}": dict(name=f"esxi-{i:02d}", ip=f"10.10.20.{10 + i}", ver="ESXi 7.0 U3") for i in range(1, 5)}
    # name, os, vcpu, mem, disks, fw, tools_ok, snaps, rdm, ds, net, ip, crit
    spec = [
        ("vm-web-a01", "Linux", 4, 8, [80], "bios", True, 0, False, "vmw_ds01", "VM-VLAN100", "10.10.100.121", "low"),
        ("vm-was-a01", "Linux", 8, 16, [150], "efi", True, 0, False, "vmw_ds01", "VM-VLAN100", "10.10.100.122", "mid"),
        ("vm-db-a01", "Linux", 16, 64, [100, 1500], "bios", True, 2, False, "vmw_ds02", "VM-VLAN200", "10.10.200.121", "high"),
        ("vm-ad-a01", "Windows", 4, 8, [100], "efi", True, 0, False, "vmw_ds01", "VM-VLAN10", "10.10.10.121", "high"),
        ("vm-erp-a01", "Windows", 8, 32, [200, 800], "bios", False, 0, False, "vmw_ds02", "VM-VLAN100", "10.10.100.123", "high"),
        ("vm-fs-a01", "Windows", 4, 16, [100, 2000], "bios", True, 0, False, "vmw_ds02", "VM-VLAN100", "10.10.100.124", "mid"),
        ("vm-leg-a01", "Linux", 4, 8, [100, 500], "bios", True, 0, True, "vmw_ds01", "VM-VLAN100", "10.10.100.125", "mid"),
        ("vm-mon-a01", "Linux", 4, 16, [300], "bios", True, 0, False, "vmw_ds01", "VM-VLAN10", "10.10.10.122", "low"),
    ]
    vms = {}
    for i, (n, os_, c, m, d, fw, t, sn, rdm, ds, net, ip, crit) in enumerate(spec):
        vms[n] = dict(name=n, os=os_, vcpu=c, mem_gb=m, disks=d, fw=fw, tools_ok=t, snapshots=sn, rdm=rdm,
                      ds=ds, net=net, ip=ip, crit=crit, host=f"esxi-{(i % 4) + 1:02d}", power="on")
    return dict(vcenter="vcsa01.gasan.local", ip=VCENTER_IP, hosts=hosts, vms=vms)


def build_all():
    nodes = {}
    for i in range(1, 7):
        nodes[f"HW{i}"] = make_node(i, OLD_MODEL, True)
    for i in range(7, 14):
        nodes[f"HW{i}"] = make_node(i, NEW_MODEL, False)
    clusters = {"GASAN-OLD": dict(
        name="GASAN-OLD", uuid=uid("cl-old"), vip=OLD_VIP, aos=OLD_AOS, rf=2,
        nodes=[f"HW{i}" for i in range(1, 7)], extra_used_tib=0.0,
        networks={"VLAN10-MGMT": 10, "VLAN100-SERVICE": 100, "VLAN200-DB": 200},
        containers=["ctr-prod", "ctr-nonprod"])}
    return dict(
        clock=0, nodes=nodes, clusters=clusters, vms=build_vms(), snapshots=build_snapshots(),
        bg=[], files=[], tickets=[], violations=[], done={}, guard=True, lab=None, history=[],
        compat=None, license_ok=False, ontap=build_ontap(), vmware=build_vmware(),
        move=dict(sources={}, targets={}, plans={}), pds={}, remote_sites={}, extra_alerts=[],
    )

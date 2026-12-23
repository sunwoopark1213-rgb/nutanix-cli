"""소스 VMware 환경 시뮬레이션 (vCenter + ESXi + NetApp NFS 데이터스토어)."""
from ..util import table


def c_vmware(sh, args):
    st = sh.st
    vw = st["vmware"]
    if args[:2] == ["vm", "list"]:
        sh.out(table([[v["name"], v["os"], v["vcpu"], v["mem_gb"], sum(v["disks"]), v["fw"], v["power"], v["host"], v["ds"]] for v in vw["vms"].values()],
                     ["VM", "OS", "vCPU", "MemGB", "DiskGB", "FW", "Power", "Host", "Datastore"]))
    elif args[:2] == ["vm", "get"] and len(args) > 2:
        v = vw["vms"].get(args[2])
        if not v:
            sh.out("VM not found"); return
        sh.out(f"{v['name']}  OS={v['os']} fw={v['fw']} tools={'running' if v['tools_ok'] else 'NOT running'} snapshots={v['snapshots']} "
               f"RDM={v['rdm']} net={v['net']} ip={v['ip']} disks={v['disks']} crit={v['crit']}")
    elif args[:2] == ["vm", "snapshot-remove"] and len(args) > 2:
        v = vw["vms"].get(args[2])
        if v and sh.need("스냅샷 삭제/통합", ("approve",)):
            v["snapshots"] = 0; sh.out(f"{v['name']}: 스냅샷 삭제/통합 완료 (디스크 consolidate 확인)")
    elif args[:2] == ["vm", "tools-fix"] and len(args) > 2:
        v = vw["vms"].get(args[2])
        if v:
            v["tools_ok"] = True; sh.out(f"{v['name']}: VMware Tools 서비스 재시작 -> running")
    elif args[:2] == ["vm", "convert-rdm"] and len(args) > 2:
        v = vw["vms"].get(args[2])
        if v and sh.need("RDM -> VMDK 변환", ("approve",)):
            v["rdm"] = False; sh.out(f"{v['name']}: RDM 디스크를 VMDK 로 변환(Storage vMotion) 완료")
    elif args[:2] == ["host", "list"]:
        sh.out(table([[h["name"], h["ip"], h["ver"]] for h in vw["hosts"].values()], ["ESXi", "IP", "Version"]))
    elif args[:2] == ["ds", "list"]:
        sh.out(table([[n, "NFS", "NetApp " + st["ontap"]["vols"][n]["aggr"]] for n in ("vmw_ds01", "vmw_ds02")], ["Datastore", "Type", "Backing"]))
    else:
        sh.out("usage: vmware vm list|get <vm>|snapshot-remove <vm>|tools-fix <vm>|convert-rdm <vm> | host list | ds list")


COMMANDS = dict(vmware=c_vmware)

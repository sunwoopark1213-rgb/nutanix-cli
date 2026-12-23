"""AHV 호스트(root) 에서 쓰는 명령."""
from .. import state as S


def c_manage_ovs(sh, args):
    n = sh.cur_node()
    if args[:1] != ["show_uplinks"]:
        sh.out("usage: manage_ovs show_uplinks"); return
    sh.out("Bridge: br0\n  Bond: br0-up\n    bond_mode: active-backup")
    for k, v in n["uplinks"].items():
        sh.out(f"    interface: {k}  link: {v}")
    if S.netfault(n):
        sh.out("※ 업링크 전체 Down -> 케이블/트랜시버/스위치 포트 -> VLAN/MTU 순으로 확인 (브리지 설정 임의 변경 금지)")
    sh.out("※ manage_ovs 는 AHV 전용 명령 (ESXi/일반 Linux 에 그대로 적용 금지)")


def c_virsh(sh, args):
    n = sh.cur_node()
    if args[:2] == ["list", "--all"]:
        sh.out(f" Id  Name                         State\n 1   {n['name']}-CVM   {'running' if n['cvm_up'] else 'shut off'}")
    elif args[:1] == ["start"]:
        if not n["cvm_up"]:
            S.start_bg(sh.st, "cvm_boot", node=n["id"]); sh.out("Domain started -> `wait`")
    else:
        sh.out("usage: virsh list --all | virsh start <domain>")


def c_ip(sh, args):
    n = sh.cur_node()
    sh.out(f"br0: inet {n['ahv_ip']}/24")


COMMANDS = dict(manage_ovs=c_manage_ovs, virsh=c_virsh, ip=c_ip)

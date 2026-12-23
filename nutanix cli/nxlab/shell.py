"""REPL 셸: 컨텍스트(jumphost / CVM / AHV / ONTAP)에 따라 사용 가능한 명령이 달라진다."""
import shlex
import sys

from . import state as S
from .commands import jump, nutanix, ahv, ontap, vmware, move
from . import lab

try:
    import readline  # noqa: F401  (방향키/히스토리)
except Exception:  # Windows 등
    pass

TOOLS = {}  # 어느 컨텍스트에서나 쓰는 도구/랩 명령
for mod in (jump, vmware, move, lab):
    TOOLS.update(mod.COMMANDS)

GUARD_LABEL = {
    "approve": "변경 승인   -> change approve \"<사유>\"",
    "ncc": "NCC 헬스체크 -> ncc health_checks run_all",
    "cluster_status": "클러스터 상태 -> cluster status",
    "log_collector": "로그 수집   -> log_collector run --start_time=\"-4h\"",
    "compat": "호환성 확인 기록 -> compat confirm supported|unsupported \"<근거>\"",
    "license": "라이선스 대조 기록 -> license verify \"<근거>\"",
    "ticket": "벤더 티켓 개설 -> ticket open <nutanix|kolon|lenovo|netapp> \"<요약>\"",
}


class Shell:
    def __init__(self, st=None, autosave=True):
        self.st = st if st is not None else S.load_or_new()
        self.stack = [("jump", None)]
        self.autosave = autosave

    # ---- 컨텍스트 ----
    @property
    def ctx(self):
        return self.stack[-1]

    def out(self, *a):
        print(*a)

    def cur_node(self):
        k, nid = self.ctx
        return self.st["nodes"][nid] if nid else None

    def cur_cluster(self):
        n = self.cur_node()
        return n["cluster"] if n else None

    def prompt(self):
        k, nid = self.ctx
        if k == "jump":
            return "jumphost:~$ "
        if k == "cvm":
            return f"nutanix@{self.st['nodes'][nid]['name']}-CVM:~$ "
        if k == "ahv":
            return f"[root@{self.st['nodes'][nid]['name']}-AHV ~]# "
        return "gasan-ntap::> "

    # ---- 가드 ----
    def need(self, action, tokens=("approve",)):
        if not self.st["guard"]:
            return True
        miss = [t for t in tokens if t not in self.st["done"]]
        if not miss:
            return True
        self.out(f"[GUARD] '{action}' 보류 - 선행 절차 누락:")
        for m in miss:
            self.out("   - " + GUARD_LABEL.get(m, m))
        self.out("   (연습 중 가드 해제: guard off)")
        return False

    def run_in(self, ctx, tokens):
        self.stack.append(ctx)
        try:
            self.dispatch(tokens)
        finally:
            self.stack.pop()

    # ---- 실행 ----
    def dispatch(self, tokens):
        kind = self.ctx[0]
        cmd = tokens[0]
        args = tokens[1:]
        if kind == "ontap":
            if cmd in ("exit", "logout"):
                self.stack.pop()
                self.out("Connection to ONTAP closed.")
                return
            if cmd in TOOLS and cmd in ("tick", "wait", "lab", "status", "change", "ticket", "help", "ping"):
                return TOOLS[cmd](self, args)
            return ontap.run(self, tokens)
        if cmd in ("exit", "logout"):
            if len(self.stack) > 1:
                self.stack.pop()
                self.out("logout\nConnection closed.")
            else:
                raise EOFError
            return
        table = nutanix.COMMANDS if kind == "cvm" else ahv.COMMANDS if kind == "ahv" else {}
        if cmd in table:
            return table[cmd](self, args)
        if cmd in TOOLS:
            return TOOLS[cmd](self, args)
        if cmd in nutanix.COMMANDS or cmd in ahv.COMMANDS:
            where = "CVM" if cmd in nutanix.COMMANDS else "AHV 호스트"
            self.out(f"bash: {cmd}: command not found   (힌트: {where}에 SSH 접속 후 사용)")
        else:
            self.out(f"bash: {cmd}: command not found   (help 로 명령 목록 확인)")

    def execute(self, line):
        line = line.strip()
        if not line or line.startswith("#"):
            return
        try:
            tokens = shlex.split(line)
        except ValueError as e:
            self.out(f"parse error: {e}")
            return
        self.st["history"].append(line)
        self.dispatch(tokens)
        if self.autosave:
            S.save(self.st)

    def loop(self):
        self.out("=" * 64)
        self.out(" Nutanix/ONTAP CLI 실습 시뮬레이터 (가산 센터)   'help' / 'lab list'")
        self.out(" ※ 학습용 시뮬레이터입니다. 실제 장비 명령은 버전별 공식 문서/CLI help 로 재확인하세요.")
        self.out("=" * 64)
        while True:
            try:
                line = input(self.prompt())
            except (EOFError, KeyboardInterrupt):
                self.out("\nbye")
                break
            try:
                self.execute(line)
            except EOFError:
                self.out("bye")
                break
            except Exception as e:  # 학습 도중 죽지 않도록
                self.out(f"[sim-error] {type(e).__name__}: {e}")


def main():
    Shell().loop()

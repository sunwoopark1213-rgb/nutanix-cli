"""NetApp ONTAP CLI 시뮬레이션 (gasan-ntap). 시스템/컨트롤러/쉘프 수량은 문서 대조 전 가정값."""
from .. import state as S
from ..util import table, kv


def _o(sh):
    return sh.st["ontap"]


def run(sh, tokens):
    o = _o(sh)
    line = " ".join(tokens)
    if line == "storage failover show":
        rows = []
        for n in o["nodes"].values():
            ca, cb = n["name"] + "a", n["name"] + "b"
            if n["failover"] == "connected":
                rows += [[ca, cb, "true", f"Connected to {cb}"], [cb, ca, "true", f"Connected to {ca}"]]
            else:  # takeover / waiting_giveback
                rows += [[ca, cb, "false", "Waiting for giveback"], [cb, ca, "false", f"In takeover of {ca} (giveback 대기)"]]
        sh.out(table(rows, ["Node", "Partner", "TakeoverPossible", "State Description"]))
        sh.out("※ 'Active' 문자열 하나로 정상 판정 금지: 파트너 연결/Takeover 가능/State Description/HA 인터커넥트/이벤트 함께 확인")
    elif line.startswith("storage failover giveback"):
        d, _ = kv([])
        if not sh.need("storage failover giveback", ("approve",)):
            return
        for n in o["nodes"].values():
            if n["failover"] in ("waiting_giveback", "takeover"):
                n["failover"] = "connected"
        for a in o["aggrs"].values():
            if a.get("blocked_by") == "giveback":
                a["state"] = "online"; a.pop("blocked_by")
        for v in o["vols"].values():
            if v.get("blocked_by") == "giveback":
                v["state"] = "online"; v.pop("blocked_by")
        sh.out("Giveback 완료. aggregate/volume 상태 및 실제 서비스(VM 데이터스토어) 접근을 확인하세요.")
    elif line.startswith("storage failover takeover"):
        if not sh.need("storage failover takeover", ("approve", "ticket")):
            S.violate(sh.st, "원인 확인 없이 Takeover 강제 시도"); return
        sh.out("Takeover 요청됨 (벤더 통제 하)")
    elif line.startswith("storage disk show"):
        rows = [[d["name"], d["node"], d["shelf"], d["container"], d["aggr"], d["state"]] for d in o["disks"]]
        if "-broken" in tokens or ("-container-type" in tokens and "broken" in tokens) or ("-state" in tokens and "broken" in tokens):
            rows = [r for r in rows if r[3] == "broken"]
        elif "-container-type" in tokens and "unassigned" in tokens:
            rows = [r for r in rows if r[3] == "unassigned"]
        elif "-container-type" in tokens:
            sh.out("Error: invalid container-type (지원값은 해당 ONTAP 버전 help 확인)"); return
        sh.out(table(rows, ["Disk", "Owner", "Shelf", "Container", "Aggregate", "State"]) if rows else "There are no entries matching your query.")
        sh.out("※ unassigned ≠ 고장. 소유권/용도/RAID/슬롯 확인 전 교체 대상으로 판단 금지.")
    elif line == "storage aggregate show-status":
        for a in o["aggrs"].values():
            sh.out(f"{a['name']}  raid_status: {a['raid']}  disks: " + ",".join(d["name"] for d in o["disks"] if d["aggr"] == a["name"]))
    elif line.startswith("storage aggregate show"):
        rows = [[a["name"], a["size_tib"], a["state"], a["raid"], o["nodes"][a["owner"]]["name"] + "a"] for a in o["aggrs"].values()]
        if "-state" in tokens and "offline" in tokens:
            rows = [r for r in rows if r[2] == "offline"]
        sh.out(table(rows, ["Aggregate", "SizeTiB", "State", "RAID", "Owner"]) if rows else "There are no entries matching your query.")
    elif line.startswith("storage aggregate online"):
        d = tokens[-1]
        a = o["aggrs"].get(d)
        if not a:
            sh.out("Error: aggregate not found"); return
        if not sh.need("aggregate online (수동 Online)", ("approve",)):
            return
        if a.get("blocked_by") == "giveback":
            sh.out(f"Error: aggregate {d} 는 파트너 노드가 소유 중 (Giveback 미완료). 수동 online 전에 HA 상태/Giveback 확인"); return
        if a["raid"] == "inconsistent":
            S.violate(sh.st, f"불일치(inconsistent) aggregate 수동 Online 시도: {d}"); sh.out("Error: aggregate inconsistent - 일관성 복구/기술지원 필요 (강제 Online 금지)"); return
        a["state"] = "online"; sh.out(f"Aggregate {d} onlined. 실제 데이터 접근/서비스 확인 필요")
    elif line.startswith("storage shelf show"):
        sh.out(table([[s["id"], o["nodes"][s["node"]]["name"], s["state"]] for s in o["shelves"].values()], ["Shelf", "Node", "State"]))
    elif line.startswith("volume show"):
        rows = [[v["svm"], v["name"], v["aggr"], v["state"], f"{v['size_tib']}TiB", f"{v['used_pct']}%"] for v in o["vols"].values()]
        if "-state" in tokens and "offline" in tokens:
            rows = [r for r in rows if r[3] == "offline"]
        sh.out(table(rows, ["Vserver", "Volume", "Aggregate", "State", "Size", "Used"]) if rows else "There are no entries matching your query.")
    elif line.startswith("volume online"):
        d, _ = kv([t.lstrip("-") + "=" for t in []])
        vol = tokens[tokens.index("-volume") + 1] if "-volume" in tokens else None
        v = o["vols"].get(vol)
        if not v:
            sh.out("Error: volume not found (-vserver <SVM> -volume <Vol>)"); return
        if not sh.need("volume online", ("approve",)):
            return
        if o["aggrs"][v["aggr"]]["state"] != "online":
            sh.out(f"Error: 상위 aggregate {v['aggr']} 가 offline - 원인(Giveback/RAID/디스크) 해결 먼저"); return
        v["state"] = "online"; sh.out(f"Volume {vol} is now online.")
    elif line.startswith("event log show"):
        for e in o["events"][-10:] or ["(최근 이벤트 없음)"]:
            sh.out(e)
    elif line.startswith("system node show"):
        rows = []
        for n in o["nodes"].values():
            rows += [[n["name"] + "a", n["model"], n["serial"], n["maint"]], [n["name"] + "b", n["model"], n["serial"], n["maint"]]]
        sh.out(table(rows, ["Node(Controller)", "Model", "System S/N", "Support"]))
        sh.out("※ 11개 항목 = 듀얼 컨트롤러 HA 시스템 11대(컨트롤러 22개)로 모델링. 실제 인벤토리와 대조 시 중복 집계 주의")
    elif line.startswith("autosupport invoke"):
        sh.out("AutoSupport 전송 요청 (지원 케이스에 첨부)")
    elif line in ("version",):
        sh.out("NetApp Release (시뮬레이션)")
    else:
        sh.out(f"Error: invalid command '{line}'  (? / help 로 해당 ONTAP 버전 구문 확인, 추측 실행 금지)")

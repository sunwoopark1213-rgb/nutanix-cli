"""공통 유틸."""
import random


def table(rows, headers):
    cols = list(zip(*([headers] + [[str(x) for x in r] for r in rows])))
    w = [max(len(c) for c in col) for col in cols]
    fmt = "  ".join("{:<%d}" % x for x in w)
    lines = [fmt.format(*headers), "  ".join("-" * x for x in w)]
    lines += [fmt.format(*[str(x) for x in r]) for r in rows]
    return "\n".join(lines)


def kv(args):
    """key=value 는 dict, 나머지는 positional."""
    d, pos = {}, []
    for a in args:
        if "=" in a and not a.startswith("-"):
            k, v = a.split("=", 1)
            d[k] = v
        else:
            pos.append(a)
    return d, pos


def flags(args):
    """--key value 형태 파싱. 반환 (dict, positional)."""
    d, pos, i = {}, [], 0
    while i < len(args):
        a = args[i]
        if a.startswith("--"):
            if "=" in a:
                k, v = a[2:].split("=", 1)
                d[k] = v
            elif i + 1 < len(args) and not args[i + 1].startswith("--"):
                d[a[2:]] = args[i + 1]
                i += 1
            else:
                d[a[2:]] = True
        else:
            pos.append(a)
        i += 1
    return d, pos


def find_node(st, key):
    for n in st["nodes"].values():
        if key in (n["id"], n["name"], n["name"] + "-CVM", n["name"] + "-AHV", n["xcc_ip"], n["ahv_ip"],
                   n["cvm_ip"], n["uuid"]):
            return n
    return None


def rtt(ip, base=0.4):
    r = random.Random(ip)
    return round(base + r.random() * 0.3, 2)

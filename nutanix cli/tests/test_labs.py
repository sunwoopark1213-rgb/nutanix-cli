"""모든 Lab 의 모범풀이(lab solve)가 PASS 하는지 검증:  python -m tests.test_labs"""
import contextlib
import io
import os
import sys
import tempfile

os.environ["NXLAB_STATE"] = os.path.join(tempfile.gettempdir(), "nxlab_test_state.json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from nxlab.shell import Shell  # noqa: E402
from nxlab import state as S  # noqa: E402
from nxlab.lab import LABS  # noqa: E402


def run_lab(n):
    sh = Shell(S.new_state(), autosave=False)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        sh.execute(f"lab start {n}")
        sh.execute("lab solve")
    return LABS[n]["check"](sh.st), buf.getvalue()


def test_all():
    bad = []
    for n in LABS:
        res, log = run_lab(n)
        ok = all(o for o, _ in res)
        print(f"Lab {n:2d} {'PASS' if ok else 'FAIL'}  {LABS[n]['title'][:55]}")
        if not ok:
            bad.append((n, [m for o, m in res if not o]))
    assert not bad, bad


if __name__ == "__main__":
    test_all()

"""Malformed clan-family RPC arguments: server/clan.py, den.py, hunt.py, wish.py.

This intentionally reports findings and exits nonzero; it does not change server code.
"""
import copy
import inspect
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_clan  # noqa: E402
import gate  # noqa: E402
import clan
import den
import hunt
import wish

VALUES = (None, True, -1, 10 ** 12, "x", [], {}, [None], {"a": 1})
MODULE_CLASSES = (clan.Handlers, den.Handlers, hunt.Handlers, wish.Handlers)


class ClanWrong(unittest.TestCase):
    def setUp(self):
        self.case = test_clan.Clans(methodName="test_create")
        self.case.setUp()
        self.first, self.second = self.case.two()
        self.proto = self.case.proto
        for who in (self.first, self.second):
            who.wish_answer = lambda name, code, *args, eid=None, who=who: who.entity_call(name, code, *args, eid=eid)

    def snapshot(self):
        state = self.first.clan.state()
        return {
            "first": copy.deepcopy(self.first.avatar),
            "second": copy.deepcopy(self.second.avatar),
            "members": copy.deepcopy(state["members"]) if state else None,
            "leader": clan.leader(state) if state else None,
            "bag": copy.deepcopy(state.get("bag", {})) if state else {},
            "hunt": copy.deepcopy(state.get("hunt", {})) if state else {},
            "wishes": copy.deepcopy(state.get("wishes", {})) if state else {},
            "den": copy.deepcopy(state.get("den", {})) if state else {},
        }

    def call(self, method, args):
        return method(self.first, self.first.avatar_id, *args)

    def test_malformed_handlers(self):
        findings = []
        names = []
        for cls in MODULE_CLASSES:
            names.extend(name for name in dir(cls) if name.startswith("cs_"))
        names = sorted(set(names))

        for name in names:
            method = getattr(gate.GateSession, name, None)
            if method is None:
                continue
            sig = inspect.signature(method)
            pos = [p for p in sig.parameters.values()
                   if p.name not in ("self", "eid") and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
            if not pos:
                before = self.snapshot()
                try:
                    self.call(method, ())
                    once = self.snapshot()
                    self.call(method, ())
                except Exception as problem:
                    findings.append((name, "right/no args", f"{type(problem).__name__}: {problem}"))
                    continue
                after = self.snapshot()
                if once != after:
                    findings.append((name, "right/no args", "second call changed state"))
                continue
            for value in VALUES:
                args = (value,) * len(pos) if pos else ()
                before = self.snapshot()
                try:
                    self.call(method, args)
                    self.call(method, args)
                except Exception as problem:
                    findings.append((name, repr(value), f"{type(problem).__name__}: {problem}"))
                    continue
                after = self.snapshot()
                if before != after:
                    findings.append((name, repr(value), "state changed"))

        if findings:
            for name, value, why in findings:
                print(f"FINDING {name} value={value}: {why}")
            self.fail(f"{len(findings)} malformed-message findings")


if __name__ == "__main__":
    unittest.main()

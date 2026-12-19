"""A delayed opening and bounded, personal reports of the same morning's delay."""


def gate_news(person, day):
    reports = [
        r for r in person["memory"] if r["day"] == day and r["kind"] == "gate_report"
    ]
    if not reports:
        return None
    # Only one workplace gate can be configured. Never trace an unnamed relay
    # through the world journal or count it as independent corroboration.
    named = [r["origin"] for r in reports if r["origin"] is not None]
    return {
        "site": reports[0]["site"],
        "reports": len(reports),
        "named_origins": sorted(set(named)),
        "repeated": len(named) - len(set(named)),
        "unattributed": len(reports) - len(named),
    }


class Access:
    def share_gate_news(self, actor, listener):
        return True

    def wait_outside(self, actor, destination):
        self.delayed[actor] = self.gate.opens - self.minute
        receipt = self.observe(actor, "gate_locked", actor, site=destination)
        self.record(
            "gate_locked",
            actor,
            changes={actor: {"activity": "waiting"}},
            seen={actor: receipt},
        )
        self.schedule(self.gate.opens, 1, actor, self.arrive, destination)

    def hear_about_gate(self, listener):
        if not self.on_duty(listener):
            return
        site = self.residents[listener]["place"]
        heard = 0
        for actor in sorted(self.shifts):
            speaker = self.residents[actor]
            if (
                self.shifts[actor].start >= self.shifts[listener].start
                or not self.same_area(actor, listener)
                or not self.on_duty(actor)
            ):
                continue
            tie = speaker["ties"].get(listener)
            if not tie or tie["trust"] <= tie["friction"]:
                continue
            # At most one retelling, and only from an earlier personal receipt.
            evidence = next(
                (
                    r
                    for r in speaker["memory"]
                    if r["day"] == self.day
                    and r["minute"] < self.minute
                    and r.get("site") == site
                    and (
                        r["kind"] == "gate_locked"
                        or (r["kind"] == "gate_report" and r["firsthand"])
                    )
                ),
                None,
            )
            if evidence is None or not self.share_gate_news(actor, listener):
                continue
            direct = evidence["kind"] == "gate_locked"
            origin = (
                actor
                if direct
                else (evidence["source"] if self.gate.relay == "named" else None)
            )
            details = {
                "site": site,
                "firsthand": direct,
                "origin": origin,
                **self.address(actor, listener),
            }
            self.record(
                "gate_report",
                actor,
                target=listener,
                basis="witness" if direct else "retelling",
                seen={
                    actor: self.observe(
                        actor,
                        "gate_shared",
                        actor,
                        "quiet",
                        target=listener,
                        based_on=evidence["number"],
                        **details,
                    ),
                    listener: self.observe(
                        listener, "gate_report", actor, "quiet", **details
                    ),
                },
            )
            heard += 1
            if heard == 3:
                break

"""Communication, beliefs and promises in a creator preview.

Private exchanges use meanings. The engine does not reconstruct verbatim dialogue later.
"""


class Social:
    def address(self, actor, target, *, message=False):
        """Select one directional form. Never attach the other settings to a receipt."""
        person = self.residents[actor]
        default = person["ties"][target]
        terms = {"self_term": default["own"], "address_term": default["other"]}
        if self.engine not in ("life_v3", "life_v4"):
            return terms
        forms = self.forms.get((actor, target))
        if not forms:
            return terms
        if message:
            context = "message"
        else:
            site = person["place"]
            if not site or not self.same_area(actor, target):
                raise ValueError("out_of_range")
            # Each place has a shared room. Outdoors and sleeping residents
            # cannot count as visible company in this setting.
            if any(
                i not in (actor, target)
                and self.same_area(actor, i)
                and r["activity"] != "sleep"
                for i, r in self.residents.items()
            ):
                context = "company"
            elif site == self.people[actor].home:
                context = "home"
            else:
                return terms
        if form := forms.get(context):
            return {"self_term": form.own, "address_term": form.other, "usage": context}
        return terms

    def send(self, actor, target, intent):
        if target not in self.residents[actor]["ties"]:
            raise ValueError("missing_address")
        details = {}
        if intent == "loan_report":
            details = {
                "amount": self.package.report.amount,
                "status": "reported",
                "about_day": 0,
            }
        elif intent == "cover_request":
            details = {"reason": self.exchange.reason, "due": self.exchange.day}
        elif intent in ("accept_cover", "decline_cover"):
            details = {"due": self.exchange.day}
        receipt = self.observe(
            actor,
            intent,
            actor,
            "sent",
            target=target,
            **self.address(actor, target, message=True),
            **details,
        )
        world = {}
        changes = {}
        if intent == "loan_report":
            world["report"] = receipt
        elif intent == "accept_cover":
            changes[actor] = {"commitment": {"status": "offered", "source": receipt}}
            world["exchange"] = "offered"
        elif intent == "decline_cover":
            world["exchange"] = "declined"
        self.record(
            "send",
            actor,
            target=target,
            basis=intent,
            seen={actor: receipt},
            changes=changes,
            world=world,
        )
        self.schedule(self.minute + 1, 2, target, self.deliver, actor, intent)

    def deliver(self, actor, sender, intent):
        # The device can hold an unopened message. The notification has no preview.
        if self.residents[actor]["message"]:
            raise ValueError("occupied_inbox")
        self.record(
            "deliver", sender, target=actor, changes={actor: {"message": intent}}
        )
        self.record(
            "alert", actor, seen={actor: self.observe(actor, "alert", "phone", "sound")}
        )
        self.schedule(self.minute + 4, 2, actor, self.read, sender, intent)

    def read(self, actor, sender, intent):
        r = self.residents[actor]
        if r["message"] != intent:
            raise ValueError("stale_message")
        if r["activity"] in ("walk", "sleep", "appointment"):
            self.schedule(self.minute + 5, 2, actor, self.read, sender, intent)
            return
        if not self.open_message(actor, sender, intent):
            return
        source = next(
            e["seen"][sender]
            for e in reversed(self.events)
            if e["kind"] == "send"
            and e["actor"] == sender
            and e["target"] == actor
            and e["basis"] == intent
        )
        receipt = {
            **source,
            **self.observe(actor, intent, sender, "read"),
            "sent": source["minute"],
        }
        self.record(
            "read",
            actor,
            target=sender,
            basis=intent,
            changes={actor: {"message": None}},
            seen={actor: receipt},
        )
        if intent == "cover_request":
            self.decide_cover(actor, sender)
        elif intent == "accept_cover" and self.submit_cover(actor, sender):
            self.schedule(self.minute + 2, 3, self.exchange.manager, self.review)

    def open_message(self, actor, sender, intent):
        return True

    def free_for_cover(self, actor):
        return (self.weekday + 1) % 7 == self.people[actor].day_off

    def decide_cover(self, actor, sender):
        r = self.residents[actor]
        available = (
            self.free_for_cover(actor)
            and r["energy"] >= 45
            and r["ties"][sender]["friction"] < 20
        )
        choice = "accept_cover" if available else "decline_cover"
        self.queue_reply(actor, sender, choice, "free" if available else "conflict")

    def queue_reply(self, actor, sender, choice, basis):
        self.record(
            choice,
            actor,
            target=sender,
            basis=basis,
            options=["accept_cover", "decline_cover"],
        )
        self.schedule(self.minute + 1, 2, actor, self.send, sender, choice)

    def confirm_cover(self, manager):
        return True

    def submit_cover(self, worker, cover):
        return True

    def review(self, manager):
        x = self.exchange
        # The submission transmits names and the proposed shift, never the private reason.
        eligible = (
            self.on_duty(manager)
            and self.people[manager].manager
            and self.people[x.cover].day_off == (self.weekday + 1) % 7
            and self.state["exchange"] == "offered"
            and self.state["slot"] is None
        )
        approved = eligible and self.confirm_cover(manager)
        result = "confirmed" if approved else "unconfirmed"
        seen = {}
        for i in (x.worker, x.cover):
            seen[i] = self.observe(
                i, result, "roster", "notice", worker=x.worker, cover=x.cover, due=x.day
            )
        if self.on_duty(manager):
            seen[manager] = self.observe(
                manager,
                result,
                "roster",
                "review",
                worker=x.worker,
                cover=x.cover,
                due=x.day,
            )
        self.record(
            result,
            manager if eligible else None,
            target=x.cover,
            basis="eligible"
            if approved
            else "participant"
            if eligible
            else "unavailable",
            seen=seen,
            world={"exchange": result},
            changes={
                x.cover: {"commitment": {"status": result, "source": seen[x.cover]}}
            },
        )
        if not approved:
            return
        site = self.people[x.worker].work
        if self.package.audience(site) != "closed":
            self.record(
                "posted",
                manager,
                world={
                    "board": {
                        "site": site,
                        "worker": x.worker,
                        "cover": x.cover,
                        "due": x.day,
                    }
                },
            )
            for p in self.people.values():
                if p.work == site and self.on_duty(p.id):
                    self.schedule(self.minute + 3, 3, p.id, self.read_board)

    def read_board(self, actor):
        p = self.people[actor]
        x = self.exchange
        audience = self.package.audience(p.work)
        if (
            audience == "closed"
            or (audience == "managers" and not p.manager)
            or p.work != self.people[x.worker].work
            or not self.on_duty(actor)
        ):
            return
        board = self.state["board"]
        value = board["cover"] if board else x.worker
        old = self.residents[actor]["belief"]
        if old and old["value"] == value:
            return
        receipt = self.observe(
            actor, "roster", "roster", "board", worker=x.worker, value=value, due=x.day
        )
        belief = {
            "value": value,
            "source": receipt,
            "previous": old["source"] if old else None,
        }
        self.record(
            "corrected" if old else "roster",
            actor,
            target=value,
            basis=audience,
            seen={actor: receipt},
            changes={actor: {"belief": belief}},
        )

    def start_cover(self, actor):
        x = self.exchange
        if (
            self.state["slot"] is not None
            or not self.on_duty(actor)
            or self.on_duty(x.worker)
        ):
            raise ValueError("occupied_shift")
        receipt = self.observe(
            actor, "cover_started", actor, target=x.worker, due=x.day
        )
        self.record(
            "cover_started",
            actor,
            target=x.worker,
            basis="confirmed",
            world={"slot": actor},
            seen={actor: receipt},
            changes={actor: {"commitment": {"status": "working", "source": receipt}}},
        )

    def thank(self, manager, actor):
        if actor not in self.residents[manager]["ties"]:
            return
        bond = self.residents[manager]["ties"][actor]
        # This is evidence of attendance. Discretion is private, with no trust reward.
        seen = self.observe(manager, "present", actor, "sight")
        ties = self.change_tie(manager, actor, seen, trust=2)
        self.record(
            "thanks",
            manager,
            target=actor,
            basis="attendance",
            changes={manager: {"ties": ties}},
            seen={
                manager: seen,
                actor: self.observe(
                    actor,
                    "thanks",
                    manager,
                    "speech",
                    self_term=bond["own"],
                    address_term=bond["other"],
                ),
            },
        )

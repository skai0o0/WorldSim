"""Private shift decisions. Only a read exposes a message to its recipient."""

SHIFT_OPTIONS = {
    "inbox": ("open", "later", "unread"),
    "cover_reply": ("accept_cover", "decline_cover", "no_reply"),
    "cover_busy": ("decline_cover", "no_reply"),
    "request": ("send_request", "skip_request"),
    "submission": ("submit", "withhold"),
    "review": ("confirm", "deny"),
}
SHIFT_ACTIONS = {
    "open": "Tôi đọc tin nhắn.",
    "later": "Nhắc tôi sau 5 phút.",
    "unread": "Tôi để nguyên tin chưa đọc.",
    "accept_cover": "Tôi nhắn đồng ý làm thay.",
    "decline_cover": "Tôi nhắn từ chối làm thay.",
    "no_reply": "Tôi không trả lời tin nhắn.",
    "send_request": "Tôi nhắn nhờ đổi ca.",
    "skip_request": "Tôi không gửi lời nhờ đổi ca.",
    "submit": "Tôi gửi đề nghị đổi ca cho quản lý.",
    "withhold": "Tôi không gửi đề nghị cho quản lý.",
    "confirm": "Tôi duyệt đổi ca.",
    "deny": "Tôi không duyệt đổi ca.",
}
MESSAGES = {"cover_request", "accept_cover", "decline_cover"}


class ShiftDecisions:
    def open_message(self, actor, sender, intent):
        if not self.controls(actor) or intent not in MESSAGES:
            return True
        choice = self.ask("inbox")
        if choice == "later":
            self.schedule(self.minute + 5, 2, actor, self.read, sender, intent)
        return choice == "open"

    def decide_cover(self, actor, sender):
        if not self.controls(actor):
            return super().decide_cover(actor, sender)
        kind = "cover_reply" if self.free_for_cover(actor) else "cover_busy"
        choice = self.ask(kind, sender, due=self.exchange.day)
        if choice != "no_reply":
            self.reply = (self.minute + 1, sender, choice)
            self.queue_reply(actor, sender, choice, "participant")

    def send(self, actor, target, intent):
        if self.controls(actor):
            if intent == "cover_request":
                answer = self.ask(
                    "request",
                    target,
                    reason=self.exchange.reason,
                    due=self.exchange.day,
                )
                if answer == "skip_request":
                    return
            elif intent in ("accept_cover", "decline_cover"):
                if self.reply != (self.minute, target, intent):
                    # The encounter began between an autonomous read and its queued send.
                    kind = "cover_reply" if self.free_for_cover(actor) else "cover_busy"
                    message = next(
                        e["seen"][actor]
                        for e in reversed(self.events)
                        if e["kind"] == "read"
                        and e["actor"] == actor
                        and e["basis"] == "cover_request"
                    )
                    intent = self.ask(
                        kind, target, due=message["due"], reason=message["reason"]
                    )
                    if intent == "no_reply":
                        return
                else:
                    # The participant instructed this exact send in the previous minute.
                    self.authorized.add(len(self.events) + 1)
        super().send(actor, target, intent)

    def submit_cover(self, worker, cover):
        if not self.controls(worker):
            return True
        return self.ask("submission", cover, due=self.exchange.day) == "submit"

    def confirm_cover(self, manager):
        if not self.controls(manager):
            return True
        x = self.exchange
        return self.ask("review", x.cover, worker=x.worker, due=x.day) == "confirm"


def observations(events, person):
    """Select a resident's own receipts before projecting the relevant fields."""
    for event in events:
        receipt = event["seen"].get(person)
        if not receipt:
            continue
        if receipt["kind"] in MESSAGES or receipt["kind"] in {
            "alert",
            "confirmed",
            "unconfirmed",
            "roster",
        }:
            yield receipt

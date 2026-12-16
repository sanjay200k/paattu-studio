"""Command line: python -m studio <command>

Commands:
  new-order       create order + folder (asks questions)
  lyrics ID       write lyrics draft + AI prompt for order ID
  generate ID     music prompt (manual) or call ACE-Step Space
  preview ID      make 20-sec watermarked preview from raw audio
  final ID        make final.mp3 (only after balance paid)
  pay ID AMOUNT   record a payment (advance or balance)
  status ID S     set status (new/advance_paid/producing/preview_sent/paid_full/delivered/cancelled)
  msg ID KIND     print WhatsApp message (advance/preview/delivered)
  prices          print price list message
  outreach        log one outreach touch (asks questions)
  today           daily numbers (night checklist)
  week            weekly review numbers
  list            list orders
  space-info      show ACE-Step Space API (for ace_space mode)
"""
import sys
from datetime import date, timedelta, datetime
from collections import Counter
from . import config, tracker, lyrics, generator, audio, messages


def ask(q, default="", choices=None):
    hint = f" [{'/'.join(choices)}]" if choices else ""
    d = f" ({default})" if default else ""
    while True:
        v = input(f"{q}{hint}{d}: ").strip() or default
        if not choices or v in choices:
            return v
        print("  pick one of:", ", ".join(choices))


def order_dir(order):
    safe = "".join(c if c.isalnum() else "_" for c in order["recipient"])[:20]
    return config.ORDERS_DIR / f"{order['order_id']}_{safe}_{order['occasion']}"


def cmd_new_order():
    f = dict(
        customer=ask("Customer name"),
        whatsapp=ask("WhatsApp number"),
        segment=ask("Segment", "personal", ["personal", "creator", "planner", "business"]),
        source=ask("Source", "whatsapp", ["whatsapp", "instagram", "referral", "planner", "youtube", "other"]),
        friend_or_stranger=ask("Friend/family or stranger", "stranger", ["friend", "stranger"]),
        package=ask("Package", "standard", list(config.PACKAGES)),
        recipient=ask("Recipient name (or channel name)"),
        pronunciation=ask("How to pronounce / nickname", ""),
        occasion=ask("Occasion", "birthday", ["birthday", "anniversary", "love", "proposal", "family", "parents", "creator"]),
        occasion_date=ask("Occasion date (YYYY-MM-DD)", ""),
        relationship=ask("Relationship to buyer", ""),
        memories=ask("3 memories, separated by |", ""),
        mood=ask("Mood", "happy", ["happy", "emotional", "romantic", "fun", "kuthu"]),
        deadline=ask("Deadline (YYYY-MM-DD)", ""),
    )
    o = tracker.add_order(**f)
    d = order_dir(o)
    d.mkdir(parents=True, exist_ok=True)
    print(f"\nOrder {o['order_id']} created. Price ₹{o['price']}. Folder: {d}")
    print("\nSend this:\n" + messages.advance_request(o))


def cmd_lyrics(oid):
    o = tracker.get_order(oid)
    d = order_dir(o); d.mkdir(parents=True, exist_ok=True)
    (d / "lyrics_draft.txt").write_text(lyrics.draft(o), encoding="utf-8")
    (d / "ai_prompt.txt").write_text(lyrics.ai_prompt(o), encoding="utf-8")
    print(f"Wrote {d/'lyrics_draft.txt'} and {d/'ai_prompt.txt'}")
    print("Next: paste ai_prompt.txt into a free chatbot, fix the Tamil, save as lyrics.txt")


def cmd_generate(oid):
    o = tracker.get_order(oid)
    d = order_dir(o)
    lf = d / "lyrics.txt"
    if not lf.exists():
        lf = d / "lyrics_draft.txt"
        print("lyrics.txt not found, using lyrics_draft.txt")
    if not o.get("start"):
        tracker.update_order(oid, start=tracker.now(), status="producing")
    generator.generate(o, lf.read_text(encoding="utf-8"), lyrics.music_prompt(o), d)


def cmd_preview(oid):
    o = tracker.get_order(oid)
    out = audio.make_preview(order_dir(o))
    tracker.update_order(oid, status="preview_sent")
    print(f"Preview: {out}\n\nSend this:\n" + messages.preview_sent(tracker.get_order(oid)))


def cmd_final(oid):
    o = tracker.get_order(oid)
    paid = int(o["advance_paid"] or 0) + int(o["balance_paid"] or 0)
    if paid < int(o["price"]):
        raise SystemExit(f"Not fully paid (₹{paid} of ₹{o['price']}). Collect balance first.")
    out = audio.make_final(order_dir(o), f"{o['recipient']} - {o['occasion']}")
    end = tracker.now()
    mins = ""
    if o.get("start"):
        fmt = "%Y-%m-%d %H:%M"
        mins = int((datetime.strptime(end, fmt) - datetime.strptime(o["start"], fmt)).total_seconds() // 60)
    tracker.update_order(oid, end=end, minutes=mins, status="delivered", delivered=date.today().isoformat())
    print(f"Final: {out}")
    if config.PACKAGES[o["package"]]["video"]:
        print("Reminder: make lyric video in CapCut/Canva from final.mp3")
    print("\nSend this with Drive link:\n" + messages.delivered(o))


def cmd_pay(oid, amount):
    o = tracker.get_order(oid)
    amount = int(amount)
    adv = int(o["advance_paid"] or 0)
    if adv == 0:
        tracker.update_order(oid, advance_paid=amount, status="advance_paid")
    else:
        tracker.update_order(oid, balance_paid=int(o["balance_paid"] or 0) + amount)
    o = tracker.get_order(oid)
    total = int(o["advance_paid"] or 0) + int(o["balance_paid"] or 0)
    if total >= int(o["price"]) and o["status"] not in ("delivered",):
        tracker.update_order(oid, status="paid_full")
    print(f"Recorded ₹{amount}. Paid ₹{total} of ₹{o['price']}.")


def collected(rows, friends=False):
    s = 0
    for r in rows:
        if r["status"] == "cancelled":
            continue
        if (r["friend_or_stranger"] == "friend") != friends:
            continue
        s += int(r["advance_paid"] or 0) + int(r["balance_paid"] or 0)
    return s


def cmd_today(day=None):
    day = day or date.today().isoformat()
    out = [r for r in tracker.load_outreach() if r["date"] == day]
    st = Counter(r["stage"] for r in out)
    ch = Counter(r["channel"] for r in out if r["stage"] == "sent")
    orders = tracker.load_orders()
    total = collected(orders)
    print(f"=== {day} ===")
    print(f"Messages sent: {st['sent']}  (" + ", ".join(f"{k} {v}" for k, v in ch.items()) + ")")
    print(f"Replies: {st['replied']} | Interest: {st['interest']} | Samples: {st['sample']} | Paid: {st['paid']}")
    print(f"New orders today: {sum(1 for r in orders if r['created'] == day)}")
    print(f"Collected (strangers): ₹{total} / ₹{config.REVENUE_TARGET}")
    print(f"Friends/family collected (separate): ₹{collected(orders, friends=True)}")
    left = (date.fromisoformat(config.TARGET_DATE) - date.today()).days
    print(f"Days left to {config.TARGET_DATE}: {left}")
    if st["sent"] < 25:
        print(f"WARNING: only {st['sent']} messages sent. Target 30 (25 personal + 5 creator).")


def cmd_week():
    start = date.today() - timedelta(days=6)
    out = [r for r in tracker.load_outreach() if r["date"] >= start.isoformat()]
    by_ch = {}
    for r in out:
        by_ch.setdefault(r["channel"], Counter())[r["stage"]] += 1
    print(f"=== Week {start} to {date.today()} ===")
    print(f"{'channel':<12}{'sent':>6}{'reply':>7}{'int':>5}{'sample':>8}{'paid':>6}")
    for ch, c in sorted(by_ch.items(), key=lambda x: -x[1]["paid"]):
        print(f"{ch:<12}{c['sent']:>6}{c['replied']:>7}{c['interest']:>5}{c['sample']:>8}{c['paid']:>6}")
    orders = [r for r in tracker.load_orders() if r["created"] >= start.isoformat()]
    mins = [int(r["minutes"]) for r in orders if r.get("minutes")]
    print(f"Orders this week: {len(orders)} | Avg minutes/order: {sum(mins)//len(mins) if mins else '-'}")
    print("Rule: double the channel with most PAID, stop channels with 0 paid after 2 weeks.")


def cmd_outreach():
    tracker.log_outreach(
        channel=ask("Channel", "whatsapp", ["whatsapp", "instagram", "planner", "youtube", "other"]),
        segment=ask("Segment", "personal", ["personal", "creator", "planner", "business"]),
        name=ask("Name", ""), handle=ask("Handle/number", ""),
        stage=ask("Stage", "sent", tracker.STAGES), note=ask("Note", ""))
    print("Logged.")


def cmd_list():
    for r in tracker.load_orders():
        paid = int(r["advance_paid"] or 0) + int(r["balance_paid"] or 0)
        print(f"{r['order_id']}  {r['status']:<13} {r['package']:<9} ₹{paid}/{r['price']:<5} {r['recipient']} ({r['occasion']})")


def main(argv):
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__); return
    c, a = argv[0], argv[1:]
    table = {
        "new-order": lambda: cmd_new_order(),
        "lyrics": lambda: cmd_lyrics(a[0]),
        "generate": lambda: cmd_generate(a[0]),
        "preview": lambda: cmd_preview(a[0]),
        "final": lambda: cmd_final(a[0]),
        "pay": lambda: cmd_pay(a[0], a[1]),
        "status": lambda: (tracker.update_order(a[0], status=a[1]), print("ok")),
        "msg": lambda: print({"advance": messages.advance_request, "preview": messages.preview_sent,
                              "delivered": messages.delivered}[a[1]](tracker.get_order(a[0]))),
        "prices": lambda: print(messages.price_list(tracker.price_for("standard"))),
        "outreach": lambda: cmd_outreach(),
        "today": lambda: cmd_today(a[0] if a else None),
        "week": lambda: cmd_week(),
        "list": lambda: cmd_list(),
        "space-info": lambda: generator.space_info(),
    }
    if c not in table:
        print(f"Unknown command: {c}\n"); print(__doc__); return
    try:
        table[c]()
    except IndexError:
        print("Missing argument. See: python -m studio help")


if __name__ == "__main__":
    main(sys.argv[1:])

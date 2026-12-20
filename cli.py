"""Interactive CLI. Run: python main.py"""
import sys
from datetime import datetime, timedelta

from . import storage, pulse
from .models import EntryStatus, DeadlineHealth, today_key


def banner() -> None:
    print("\n🌀 MindLoop —", datetime.now().strftime("%a %d %b, %H:%M"))


def show_timeline() -> None:
    entries = storage.get_entries()
    icons = {EntryStatus.PENDING.value: "⬜",
             EntryStatus.WIP.value: "🔄",
             EntryStatus.DONE.value: "✅"}
    print("\n⏱️  Timeline:")
    if not entries:
        print("   (empty — add one with 'a')")
    for i, e in enumerate(entries, 1):
        print(f"   {i:>2}. {icons[e.status]} {e.title}")


def cycle_entry() -> None:
    entries = storage.get_entries()
    if not entries:
        print("No entries yet.")
        return
    show_timeline()
    idx = input("Cycle which entry? [#] ").strip()
    if idx.isdigit() and 1 <= int(idx) <= len(entries):
        e = entries[int(idx) - 1]
        e.cycle()
        storage.update_entry(e)
        print("   →", e.status)


def add_entry_flow() -> None:
    title = input("Entry title: ").strip()
    if title:
        storage.add_entry(title)
        print("Added ✓")


def show_plan() -> None:
    plan = storage.get_plan()
    print(f"\n📋 Today's plan ({today_key()}):")
    if not plan.items:
        print("   (empty — add items with 'p')")
    for i, item in enumerate(plan.items, 1):
        mark = "✅" if item.done else "⬜"
        tag = " (carried over)" if item.carried else ""
        print(f"   {i:>2}. {mark} {item.text}{tag}")


def plan_flow() -> None:
    leftovers = storage.yesterday_leftovers()
    if leftovers:
        print("\n🌙 Leftovers from yesterday:")
        for i, item in enumerate(leftovers, 1):
            print(f"   {i}. {item.text}")
        ans = input("Carry all over? [y/N] ").strip().lower()
        if ans == "y":
            plan = storage.get_plan()
            plan.items.extend(
                storage.models_plan_item(text=item.text, carried=True)
                for item in leftovers)
            storage.save_plan(plan)
    plan = storage.get_plan()
    while True:
        t = input("  + plan item (blank to finish): ").strip()
        if not t:
            break
        plan.items.append(storage.models_plan_item(text=t))
    storage.save_plan(plan)
    print("Plan saved ✓")


def toggle_plan_item() -> None:
    plan = storage.get_plan()
    show_plan()
    idx = input("Toggle which item? [#] ").strip()
    if idx.isdigit() and 1 <= int(idx) <= len(plan.items):
        item = plan.items[int(idx) - 1]
        item.done = not item.done
        storage.save_plan(plan)


def show_deadlines() -> None:
    deadlines = storage.get_deadlines()
    print("\n🎯 Deadlines:")
    if not deadlines:
        print("   (none — add with 'd')")
    for d in deadlines:
        print(f"   {d.health().value} {d.title}: {d.done_count}/{d.target_count} done, "
              f"due {d.due_date}, {d.days_left()} days left")


def deadline_flow() -> None:
    title = input("Deadline title: ").strip()
    due = input("Due date (YYYY-MM-DD): ").strip()
    target = input("Target count: ").strip()
    try:
        storage.add_deadline(title, due, int(target))
        print("Added ✓")
    except (ValueError, Exception) as ex:
        print("Invalid input:", ex)


def bump_deadline() -> None:
    deadlines = storage.get_deadlines()
    show_deadlines()
    idx = input("Add progress to which? [#] ").strip()
    if idx.isdigit() and 1 <= int(idx) <= len(deadlines):
        d = deadlines[int(idx) - 1]
        d.done_count += 1
        storage.save_deadline(d)
        print(f"   → {d.done_count}/{d.target_count}")


def show_chains() -> None:
    chains = storage.get_chains()
    print("\n🔗 Chained tasks:")
    if not chains:
        print("   (none — add with 'c')")
    for c in chains:
        cur = c.current_step()
        state = f"next: {cur.title}" if cur else "complete ✅"
        done = sum(1 for s in c.steps if s.done)
        print(f"   {c.title} ({done}/{len(c.steps)}) — {state}")


def chain_flow() -> None:
    title = input("Chain title: ").strip()
    steps = []
    while True:
        s = input("  + step (blank to finish): ").strip()
        if not s:
            break
        steps.append(s)
    if title and steps:
        storage.add_chain(title, steps)
        print("Added ✓")


def advance_chain() -> None:
    chains = storage.get_chains()
    show_chains()
    idx = input("Advance which chain? [#] ").strip()
    if idx.isdigit() and 1 <= int(idx) <= len(chains):
        c = chains[int(idx) - 1]
        cur = c.current_step()
        if cur:
            cur.done = True
            storage.save_chain(c)
            nxt = c.current_step()
            print("   ✓ done. Next:", nxt.title if nxt else "ALL DONE ✅")


def pulse_flow(auto: bool = False) -> None:
    s = storage.get_settings()
    if not auto and not s.get("pulse_enabled"):
        print("Pulse is disabled in settings.")
        return
    last = s.get("last_pulse_sent_at")
    if auto and not pulse.should_fire(s, last):
        return
    window = (datetime.fromisoformat(last) if last
              else datetime.now() - timedelta(hours=s["pulse_interval_hours"]))
    report = pulse.compose(window, s["manager_name"])
    feedback = pulse.deliver(report, s)
    s["last_pulse_sent_at"] = datetime.now().isoformat(timespec="seconds")
    storage.save_settings(s)
    print("\n" + "=" * 50)
    print(report.composed_text)
    print("=" * 50)
    print("📡", feedback)


def settings_flow() -> None:
    s = storage.get_settings()
    print(f"\n⚙️  Settings — manager: '{s['manager_name'] or '—'}', "
          f"channel: {s['manager_channel']}, every {s['pulse_interval_hours']}h "
          f"({s['workday_start_hour']}:00–{s['workday_end_hour']}:00)")
    name = input("Manager name [enter=keep]: ").strip()
    if name:
        s["manager_name"] = name
    channel = input("Channel (copy/email/whatsapp/telegram) [enter=keep]: ").strip()
    if channel in ("copy", "email", "whatsapp", "telegram"):
        s["manager_channel"] = channel
    contact = input("Contact (email or phone) [enter=keep]: ").strip()
    if contact:
        s["manager_contact"] = contact
    storage.save_settings(s)
    print("Saved ✓")


MENU = """
  [a] add entry      [t] cycle timeline entry
  [p] plan day       [o] toggle plan item
  [d] add deadline   [b] bump deadline progress
  [c] add chain      [x] advance chain
  [u] send pulse now [s] settings
  [e] export backup  [q] quit
"""


def run() -> None:
    banner()
    s = storage.get_settings()
    if pulse.should_fire(s, s.get("last_pulse_sent_at")):
        pulse_flow(auto=True)
    while True:
        print(MENU)
        choice = input("> ").strip().lower()
        actions = {
            "a": add_entry_flow, "t": cycle_entry,
            "p": plan_flow, "o": toggle_plan_item,
            "d": deadline_flow, "b": bump_deadline,
            "c": chain_flow, "x": advance_chain,
            "u": pulse_flow, "s": settings_flow,
        }
        if choice == "q":
            print("Bye 👋")
            sys.exit(0)
        elif choice == "e":
            path = f"mindloop_backup_{today_key()}.json"
            storage.export_all(path)
            print(f"Exported → {path}")
        elif choice in actions:
            actions[choice]()
        else:
            print("Unknown option.")

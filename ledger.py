#!/usr/bin/env python3
import argparse
import json
import sys
import uuid
from collections import defaultdict
from datetime import datetime, date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

DATE_FMT = "%Y-%m-%d"
LEDGER_VERSION = 1


def print_error(message):
    print(f"Error: {message}", file=sys.stderr)


def parse_date(value):
    try:
        return datetime.strptime(value, DATE_FMT).date()
    except ValueError as exc:
        raise ValueError(f"Invalid date '{value}', expected YYYY-MM-DD") from exc


def format_date(value):
    return value.strftime(DATE_FMT)


def parse_amount(value):
    try:
        amount = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid amount '{value}'") from exc
    if amount <= 0:
        raise ValueError("Amount must be > 0")
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def format_amount(value):
    return f"{value:.2f}"


def load_ledger(path):
    if not path.exists():
        return {"version": LEDGER_VERSION, "entries": []}
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in ledger file: {exc}") from exc
    if not isinstance(data, dict) or "entries" not in data:
        raise ValueError("Ledger file has unexpected format")
    if not isinstance(data["entries"], list):
        raise ValueError("Ledger entries must be a list")
    data.setdefault("version", LEDGER_VERSION)
    return data


def save_ledger(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=True, indent=2)


def build_entry(entry_type, amount, category, entry_date, note):
    return {
        "id": str(uuid.uuid4()),
        "type": entry_type,
        "amount": format_amount(amount),
        "category": category,
        "date": format_date(entry_date),
        "note": note,
        "created_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
    }


def filter_entries(entries, type_filter=None, category=None, start=None, end=None):
    result = []
    for entry in entries:
        if type_filter and entry.get("type") != type_filter:
            continue
        if category and entry.get("category") != category:
            continue
        try:
            entry_date = parse_date(entry.get("date", ""))
        except ValueError:
            continue
        if start and entry_date < start:
            continue
        if end and entry_date > end:
            continue
        result.append(entry)
    return result


def compute_summary(entries):
    income = Decimal("0")
    expense = Decimal("0")
    for entry in entries:
        try:
            amount = Decimal(entry.get("amount", "0"))
        except InvalidOperation:
            continue
        if entry.get("type") == "income":
            income += amount
        elif entry.get("type") == "expense":
            expense += amount
    net = income - expense
    return income, expense, net


def group_totals(entries, group):
    totals = defaultdict(lambda: Decimal("0"))
    for entry in entries:
        try:
            amount = Decimal(entry.get("amount", "0"))
        except InvalidOperation:
            continue
        if group == "category":
            key = entry.get("category") or "uncategorized"
        else:
            key = (entry.get("date") or "")[:7]
            if len(key) != 7:
                key = "unknown"
        totals[key] += amount
    return totals


def render_chart(totals, width=40):
    if not totals:
        print("No data for chart.")
        return
    width = max(1, width)
    max_value = max(totals.values())
    if max_value <= 0:
        print("No positive values for chart.")
        return
    label_width = max(len(label) for label in totals)
    for label, value in sorted(totals.items()):
        ratio = value / max_value
        bar_len = int(ratio * width)
        bar = "#" * bar_len
        print(f"{label:>{label_width}} | {bar} {format_amount(value)}")


def cmd_init(path, force=False):
    if path.exists() and not force:
        raise ValueError(f"Ledger file already exists: {path}")
    save_ledger(path, {"version": LEDGER_VERSION, "entries": []})
    print(f"Initialized ledger at {path}")


def cmd_add(path, args):
    entry_date = parse_date(args.date) if args.date else date.today()
    amount = parse_amount(args.amount)
    entry = build_entry(
        entry_type=args.type,
        amount=amount,
        category=args.category,
        entry_date=entry_date,
        note=args.note or "",
    )
    data = load_ledger(path)
    data["entries"].append(entry)
    save_ledger(path, data)
    print("Entry added.")


def cmd_list(path, args):
    data = load_ledger(path)
    start = parse_date(args.start) if args.start else None
    end = parse_date(args.end) if args.end else None
    entries = filter_entries(
        data["entries"],
        type_filter=args.type,
        category=args.category,
        start=start,
        end=end,
    )
    entries.sort(key=lambda item: (item.get("date", ""), item.get("created_at", "")))
    if args.limit is not None:
        entries = entries[: max(0, args.limit)]
    print(f"{'DATE':<10} {'TYPE':<7} {'CATEGORY':<14} {'AMOUNT':>10} NOTE")
    for entry in entries:
        amount = Decimal(entry.get("amount", "0"))
        print(
            f"{entry.get('date',''):<10} "
            f"{entry.get('type',''):<7} "
            f"{entry.get('category',''):<14} "
            f"{format_amount(amount):>10} "
            f"{entry.get('note','')}"
        )
    print(f"Total entries: {len(entries)}")


def cmd_stats(path, args):
    data = load_ledger(path)
    start = parse_date(args.start) if args.start else None
    end = parse_date(args.end) if args.end else None
    entries = filter_entries(
        data["entries"],
        type_filter=args.type,
        category=args.category,
        start=start,
        end=end,
    )
    income, expense, net = compute_summary(entries)
    print("Summary")
    print(f"Income : {format_amount(income)}")
    print(f"Expense: {format_amount(expense)}")
    print(f"Net    : {format_amount(net)}")
    print("")
    print(f"Chart by {args.group}")
    totals = group_totals(entries, args.group)
    render_chart(totals, width=args.width)


def add_filter_args(parser):
    parser.add_argument("--type", choices=["income", "expense"], help="Filter by type")
    parser.add_argument("--category", help="Filter by category")
    parser.add_argument("--start", help="Start date YYYY-MM-DD")
    parser.add_argument("--end", help="End date YYYY-MM-DD")


def build_parser():
    parser = argparse.ArgumentParser(description="Simple CLI ledger tool")
    parser.add_argument("--file", default="ledger.json", help="Ledger file path")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="Initialize ledger file")
    init_parser.add_argument("--force", action="store_true", help="Overwrite existing")

    add_parser = subparsers.add_parser("add", help="Add income or expense")
    add_parser.add_argument("--type", required=True, choices=["income", "expense"])
    add_parser.add_argument("--amount", required=True, help="Amount > 0")
    add_parser.add_argument("--category", required=True, help="Category name")
    add_parser.add_argument("--date", help="YYYY-MM-DD")
    add_parser.add_argument("--note", help="Optional note")

    list_parser = subparsers.add_parser("list", help="List entries")
    add_filter_args(list_parser)
    list_parser.add_argument("--limit", type=int, help="Limit number of entries")

    stats_parser = subparsers.add_parser("stats", help="Show summary and chart")
    add_filter_args(stats_parser)
    stats_parser.add_argument("--group", choices=["category", "month"], default="category")
    stats_parser.add_argument("--width", type=int, default=40, help="Chart width")

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    path = Path(args.file)
    try:
        if args.command == "init":
            cmd_init(path, force=args.force)
        elif args.command == "add":
            cmd_add(path, args)
        elif args.command == "list":
            cmd_list(path, args)
        elif args.command == "stats":
            cmd_stats(path, args)
        else:
            parser.print_help()
            return 2
    except ValueError as exc:
        print_error(exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

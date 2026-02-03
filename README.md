# audit-quiz

Simple CLI ledger tool for income and expenses.

## Quick start

Initialize a ledger file:

```
python ledger.py init --file ledger.json
```

Add entries:

```
python ledger.py add --type income --amount 1200 --category salary --date 2026-02-03 --note "bonus"
python ledger.py add --type expense --amount 35.5 --category food --date 2026-02-03
```

List entries:

```
python ledger.py list
python ledger.py list --type expense --start 2026-02-01 --end 2026-02-29
```

Stats and chart:

```
python ledger.py stats
python ledger.py stats --group month --type expense
```

## Data storage

Entries are stored in a JSON file (default: ledger.json) with amounts saved as strings
to avoid floating point rounding errors.
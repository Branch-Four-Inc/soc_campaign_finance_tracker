"""
Find candidate-name variants that probably refer to the same person.

Usage:
    python find_candidates.py <candidates_tsv> [--mappings MAPPINGS_JSON]

Compares PRIMARY names against GENERAL names, only within rows that share the
same location, office_cmte and party. Names that already match exactly are
left alone; names already listed as a variant in --mappings are skipped.
Prints likely pairs ranked by similarity. This only narrows the list: the
agent (or a human) makes the final call.
"""

import argparse
import csv
import difflib
import json
import re
import sys
from collections import defaultdict

SUFFIXES = {"JR", "SR", "II", "III", "IV"}

# nickname -> full given names it can stand for
NICKNAMES = {
    "BILL": ["WILLIAM"], "BILLY": ["WILLIAM"], "WILL": ["WILLIAM"],
    "BOB": ["ROBERT"], "BOBBY": ["ROBERT"], "ROB": ["ROBERT"],
    "JIM": ["JAMES"], "JIMMY": ["JAMES"], "JOE": ["JOSEPH"], "JOEY": ["JOSEPH"],
    "MIKE": ["MICHAEL"], "RON": ["RONALD"], "RONNIE": ["RONALD"],
    "TONY": ["ANTHONY"], "DAN": ["DANIEL"], "DANNY": ["DANIEL"],
    "TOM": ["THOMAS"], "TOMMY": ["THOMAS"], "RICK": ["RICHARD"],
    "RICH": ["RICHARD"], "DICK": ["RICHARD"], "CHRIS": ["CHRISTOPHER", "CHRISTINE", "CHRISTINA"],
    "LIZ": ["ELIZABETH"], "BETH": ["ELIZABETH"], "JEN": ["JENNIFER"],
    "JENNY": ["JENNIFER"], "KATE": ["KATHERINE", "CATHERINE"],
    "KATHY": ["KATHERINE", "KATHLEEN"], "SAM": ["SAMUEL", "SAMANTHA"],
    "STEVE": ["STEVEN", "STEPHEN"], "DAVE": ["DAVID"], "ED": ["EDWARD", "EDMUND"],
    "EDDIE": ["EDWARD"], "TED": ["THEODORE", "EDWARD"], "JACK": ["JOHN"],
    "JOHNNY": ["JOHN"], "NICK": ["NICHOLAS"], "PETE": ["PETER"],
    "PAT": ["PATRICK", "PATRICIA"], "MATT": ["MATTHEW"], "ANDY": ["ANDREW"],
    "GREG": ["GREGORY"], "JEFF": ["JEFFREY"], "LARRY": ["LAWRENCE"],
    "KEN": ["KENNETH"], "DON": ["DONALD"], "DOUG": ["DOUGLAS"],
    "SUE": ["SUSAN"], "PEGGY": ["MARGARET"], "MAGGIE": ["MARGARET"],
    "DEB": ["DEBORAH"], "DEBBIE": ["DEBORAH"], "BARB": ["BARBARA"],
    "VIC": ["VICTOR"], "AL": ["ALBERT", "ALFRED", "ALAN"], "FRANK": ["FRANCIS"],
}


def is_nickname(a, b):
    """True if one given name is a known nickname of the other."""
    return b in NICKNAMES.get(a, []) or a in NICKNAMES.get(b, [])


def normalize(name):
    """Return (surname, [given-name tokens]) with punctuation, suffixes and
    single-letter middle initials removed."""
    name = name.upper().replace("'", "").replace("’", "")
    name = re.sub(r"[^A-Z, ]", " ", name)  # hyphens/periods/etc. -> space
    surname, _, rest = name.partition(",")
    surname = " ".join(surname.split())
    tokens = [t for t in rest.split() if t not in SUFFIXES]
    if len(tokens) > 1:
        tokens = [tokens[0]] + [t for t in tokens[1:] if len(t) > 1]
    return surname, tokens


def is_person(name):
    # committee names contain '&' or have no "LAST, FIRST" comma
    return "," in name and "&" not in name


def score(a, b):
    sa, ga = normalize(a)
    sb, gb = normalize(b)
    sur = difflib.SequenceMatcher(None, sa, sb).ratio()
    giv = difflib.SequenceMatcher(None, " ".join(ga), " ".join(gb)).ratio()
    # a given name that is a prefix of the other (RON/RONALD) is a strong hint
    if ga and gb and (
        ga[0].startswith(gb[0])
        or gb[0].startswith(ga[0])
        or is_nickname(ga[0], gb[0])
    ):
        giv = max(giv, 0.9)
    return sur, giv


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tsv")
    ap.add_argument("--mappings", help="JSON file of already-mapped variants")
    ap.add_argument("--min-score", type=float, default=0.6)
    args = ap.parse_args()

    mapped = set()
    if args.mappings:
        with open(args.mappings, encoding="utf-8") as f:
            mapped = set(json.load(f))

    with open(args.tsv, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))

    groups = defaultdict(lambda: {"PRIMARY": {}, "GENERAL": {}})
    for r in rows:
        etype = r["election_type"].strip().upper()
        if etype not in ("PRIMARY", "GENERAL") or not is_person(r["name"]):
            continue
        key = (r["location"], r["office_cmte"], r["party"])
        groups[key][etype].setdefault(r["name"], []).append(r["eid"])

    found = 0
    for (loc, office, party), g in sorted(groups.items()):
        prim = {n: e for n, e in g["PRIMARY"].items() if n not in g["GENERAL"]}
        gen = {n: e for n, e in g["GENERAL"].items() if n not in g["PRIMARY"]}
        prim = {n: e for n, e in prim.items() if n not in mapped}
        gen = {n: e for n, e in gen.items() if n not in mapped}
        pairs = []
        for p in prim:
            for q in gen:
                sur, giv = score(p, q)
                if sur >= 0.8 and giv >= args.min_score:
                    pairs.append((sur + giv, p, q))
        for total, p, q in sorted(pairs, reverse=True):
            found += 1
            print(f"{p!r} (PRIMARY, eid {','.join(prim[p])})  <->  "
                  f"{q!r} (GENERAL, eid {','.join(gen[q])})\n"
                  f"    {loc} | {office} | {party} | score {total/2:.2f}")
        for n in list(prim) + list(gen):
            if not any(n in (p, q) for _, p, q in pairs):
                etype = "PRIMARY" if n in prim else "GENERAL"
                print(f"[unmatched {etype}] {n!r}  ({loc} | {office} | {party})",
                      file=sys.stderr)
    print(f"\n{found} candidate pair(s) found.")


if __name__ == "__main__":
    main()

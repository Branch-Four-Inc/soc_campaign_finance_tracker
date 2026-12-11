---
name: candidate-name-matching
description: Identify candidate names in a county candidates TSV that refer to the same person across the PRIMARY and GENERAL elections but are spelled differently (middle initial, suffix, special character, nickname, misspelling). Proposes mapping entries for the *_NAME_MAPPING dicts in data_script/02_summarize_contributions.py; a human must approve each one before it is used.
---

# Candidate name matching

The candidate file (`raw_contributions/<COUNTY>/<PULL_DATE>/candidates_<COUNTY>_<YEAR>.tsv`)
has one row per candidate per election, each with its own `eid`. When a
person's name is spelled differently in the primary and general rows, the
summaries split them into two candidates. This skill finds those pairs.

## Approval (required)

This skill only **proposes**. A human approves every mapping before it is
used. Never edit `02_summarize_contributions.py` or any data file, and never
present an entry as final until the human has said yes to that specific
entry. Medium-confidence and "uncertain" pairs are never pre-approved.

Columns: `eid, name, location, office_cmte, party, election_type, year, search_location`.
Names look like `LAST, FIRST M SUFFIX`.

## Step 1: run the helper

```
python .claude/skills/candidate-name-matching/find_candidates.py "<path to candidates tsv>"
```

It lists likely PRIMARY <-> GENERAL pairs. Unmatched names it did not pair go
to stderr; re-run without `2>/dev/null` if you want to review them. The helper
only narrows the list, so judge each pair yourself using the rules below, and
also eyeball the stderr list for pairs it missed (e.g. a nickname the
similarity score was too low for).

## Step 2: rules

**Scope.** Compare only a PRIMARY name with a GENERAL name, and only when
`location`, `office_cmte` and `party` are all identical. Never match across
different values of any of those three. Never merge two names that are both
PRIMARY or both GENERAL: they are probably different people (e.g. relatives).
Ignore other election types unless asked.

**Skip committees.** Names containing `&`, or without a `LAST, FIRST` comma
(slate/committee names like `ZAPATA & BONILLA`), are not people.

**Same person** when the surname matches after normalisation and the given
name differs only by:
- a middle initial or suffix (`ZAPATA, GEORGE A` / `ZAPATA, GEORGE`;
  `DIVINCENZO, JOSEPH N JR` / `DIVINCENZO, JOSEPH`)
- a special character or spacing (`POMARES, CARLOS  M`; `MURRAY-THOMAS, A'DORIAN`
  vs `ADORIAN`; backtick vs apostrophe; stray space before a comma)
- a nickname or short form (`RON` / `RONALD`): Bob/Robert, Bill/William,
  Jim/James, Joe/Joseph, Mike/Michael, Ron/Ronald, Tony/Anthony, Dan/Daniel,
  Tom/Thomas, Rick/Richard, Chris/Christopher, Liz/Elizabeth, Jen/Jennifer,
  Kate/Katherine, Sam/Samuel, and similar
- a misspelling, i.e. a small edit distance in surname or given name
  (`MARITIZA` / `MARITZA`, `ZEBLOW` / `ZABLOW`, `FERREIRA` / `FERRIERA`)

Normalisation: uppercase, strip apostrophes/backticks/periods, treat hyphen
and space alike, collapse whitespace, drop JR/SR/II/III/IV and one-letter
middle initials.

**Do not match** if the surnames are clearly different, or the given names
are clearly different people (JOHN vs JAMES) even with the same surname.
When a pair is plausible but not clear (a one-letter surname change with a
different given name, an unusual nickname), put it in the "uncertain" list.

**Confidence.** High: only initial, suffix, punctuation or spacing differs, or a
well-known nickname. Medium: a misspelling or less common nickname.

## Step 3: choose the canonical name

The canonical name is the value on the right of the mapping. The script
renames the variant to it, so all rows end up with one name.
- Prefer the form with no stray initial or suffix (`ZAPATA, GEORGE`).
- Nickname: use the full given name (`BAUTISTA, RONALD`).
- Special character: use the form with the real punctuation (`MURRAY-THOMAS, A'DORIAN`),
  except a backtick, which maps to an apostrophe.
- Misspelling: use the spelling that looks correct; if you cannot tell,
  use the GENERAL spelling and mark confidence medium.
- Do not canonicalise to a name that is not in the file.

## Step 4: skip what is already handled

Read the `*_NAME_MAPPING` dicts and `CNTY_MAP` in
`data_script/02_summarize_contributions.py`. Do not propose a variant that
is already a key there.

## Step 5: present proposals and get approval

1. Show a numbered table, one row per proposed pair: `#`, variant ->
   canonical, eids, location, office, party, reason (initial, suffix,
   punctuation, nickname, misspelling), confidence (high/medium).
2. List the pairs you considered but did **not** propose (uncertain, or
   rejected by the rules) with the reason, so the human can see what was
   dropped.
3. **Stop and ask the human** to approve, reject or change each one, e.g.
   "approve all high-confidence, reject 4, flip 6 (use the other spelling)".
   Do not continue until they answer.
4. After the answer, print the dict entries for the **approved pairs only**,
   in the existing format, labelled with the dict they go in
   (`HUDSON COUNTY` -> `HC_NAME_MAPPING`, `ESSEX COUNTY` -> `EC_NAME_MAPPING`;
   other counties need a new dict and a `CNTY_MAP` entry):

```python
HC_NAME_MAPPING = {
    "BAUTISTA, RON": "BAUTISTA, RONALD",
}
```

5. The human pastes the entries into the script, or asks the main Claude
   session to make that edit as a separate step. You do not edit the file.

## Worked examples (from the existing mappings)

| Variant | Canonical | Reason |
|---|---|---|
| `BAUTISTA, RON` | `BAUTISTA, RONALD` | nickname |
| `ZAPATA, GEORGE A` | `ZAPATA, GEORGE` | middle initial |
| `DIVINCENZO, JOSEPH N JR` | `DIVINCENZO, JOSEPH` | middle initial + suffix |
| `MATHEWS, MARITIZA` | `MATHEWS, MARITZA` | misspelling |
| `MURRAY-THOMAS, ADORIAN` | `MURRAY-THOMAS, A'DORIAN` | special character |
| `POMARES, CARLOS  M` | `POMARES, CARLOS` | middle initial + double space |

"""Fix common mess in real CSV files, and record every change so none is silent."""

import re

import pandas as pd

PLACEHOLDERS = {"?", "-", "none", "unknown"}
# A column becomes numeric only if at least this share of its values read as numbers.
NUMBER_SHARE = 0.95
NUMBER = re.compile(
    r"(?P<sign>-?)\s*(?P<currency>[$€£₹]?)\s*"
    # 1,234,567 or the Indian 12,34,567 or no separators.
    r"(?P<digits>\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3}|\d+)(?P<decimals>\.\d+)?"
    r"\s*(?P<unit>[a-zA-Z²]{0,10})"
)


def read_number(text: str):
    """Return (value, currency, unit, was_decorated), or None if this is not a number."""
    match = NUMBER.fullmatch(text)
    if not match:
        return None
    sign, currency, digits, decimals, unit = match.group("sign", "currency", "digits", "decimals", "unit")
    value = float(sign + digits.replace(",", "") + (decimals or ""))
    return value, currency, unit.lower(), bool(currency or unit or "," in digits)


def as_numbers(column: pd.Series):
    """Convert a text column such as "$1,200" or "450 sqft", or return None to leave it alone."""
    values = column.dropna()
    if values.empty:
        return None
    parsed = {text: read_number(text) for text in values.unique()}
    numbers = values.map(lambda text: parsed[text] is not None)
    found = [p for p in parsed.values() if p]
    decorated = any(p[3] for p in found)
    # Different units or currencies would mean different scales, so leave those alone.
    if len({p[1] for p in found if p[1]}) > 1 or len({p[2] for p in found if p[2]}) > 1:
        return None
    if numbers.mean() < NUMBER_SHARE or not (decorated or numbers.all()):
        return None
    converted = column.map(lambda text: parsed[text][0] if parsed.get(text) else None, na_action="ignore")
    return pd.to_numeric(converted), int((~numbers).sum())


def merge_spellings(column: pd.Series):
    """Treat values that differ only in capitals or spacing as one, using the commonest spelling."""
    counts = column.value_counts()
    keys = {value: " ".join(value.split()).casefold() for value in counts.index}
    preferred = {}
    for value in counts.index:  # most common first
        preferred.setdefault(keys[value], " ".join(value.split()))
    merged = column.map({value: preferred[key] for value, key in keys.items()}, na_action="ignore")
    return merged, int((merged.notna() & (merged != column)).sum())


def clean(frame: pd.DataFrame):
    """Return the cleaned data, sentences describing the changes, and duplicates removed."""
    frame = frame.copy()
    changes = []
    for name in frame.columns:
        column = frame[name]
        if pd.api.types.is_numeric_dtype(column) or pd.api.types.is_datetime64_any_dtype(column):
            continue
        column = column.map(str, na_action="ignore").astype(object)
        text = column.str.strip()

        placeholder = text.str.lower().isin(PLACEHOLDERS) | (text == "")
        if placeholder.any():
            changes.append(f"“{name}”: {int(placeholder.sum())} placeholders (?, -, none, unknown) treated as missing.")
            column, text = column.mask(placeholder), text.mask(placeholder)

        if result := as_numbers(text):
            frame[name], unreadable = result
            note = f"“{name}”: read as numbers (currency signs, separators and units removed)."
            if unreadable:
                note += f" {unreadable} unreadable values treated as missing."
            changes.append(note)
            continue

        frame[name], merged = merge_spellings(column)
        if merged:
            changes.append(f"“{name}”: {merged} values changed to match the commonest capitals and spacing.")

    before = len(frame)
    frame = frame.drop_duplicates().reset_index(drop=True)
    removed = before - len(frame)
    if removed:
        changes.append(f"{removed} exact duplicate rows removed.")
    return frame, changes, removed

"""Pure-Python offline checksum validators (MIT licensed, zero dependencies).

Supports:
- ISO 17442 LEI (MOD 97-10)
- France SIREN / SIRET (Luhn mod-10 + La Poste official exception)
- Norway Brreg orgnr (Mod-11)
- Czech Republic ARES IČO (Mod-11)
- UK Companies House CRN format
- EU VAT (27 EU member states + XI, FR mod-97 key, CZ IČO Mod-11, GB post-Brexit check)
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_CLEAN_RE = re.compile(r"[\s\-._/]+")
_LEI_RE = re.compile(r"^[A-Z0-9]{18}[0-9]{2}$")
_DIGITS_RE = re.compile(r"^\d+$")
_UK_COMPANY_RE = re.compile(
    r"^(?:\d{8}|"
    r"(?:AC|BR|CE|CS|FC|FE|GE|GS|IC|IP|LP|NC|NF|NI|NL|NO|NP|NR|NZ|"
    r"OC|OE|PC|RC|RO|RS|SA|SC|SE|SF|SG|SI|SL|SO|SP|SR|SZ|ZC)\d{6}|"
    r"[RS]\d{7})$"
)

EU_VAT_PATTERNS: dict[str, re.Pattern[str]] = {
    "AT": re.compile(r"^U\d{8}$"),
    "BE": re.compile(r"^[01]\d{9}$"),
    "BG": re.compile(r"^\d{9,10}$"),
    "CY": re.compile(r"^\d{8}[A-Z]$"),
    "CZ": re.compile(r"^\d{8,10}$"),
    "DE": re.compile(r"^\d{9}$"),
    "DK": re.compile(r"^\d{8}$"),
    "EE": re.compile(r"^\d{9}$"),
    "EL": re.compile(r"^\d{9}$"),
    "ES": re.compile(r"^[A-Z0-9]\d{7}[A-Z0-9]$"),
    "FI": re.compile(r"^\d{8}$"),
    "FR": re.compile(r"^[A-HJ-NP-Z0-9]{2}\d{9}$"),
    "HR": re.compile(r"^\d{11}$"),
    "HU": re.compile(r"^\d{8}$"),
    "IE": re.compile(r"^(?:\d{7}[A-Z]{1,2}|\d[A-Z+*]\d{5}[A-Z])$"),
    "IT": re.compile(r"^\d{11}$"),
    "LT": re.compile(r"^(?:\d{9}|\d{12})$"),
    "LU": re.compile(r"^\d{8}$"),
    "LV": re.compile(r"^\d{11}$"),
    "MT": re.compile(r"^\d{8}$"),
    "NL": re.compile(r"^\d{9}B\d{2}$"),
    "PL": re.compile(r"^\d{10}$"),
    "PT": re.compile(r"^\d{9}$"),
    "RO": re.compile(r"^\d{2,10}$"),
    "SE": re.compile(r"^\d{12}$"),
    "SI": re.compile(r"^\d{8}$"),
    "SK": re.compile(r"^\d{10}$"),
    "XI": re.compile(r"^(?:\d{9}|\d{12}|GD\d{3}|HA\d{3})$"),
}

_VAT_PREFIXES: frozenset[str] = frozenset(EU_VAT_PATTERNS) | {"GR", "GB"}
_STRUCTURED_VAT_RE = re.compile(r"^[A-Z]{2}[A-Z0-9+*]{4,14}$")
_UK_PREFIX_RE = re.compile(
    r"^(?:AC|BR|CE|CS|FC|FE|GE|GS|IC|IP|LP|NC|NF|NI|NL|NO|NP|NR|NZ|"
    r"OC|OE|PC|RC|RO|RS|SA|SC|SE|SF|SG|SI|SL|SO|SP|SR|SZ|ZC)\d+$"
)


@dataclass(frozen=True)
class CheckResult:
    """Offline validation result for a single EU/UK identifier."""

    input: str
    valid: bool
    kind: str
    normalized: str
    country: str | None = None
    reason: str | None = None


def normalize(value: str) -> str:
    return _CLEAN_RE.sub("", value.strip()).upper()


def validate_luhn(digits: str) -> bool:
    if not digits or not _DIGITS_RE.match(digits):
        return False
    total = 0
    for idx, ch in enumerate(reversed(digits)):
        num = int(ch)
        if idx % 2 == 1:
            num *= 2
            if num > 9:
                num -= 9
        total += num
    return total % 10 == 0


def validate_lei(value: str) -> bool:
    lei = normalize(value)
    if not _LEI_RE.match(lei):
        return False
    rem = 0
    for ch in lei:
        if ch.isdigit():
            rem = (rem * 10 + int(ch)) % 97
        else:
            rem = (rem * 100 + (ord(ch) - 55)) % 97
    return rem == 1


def validate_fr_siren(value: str) -> bool:
    siren = normalize(value)
    return len(siren) == 9 and bool(_DIGITS_RE.match(siren)) and validate_luhn(siren)


def validate_fr_siret(value: str) -> bool:
    siret = normalize(value)
    if len(siret) != 14 or not _DIGITS_RE.match(siret):
        return False
    if not validate_fr_siren(siret[:9]):
        return False
    if validate_luhn(siret):
        return True
    return siret.startswith("356000000") and sum(int(d) for d in siret) % 5 == 0


def compute_fr_vat_key(siren: str) -> str:
    return f"{(12 + 3 * (int(siren) % 97)) % 97:02d}"


def strip_no_orgnr(value: str) -> str:
    cleaned = normalize(value)
    if cleaned.startswith("NO") and len(cleaned) >= 11:
        cleaned = cleaned[2:]
    if cleaned.endswith("MVA") and len(cleaned) == 12:
        cleaned = cleaned[:-3]
    return cleaned


def validate_no_orgnr(value: str) -> bool:
    orgnr = strip_no_orgnr(value)
    if len(orgnr) != 9 or not _DIGITS_RE.match(orgnr):
        return False
    weights = (3, 2, 7, 6, 5, 4, 3, 2)
    rem = sum(int(d) * w for d, w in zip(orgnr[:8], weights, strict=True)) % 11
    check = 0 if rem == 0 else 11 - rem
    return check != 10 and check == int(orgnr[8])


def validate_cz_ico(value: str) -> bool:
    ico = normalize(value)
    if ico.startswith("CZ") and len(ico) == 10:
        ico = ico[2:]
    if len(ico) != 8 or not _DIGITS_RE.match(ico):
        return False
    weights = (8, 7, 6, 5, 4, 3, 2)
    rem = sum(int(d) * w for d, w in zip(ico[:7], weights, strict=True)) % 11
    return (11 - rem) % 10 == int(ico[7])


def validate_uk_crn(value: str) -> bool:
    cleaned = normalize(value)
    if cleaned.isdigit() and 1 <= len(cleaned) <= 8:
        cleaned = cleaned.zfill(8)
    return bool(_UK_COMPANY_RE.match(cleaned))


def validate_eu_vat(value: str) -> tuple[bool, str, str | None, str | None]:
    cleaned = normalize(value)
    if len(cleaned) < 4:
        return False, cleaned, None, "EU VAT number is too short."
    cc, body = cleaned[:2], cleaned[2:]
    if cc == "GR":
        cc, cleaned = "EL", f"EL{body}"
    if cc == "GB":
        return False, cleaned, "GB", "GB exited EU VIES post-Brexit. Use XI or UK Companies House."
    pattern = EU_VAT_PATTERNS.get(cc)
    if pattern is None:
        return False, cleaned, cc, f"Unsupported EU VAT country prefix '{cc}'."
    if not pattern.match(body):
        return False, cleaned, cc, f"Invalid VAT format for '{cc}'."
    if cc == "FR":
        siren = body[2:]
        if not validate_fr_siren(siren):
            return False, cleaned, "FR", "French VAT embedded SIREN failed Luhn checksum."
        key = body[:2]
        if key.isdigit() and key != compute_fr_vat_key(siren):
            return False, cleaned, "FR", f"French VAT key '{key}' failed modulo-97 checksum."
    if cc == "CZ" and len(body) == 8 and not validate_cz_ico(body):
        return False, cleaned, "CZ", "Czech VAT (IČO) failed Mod-11 checksum."
    return True, cleaned, cc, None


def check_identifier(raw: str, *, country_hint: str | None = None) -> CheckResult:
    norm = normalize(raw)
    hint = (country_hint or "").upper() or None
    if hint == "UK":
        hint = "GB"
    if not norm:
        return CheckResult(raw, False, "unknown", "", hint, "Empty identifier.")

    if norm.startswith("NO") and norm.endswith("MVA") and len(norm) == 14:
        orgnr = strip_no_orgnr(norm)
        ok = validate_no_orgnr(orgnr)
        return CheckResult(
            raw, ok, "no_orgnr", orgnr, "NO", None if ok else "Failed Mod-11 checksum."
        )

    if len(norm) == 20 and _LEI_RE.match(norm):
        ok = validate_lei(norm)
        return CheckResult(
            raw, ok, "lei", norm, hint, None if ok else "Failed ISO 17442 MOD 97-10."
        )

    if (
        6 <= len(norm) <= 16
        and norm[:2] in _VAT_PREFIXES
        and norm[:2] != "NO"
        and _STRUCTURED_VAT_RE.match(norm)
        and sum(c.isdigit() for c in norm[2:]) >= 5
    ):
        ok, norm_vat, cc, reason = validate_eu_vat(norm)
        return CheckResult(raw, ok, "eu_vat", norm_vat, cc, reason)

    if _UK_PREFIX_RE.match(norm):
        ok = validate_uk_crn(norm)
        return CheckResult(raw, ok, "uk_crn", norm, "GB", None if ok else "Invalid UK CRN format.")

    if _DIGITS_RE.match(norm):
        if len(norm) == 14:
            ok = validate_fr_siret(norm)
            return CheckResult(
                raw, ok, "fr_siret", norm, "FR", None if ok else "Failed SIRET Luhn checksum."
            )
        if len(norm) == 9:
            if hint == "NO":
                ok = validate_no_orgnr(norm)
                return CheckResult(
                    raw, ok, "no_orgnr", norm, "NO", None if ok else "Failed Mod-11 checksum."
                )
            if hint == "FR":
                ok = validate_fr_siren(norm)
                return CheckResult(
                    raw, ok, "fr_siren", norm, "FR", None if ok else "Failed Luhn checksum."
                )
            if validate_fr_siren(norm):
                return CheckResult(raw, True, "fr_siren", norm, "FR")
            if validate_no_orgnr(norm):
                return CheckResult(raw, True, "no_orgnr", norm, "NO")
            return CheckResult(
                raw, False, "unknown", norm, hint, "Failed FR Luhn & NO Mod-11 checksums."
            )
        if len(norm) == 8:
            if hint == "CZ":
                ok = validate_cz_ico(norm)
                return CheckResult(
                    raw, ok, "cz_ico", norm, "CZ", None if ok else "Failed Mod-11 checksum."
                )
            if hint == "GB":
                return CheckResult(raw, True, "uk_crn", norm, "GB")
            if validate_cz_ico(norm):
                return CheckResult(raw, True, "cz_ico", norm, "CZ")
            return CheckResult(raw, True, "uk_crn", norm, "GB")

    return CheckResult(
        raw, False, "unknown", norm, hint, "Unrecognized EU/UK company or VAT format."
    )

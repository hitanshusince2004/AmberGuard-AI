"""Deterministic engineering unit normalization and technical parameter parsing.

Covers:
- Voltage (V, kV, VAC, mV)
- Continuous current (A, Amps, kA)
- Short-circuit withstand / interrupting rating (kA, kAIC, A, AIC)
- Temperature rise / ambient (C, degC, K, F)
- Duration / delivery window (days, weeks, months, years, s, ms)
- Apparent power (kVA, MVA)
- Busbar / winding materials (Copper/Cu vs Aluminum/Al vs CCA)
- Enclosure & arc-resistant ratings (IEEE C37.20.7 Type 1/2A/2B/2C, NEMA, IP)
- Industry certifications (UL, IEEE, ANSI, IEC, NETA, K-factor)
"""

from __future__ import annotations

import re
from typing import Optional

from app.schemas.technical_compliance import NormalizedSpecValue

VOLTAGE_RE = re.compile(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*(kV|V(?:AC|DC)?|mV)\b", re.IGNORECASE)
CURRENT_RE = re.compile(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*(kAIC|AIC|kA|Amps?|A)\b", re.IGNORECASE)
TEMP_RE = re.compile(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*(?:deg\.?\s*|°\s*)?(C|F|K)\b", re.IGNORECASE)
DURATION_RE = re.compile(
    r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*(weeks?|wks?|calendar\s+days?|days?|months?|mos?|years?|yrs?|seconds?|sec|s|ms)\b",
    re.IGNORECASE,
)
POWER_RE = re.compile(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*(MVA|kVA|VA)\b", re.IGNORECASE)
ARC_TYPE_RE = re.compile(r"\bType\s*(2B|2A|2C|1)\b", re.IGNORECASE)
NEMA_RE = re.compile(r"\bNEMA\s*(?:Type\s*)?(12|4X|4|3R|3S|3|1)\b", re.IGNORECASE)
IP_RE = re.compile(r"\bIP\s*([0-6X])([0-9X])\b", re.IGNORECASE)
WITHSTAND_DURATION_RE = re.compile(
    r"(?:for\s+|@\s*|/\s*|\(\s*|\s+)(\d+(?:\.\d+)?)\s*(seconds?|secs?|sec|s|ms|cycles?)\b",
    re.IGNORECASE,
)
CERT_TOKEN_RE = re.compile(
    r"\b(UL\s*\d+|IEEE\s*C?\d+(?:\.\d+)*|ANSI\s*C?\d+(?:\.\d+)*|IEC\s*\d+(?:-\d+)*|NETA|NRTL|K-\d+)\b",
    re.IGNORECASE,
)

NEMA_RANK = {
    "NEMA 1": 1,
    "NEMA 3": 2,
    "NEMA 3R": 3,
    "NEMA 3S": 3,
    "NEMA 12": 4,
    "NEMA 4": 5,
    "NEMA 4X": 6,
}

# Engineering environmental protection superset graph.
# Notably, NEMA 12 (indoor dust/drip) and NEMA 3R/3 (outdoor rain/sleet) are NOT mutually compatible.
NEMA_SATISFIES: dict[str, set[str]] = {
    "NEMA 1": {"NEMA 1"},
    "NEMA 3R": {"NEMA 3R", "NEMA 1"},
    "NEMA 3": {"NEMA 3", "NEMA 3R", "NEMA 1"},
    "NEMA 3S": {"NEMA 3S", "NEMA 3", "NEMA 3R", "NEMA 1"},
    "NEMA 12": {"NEMA 12", "NEMA 1"},
    "NEMA 4": {"NEMA 4", "NEMA 12", "NEMA 3S", "NEMA 3R", "NEMA 3", "NEMA 1"},
    "NEMA 4X": {"NEMA 4X", "NEMA 4", "NEMA 12", "NEMA 3S", "NEMA 3R", "NEMA 3", "NEMA 1"},
}


def _to_float(num_str: str) -> float:
    return float(num_str.replace(",", ""))


def normalize_voltage_v(raw: str) -> Optional[NormalizedSpecValue]:
    m = VOLTAGE_RE.search(raw)
    if not m:
        return None
    val = _to_float(m.group(1))
    unit = m.group(2).lower()
    if unit == "kv":
        volts = round(val * 1000.0, 4)
    elif unit == "mv":
        volts = round(val / 1000.0, 4)
    else:
        volts = round(val, 4)
    return NormalizedSpecValue(
        raw_text=raw,
        numeric_value=volts,
        canonical_unit="V",
        normalized_label=f"{volts:g} V",
        dimension="voltage_v",
    )


def normalize_current_a(raw: str) -> Optional[NormalizedSpecValue]:
    bus_match = re.search(
        r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*(kA|Amps?|A)\s*(?:continuous|main\s*bus|rated|busbar)",
        raw,
        re.IGNORECASE,
    )
    m = bus_match or CURRENT_RE.search(raw)
    if not m:
        return None
    val = _to_float(m.group(1))
    unit = m.group(2).lower()
    amps = round(val * 1000.0, 4) if unit.startswith("ka") else round(val, 4)
    return NormalizedSpecValue(
        raw_text=raw,
        numeric_value=amps,
        canonical_unit="A",
        normalized_label=f"{amps:g} A",
        dimension="current_a",
    )


def normalize_short_circuit_ka(raw: str) -> Optional[NormalizedSpecValue]:
    # Prefer explicit kA/kAIC ratings over continuous Amps when both appear in one sentence
    ka_match = re.search(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*(kAIC|kA)\b", raw, re.IGNORECASE)
    m = ka_match or CURRENT_RE.search(raw)
    if not m:
        return None
    val = _to_float(m.group(1))
    unit = m.group(2).lower()
    ka = round(val, 4) if unit.startswith("ka") else round(val / 1000.0, 4)
    return NormalizedSpecValue(
        raw_text=raw,
        numeric_value=ka,
        canonical_unit="kA",
        normalized_label=f"{ka:g} kA",
        dimension="short_circuit_ka",
    )


def extract_withstand_duration_s(raw: str) -> Optional[float]:
    """Extract short-time withstand duration in seconds (e.g. '40 kA 1s', '40 kA 500 ms', '30 cycles')."""
    if not raw:
        return None
    # Restrict search near kA/short-time/withstand clauses so delivery lead times (weeks) are ignored.
    if not re.search(r"\b(kA|kAIC|withstand|short[- ]?time|symmetrical)\b", raw, re.IGNORECASE):
        return None
    m = WITHSTAND_DURATION_RE.search(raw)
    if not m:
        return None
    val = float(m.group(1))
    unit = m.group(2).lower()
    if unit == "ms":
        return round(val / 1000.0, 4)
    if unit.startswith("cycle"):
        # Standard 60 Hz North American power cycle conversion (16.67 ms/cycle); note if uncertain in prose.
        return round(val / 60.0, 4)
    return round(val, 4)


def normalize_temp_rise_c(raw: str, is_delta: bool = True) -> Optional[NormalizedSpecValue]:
    # Prefer the temperature closest to 'rise' if multiple temps exist (e.g. "115 C rise over 40 C ambient")
    rise_match = re.search(
        r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*(?:deg\.?\s*|°\s*)?(C|F|K)\s*rise",
        raw,
        re.IGNORECASE,
    )
    m = rise_match or TEMP_RE.search(raw)
    if not m:
        return None
    val = _to_float(m.group(1))
    unit = m.group(2).upper()
    if unit == "F":
        c_val = round((val * 5.0 / 9.0) if is_delta else ((val - 32.0) * 5.0 / 9.0), 4)
    elif unit == "K":
        c_val = round(val if is_delta else (val - 273.15), 4)
    else:
        c_val = round(val, 4)
    return NormalizedSpecValue(
        raw_text=raw,
        numeric_value=c_val,
        canonical_unit="C",
        normalized_label=f"{c_val:g} C",
        dimension="temp_rise_c",
    )


def normalize_duration_weeks(raw: str) -> Optional[NormalizedSpecValue]:
    # Prefer explicit week mentions if both weeks and days appear (e.g. "20 weeks (140 days)")
    week_match = re.search(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*(?:weeks?|wks?)\b", raw, re.IGNORECASE)
    m = week_match or DURATION_RE.search(raw)
    if not m:
        return None
    val = _to_float(m.group(1))
    unit = m.group(2).lower() if len(m.groups()) >= 2 else "weeks"
    if "day" in unit:
        weeks = round(val / 7.0, 4)
    elif "mo" in unit:
        weeks = round(val * 4.3333, 4)
    elif "yr" in unit or "year" in unit:
        weeks = round(val * 52.0, 4)
    else:
        weeks = round(val, 4)
    return NormalizedSpecValue(
        raw_text=raw,
        numeric_value=weeks,
        canonical_unit="weeks",
        normalized_label=f"{weeks:g} weeks",
        dimension="duration_weeks",
    )


def normalize_power_kva(raw: str) -> Optional[NormalizedSpecValue]:
    m = POWER_RE.search(raw)
    if not m:
        return None
    val = _to_float(m.group(1))
    unit = m.group(2).upper()
    if unit == "MVA":
        kva = round(val * 1000.0, 4)
    elif unit == "VA":
        kva = round(val / 1000.0, 4)
    else:
        kva = round(val, 4)
    return NormalizedSpecValue(
        raw_text=raw,
        numeric_value=kva,
        canonical_unit="kVA",
        normalized_label=f"{kva:g} kVA",
        dimension="power_kva",
    )


def normalize_material(raw: str) -> Optional[NormalizedSpecValue]:
    lower = raw.lower()
    if "copper-clad" in lower or "copper clad" in lower or re.search(r"\bcca\b", lower):
        label = "COPPER_CLAD_ALUMINUM"
    elif re.search(r"\b(aluminum|aluminium|al)\b", lower):
        # Watch for "No Al" prohibition in RFQ wording ("100% Copper (Cu) windings only (No Al)")
        if "no al" in lower or "copper" in lower and ("only" in lower or "(cu)" in lower):
            label = "COPPER"
        else:
            label = "ALUMINUM"
    elif re.search(r"\b(copper|cu)\b", lower):
        label = "COPPER"
    else:
        return None
    return NormalizedSpecValue(
        raw_text=raw,
        numeric_value=None,
        canonical_unit=None,
        normalized_label=label,
        dimension="material",
    )


def normalize_enclosure_rating(raw: str) -> Optional[NormalizedSpecValue]:
    m_arc = ARC_TYPE_RE.search(raw)
    if m_arc:
        arc_code = f"ARC_TYPE_{m_arc.group(1).upper()}"
        return NormalizedSpecValue(
            raw_text=raw,
            numeric_value=None,
            canonical_unit=None,
            normalized_label=arc_code,
            dimension="enclosure_rating",
        )
    m_nema = NEMA_RE.search(raw)
    if m_nema:
        nema_label = f"NEMA {m_nema.group(1).upper()}"
        return NormalizedSpecValue(
            raw_text=raw,
            numeric_value=float(NEMA_RANK.get(nema_label, 0)),
            canonical_unit="nema_rank",
            normalized_label=nema_label,
            dimension="enclosure_rating",
        )
    m_ip = IP_RE.search(raw)
    if m_ip:
        solid_ch = m_ip.group(1).upper()
        liquid_ch = m_ip.group(2).upper()
        ip_label = f"IP{solid_ch}{liquid_ch}"
        if solid_ch == "X" or liquid_ch == "X":
            return NormalizedSpecValue(
                raw_text=raw,
                numeric_value=None,
                canonical_unit="ip_partial",
                normalized_label=ip_label,
                dimension="enclosure_rating",
            )
        ip_rank = int(solid_ch) * 10 + int(liquid_ch)
        return NormalizedSpecValue(
            raw_text=raw,
            numeric_value=float(ip_rank),
            canonical_unit="ip_code",
            normalized_label=ip_label,
            dimension="enclosure_rating",
        )
    return None


def extract_normalized_certifications(raw: str) -> list[str]:
    """Extract canonicalized standard/certification tokens like UL1558, IEEEC37.20.2."""
    tokens = []
    for m in CERT_TOKEN_RE.finditer(raw):
        canonical = re.sub(r"\s+", " ", m.group(1).upper().strip())
        if canonical not in tokens:
            tokens.append(canonical)
    return tokens


def normalize_for_parameter(
    raw_text: str,
    *,
    parameter_name: str = "",
    unit_hint: Optional[str] = None,
    title: str = "",
) -> NormalizedSpecValue:
    """Deterministically normalize a technical specification string based on parameter context."""
    ctx = f"{parameter_name} {title} {unit_hint or ''}".lower()

    if any(k in ctx for k in ("voltage", "kv", "bil")) or (unit_hint and unit_hint.lower() in {"v", "kv"}):
        res = normalize_voltage_v(raw_text)
        if res:
            return res

    if any(k in ctx for k in ("short-time", "short_time", "short-circuit", "short_circuit", "interrupting", "withstand", "kaic", "fault")):
        res = normalize_short_circuit_ka(raw_text)
        if res:
            return res

    if any(k in ctx for k in ("continuous current", "main bus", "ampacity", "rated current", "amps")) or (
        unit_hint and unit_hint.lower() in {"a", "amps"}
    ):
        res = normalize_current_a(raw_text)
        if res:
            return res

    if any(k in ctx for k in ("temp", "thermal rise", "temperature")):
        res = normalize_temp_rise_c(raw_text, is_delta=("rise" in ctx or "rise" in raw_text.lower()))
        if res:
            return res

    if any(k in ctx for k in ("delivery", "lead time", "lead_time", "schedule", "window")):
        res = normalize_duration_weeks(raw_text)
        if res:
            return res

    if any(k in ctx for k in ("kva", "mva", "capacity", "power rating")):
        res = normalize_power_kva(raw_text)
        if res:
            return res

    if any(k in ctx for k in ("winding", "busbar", "conductor", "material")):
        res = normalize_material(raw_text)
        if res:
            return res

    if any(k in ctx for k in ("arc", "enclosure", "nema", "ip")):
        res = normalize_enclosure_rating(raw_text)
        if res:
            return res

    # Fallback auto-detection by explicit value tokens
    for fn in (
        normalize_short_circuit_ka,
        normalize_voltage_v,
        normalize_temp_rise_c,
        normalize_duration_weeks,
        normalize_power_kva,
        normalize_enclosure_rating,
        normalize_material,
    ):
        if fn is normalize_short_circuit_ka and not re.search(r"\b(ka|kaic)\b", raw_text, re.IGNORECASE):
            continue
        res = fn(raw_text)
        if res:
            return res

    certs = extract_normalized_certifications(raw_text)
    if certs:
        return NormalizedSpecValue(
            raw_text=raw_text,
            normalized_label=", ".join(certs),
            dimension="certification",
        )

    return NormalizedSpecValue(
        raw_text=raw_text,
        normalized_label=" ".join(raw_text.lower().split()),
        dimension="text",
    )

"""
Statistical value, unit, indicator, subperiod, and fingerprint normalization
for deterministic BPS consistency and blind-spot detection.
"""
import hashlib
import math
import re
from typing import Any, Dict, List, Optional, Tuple


_NIL_MARKERS = frozenset({
    "",
    "-",
    "–",
    "—",
    "...",
    "…",
    "na",
    "n/a",
    "null",
    "none",
    "nihil",
    "tidak tersedia",
})

_UNIT_ALIASES: Tuple[Tuple[re.Pattern, str], ...] = (
    (re.compile(r"^(?:%|persen|percent|prosen)$", re.IGNORECASE), "persen"),
    (re.compile(r"^(?:ribu\s+(?:jiwa|orang)|000\s+(?:jiwa|orang))$", re.IGNORECASE), "ribu_orang"),
    (re.compile(r"^(?:juta\s+(?:jiwa|orang))$", re.IGNORECASE), "juta_orang"),
    (re.compile(r"^(?:jiwa|orang|penduduk|jiwa/orang)$", re.IGNORECASE), "orang"),
    (re.compile(r"^(?:ribu\s+(?:rupiah|rp)|rp\.?\s*\(?ribu\)?)$", re.IGNORECASE), "ribu_rupiah"),
    (re.compile(r"^(?:juta\s+(?:rupiah|rp)|rp\.?\s*\(?juta\)?)$", re.IGNORECASE), "juta_rupiah"),
    (re.compile(r"^(?:miliar\s+(?:rupiah|rp)|milyar\s+(?:rupiah|rp)|rp\.?\s*\(?miliar\)?)$", re.IGNORECASE), "miliar_rupiah"),
    (re.compile(r"^(?:rupiah|rp\.?)$", re.IGNORECASE), "rupiah"),
    (re.compile(r"^(?:hektar|ha)$", re.IGNORECASE), "hektar"),
    (re.compile(r"^(?:kwintal|kuintal)$", re.IGNORECASE), "kuintal"),
    (re.compile(r"^ton$", re.IGNORECASE), "ton"),
    (re.compile(r"^(?:km2|km²|kilometer\s+persegi)$", re.IGNORECASE), "km2"),
    (re.compile(r"^(?:poin|indeks|skor|angka)$", re.IGNORECASE), "indeks"),
    (re.compile(r"^(?:unit|buah)$", re.IGNORECASE), "unit"),
    (re.compile(r"^tahun$", re.IGNORECASE), "tahun"),
    (re.compile(r"^hari$", re.IGNORECASE), "hari"),
)

_INDICATOR_ALIASES: Tuple[Tuple[re.Pattern, str], ...] = (
    (re.compile(r"\b(?:tingkat\s+pengangguran\s+terbuka|tpt)\b", re.IGNORECASE), "tpt"),
    (re.compile(r"\b(?:tingkat\s+partisipasi\s+angkatan\s+kerja|tpak)\b", re.IGNORECASE), "tpak"),
    (re.compile(r"\b(?:indeks\s+pembangunan\s+manusia|ipm)\b", re.IGNORECASE), "ipm"),
    (re.compile(r"\b(?:indeks\s+keparahan\s+kemiskinan|p2)\b", re.IGNORECASE), "indeks_keparahan_kemiskinan"),
    (re.compile(r"\b(?:indeks\s+kedalaman\s+kemiskinan|p1)\b", re.IGNORECASE), "indeks_kedalaman_kemiskinan"),
    (re.compile(r"\bgaris\s+kemiskinan\b", re.IGNORECASE), "garis_kemiskinan"),
    (re.compile(r"\b(?:persentase\s+penduduk\s+miskin|penduduk\s+miskin|kemiskinan)\b", re.IGNORECASE), "kemiskinan"),
    (re.compile(r"\b(?:laju\s+pertumbuhan\s+ekonomi|pertumbuhan\s+ekonomi)\b", re.IGNORECASE), "pertumbuhan_ekonomi"),
    (re.compile(r"\bpdrb\s+per\s+kapita\b", re.IGNORECASE), "pdrb_per_kapita"),
    (re.compile(r"\b(?:produk\s+domestik\s+regional\s+bruto|pdrb)\b", re.IGNORECASE), "pdrb"),
    (re.compile(r"\bkepadatan\s+penduduk\b", re.IGNORECASE), "kepadatan_penduduk"),
    (re.compile(r"\b(?:laju\s+pertumbuhan\s+penduduk|pertumbuhan\s+penduduk)\b", re.IGNORECASE), "pertumbuhan_penduduk"),
    (re.compile(r"\b(?:rasio\s+jenis\s+kelamin|sex\s+ratio)\b", re.IGNORECASE), "rasio_jenis_kelamin"),
    (re.compile(r"\b(?:angka\s+harapan\s+hidup|ahh)\b", re.IGNORECASE), "angka_harapan_hidup"),
    (re.compile(r"\b(?:harapan\s+lama\s+sekolah|hls)\b", re.IGNORECASE), "harapan_lama_sekolah"),
    (re.compile(r"\b(?:rata[\s-]+rata\s+lama\s+sekolah|rls)\b", re.IGNORECASE), "rata_lama_sekolah"),
    (re.compile(r"\bpengeluaran\s+per\s+kapita\b", re.IGNORECASE), "pengeluaran_per_kapita"),
    (re.compile(r"\b(?:rasio\s+gini|gini\s+ratio)\b", re.IGNORECASE), "rasio_gini"),
    (re.compile(r"\binflasi\b", re.IGNORECASE), "inflasi"),
    (re.compile(r"\bluas\s+panen\b", re.IGNORECASE), "luas_panen"),
    (re.compile(r"\bproduksi\s+padi\b", re.IGNORECASE), "produksi_padi"),
    (re.compile(r"\b(?:jumlah|total|banyaknya)\s+penduduk\b", re.IGNORECASE), "jumlah_penduduk"),
)

_MONTH_MAP: Dict[str, str] = {
    "januari": "januari",
    "january": "januari",
    "jan": "januari",
    "februari": "februari",
    "february": "februari",
    "feb": "februari",
    "maret": "maret",
    "march": "maret",
    "mar": "maret",
    "april": "april",
    "apr": "april",
    "mei": "mei",
    "may": "mei",
    "juni": "juni",
    "june": "juni",
    "jun": "juni",
    "juli": "juli",
    "july": "juli",
    "jul": "juli",
    "agustus": "agustus",
    "august": "agustus",
    "agu": "agustus",
    "agt": "agustus",
    "aug": "agustus",
    "september": "september",
    "sept": "september",
    "sep": "september",
    "oktober": "oktober",
    "october": "oktober",
    "okt": "oktober",
    "oct": "oktober",
    "november": "november",
    "nov": "november",
    "desember": "desember",
    "december": "desember",
    "des": "desember",
    "dec": "desember",
}

CANONICAL_INDICATOR_KEYS = frozenset(canonical for _, canonical in _INDICATOR_ALIASES)

_ROMAN_OR_DIGIT_MAP: Dict[str, str] = {
    "1": "1", "i": "1",
    "2": "2", "ii": "2",
    "3": "3", "iii": "3",
    "4": "4", "iv": "4",
}

_SLUG_STOPWORDS = frozenset({
    "tabel", "table", "kabupaten", "demak", "tahun", "menurut", "di", "dan",
    "yang", "dari", "ke", "pada", "dalam", "angka", "bps", "data",
})

_DEMAK_KECAMATAN = (
    "karangtengah",
    "karanganyar",
    "karangawen",
    "kebonagung",
    "wonosalam",
    "mranggen",
    "dempet",
    "guntur",
    "bonang",
    "wedung",
    "sayung",
    "mijen",
    "gajah",
)


def normalize_stat_value(raw: Any) -> Dict[str, Any]:
    """
    Normalizes Indonesian and English formatted numbers, percentages, and BPS NIL symbols
    into {"kind": "number"|"nil"|"text", "num": Optional[float], "raw": str}.
    """
    if raw is None:
        return {"kind": "nil", "num": None, "raw": ""}
    if isinstance(raw, bool):
        return {"kind": "text", "num": None, "raw": str(raw)}
    if isinstance(raw, (int, float)):
        fval = float(raw)
        if math.isnan(fval) or math.isinf(fval):
            return {"kind": "nil", "num": None, "raw": str(raw)}
        return {"kind": "number", "num": fval, "raw": str(raw)}

    raw_str = str(raw).strip()
    if raw_str.lower() in _NIL_MARKERS:
        return {"kind": "nil", "num": None, "raw": raw_str}

    had_percent = "%" in raw_str
    s = raw_str.rstrip("%").strip()
    # Strip trailing BPS provisional/revision markers like * or *) attached to numbers
    s = re.sub(r"(?<=\d)\s*\*+\)?$", "", s).strip()
    s = re.sub(r"\s+", "", s)
    if not s:
        return {"kind": "nil", "num": None, "raw": raw_str}

    if not re.fullmatch(r"[+-]?\d[\d.,]*", s):
        return {"kind": "text", "num": None, "raw": raw_str}

    sign = ""
    if s[0] in "+-":
        sign = s[0]
        s = s[1:]

    if "." in s and "," in s:
        if s.rfind(",") > s.rfind("."):
            # Indonesian style: 1.234,56 -> 1234.56
            normalized = s.replace(".", "").replace(",", ".")
        else:
            # English style: 1,234.56 -> 1234.56
            normalized = s.replace(",", "")
    elif "," in s:
        if s.count(",") > 1 and re.fullmatch(r"\d{1,3}(?:,\d{3})+", s):
            normalized = s.replace(",", "")
        elif s.count(",") == 1:
            normalized = s.replace(",", ".")
        else:
            return {"kind": "text", "num": None, "raw": raw_str}
    elif "." in s:
        if s.count(".") > 1:
            if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s):
                normalized = s.replace(".", "")
            else:
                return {"kind": "text", "num": None, "raw": raw_str}
        elif not had_percent and re.fullmatch(r"[1-9]\d{0,2}\.\d{3}", s):
            # Single Indonesian thousands separator e.g. "1.240" -> 1240.0
            normalized = s.replace(".", "")
        else:
            normalized = s
    else:
        normalized = s

    try:
        num = float(sign + normalized)
        if math.isnan(num) or math.isinf(num):
            return {"kind": "nil", "num": None, "raw": raw_str}
        return {"kind": "number", "num": num, "raw": raw_str}
    except ValueError:
        return {"kind": "text", "num": None, "raw": raw_str}


def normalize_unit(unit: Optional[str]) -> str:
    """Maps BPS unit text variants to canonical unit keys; returns '' for unknown/N/A."""
    if unit is None:
        return ""
    cleaned = re.sub(r"\s+", " ", str(unit)).strip()
    cleaned = cleaned.strip("()[]{}").strip()
    if cleaned.lower() in _NIL_MARKERS:
        return ""

    for pattern, canonical in _UNIT_ALIASES:
        if pattern.match(cleaned):
            return canonical

    slug = re.sub(r"[^a-z0-9]+", "_", cleaned.lower()).strip("_")
    return slug


def normalize_indicator_key(title: str, row_label: str = "") -> str:
    """
    Canonicalizes BPS statistical indicator titles (and optional row labels)
    to stable indicator keys for cross-publication and PDF-vs-API grouping.
    """
    title_str = str(title or "").strip()
    row_str = str(row_label or "").strip()

    for source_text in (title_str, row_str):
        if not source_text:
            continue
        for pattern, canonical in _INDICATOR_ALIASES:
            if pattern.search(source_text):
                return canonical

    base = title_str or row_str
    if not base:
        return "unknown_indicator"

    # Strip leading "Tabel 4.1" / "Table 2.3.1"
    cleaned = re.sub(r"^(?:tabel|table)\s+\d+(?:\.\d+)*\b[:.\s-]*", "", base, flags=re.IGNORECASE)
    # Strip parenthesized unit tags and subperiod markers
    cleaned = re.sub(r"\([^)]*\)", " ", cleaned)
    cleaned = re.sub(r"\b(?:201\d|202\d)\b", " ", cleaned)
    cleaned = re.sub(
        r"\b(?:januari|februari|maret|april|mei|juni|juli|agustus|september|oktober|november|desember)\b",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    tokens = [
        tok for tok in re.findall(r"[a-z0-9]+", cleaned.lower())
        if tok not in _SLUG_STOPWORDS and not tok.isdigit()
    ]
    if not tokens:
        tokens = re.findall(r"[a-z0-9]+", base.lower())
    slug = "_".join(tokens)[:64].strip("_")
    return slug or "unknown_indicator"


def extract_subperiod_tag(text: str) -> str:
    """
    Extracts normalized subperiod tags (months, triwulan_1..4, semester_1..2)
    so distinct subperiods are never conflated.
    """
    if not text:
        return ""
    low = str(text).lower()

    m_tri = re.search(r"\b(?:triwulan|tw)\s*(iv|iii|ii|i|[1-4])\b", low)
    if m_tri:
        num = _ROMAN_OR_DIGIT_MAP.get(m_tri.group(1), m_tri.group(1))
        return f"triwulan_{num}"

    m_q = re.search(r"\bq([1-4])\b", low)
    if m_q:
        return f"triwulan_{m_q.group(1)}"

    m_sem = re.search(r"\bsemester\s*(ii|i|[1-2])\b", low)
    if m_sem:
        num = _ROMAN_OR_DIGIT_MAP.get(m_sem.group(1), m_sem.group(1))
        return f"semester_{num}"

    found_months: List[str] = []
    for raw_m, norm_m in _MONTH_MAP.items():
        if re.search(rf"\b{re.escape(raw_m)}\b", low) and norm_m not in found_months:
            found_months.append(norm_m)
    if len(found_months) == 1:
        return found_months[0]
    if len(found_months) > 1:
        return "_".join(sorted(found_months))

    return ""


def extract_kecamatan(text: Optional[str], fallback: str = "Kabupaten Demak") -> str:
    """Extracts a Demak kecamatan from free text (title, question, row label), else returns fallback."""
    raw = re.sub(r"\s+", " ", str(text or "")).strip()
    if not raw:
        return fallback
    low = raw.lower()
    if re.search(r"\bkec(?:amatan)?\.?\s+demak\b", low):
        return "Kecamatan Demak"
    for kec in _DEMAK_KECAMATAN:
        if re.search(rf"\b{re.escape(kec)}\b", low) or (kec == "karangtengah" and "karang tengah" in low):
            return kec.capitalize()
    if "kabupaten demak" in low or re.search(r"\bkab\.?\s*demak\b", low):
        return "Kabupaten Demak"
    return fallback


def normalize_kecamatan(value: Optional[str], fallback: str = "Kabupaten Demak") -> str:
    """Normalizes region/kecamatan metadata values while keeping Kecamatan Demak distinct from Kabupaten Demak."""
    raw = re.sub(r"\s+", " ", str(value or "")).strip()
    if not raw:
        return fallback
    extracted = extract_kecamatan(raw, fallback="")
    if extracted:
        return extracted
    if raw.lower() in {"demak", "kab demak", "kab. demak"}:
        return fallback
    return raw


def normalize_row_label(label: Any) -> str:
    """Normalizes entity row labels for cross-table matching without altering display labels."""
    s = re.sub(r"\s+", " ", str(label or "")).strip().lower()
    s = re.sub(r"^\d+[.)]\s+", "", s)
    s = re.sub(r"\bkab\.?\s+demak\b", "kabupaten demak", s)
    s = re.sub(r"\bkarang\s+tengah\b", "karangtengah", s)
    m_kec = re.match(r"^(?:kecamatan|kec\.?)\s+(.+)$", s)
    if m_kec:
        name = m_kec.group(1).strip()
        if name != "demak":
            s = name
        else:
            s = "kecamatan demak"
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def extract_years(text: Any) -> List[str]:
    """Returns ordered 4-digit statistical years (2010..2029) found in text."""
    return re.findall(r"\b(201\d|202\d)\b", str(text or ""))


def build_finding_fingerprint(finding: Dict[str, Any], subperiod: str = "") -> str:
    """
    Computes a deterministic SHA-256 hex prefix over finding identity fields so
    repeated audit runs match prior triage decisions in data_inconsistencies.
    """
    doc_ids = sorted([
        str(finding.get("doc_id_a") or "").strip().lower(),
        str(finding.get("doc_id_b") or "").strip().lower(),
    ])
    parts = [
        str(finding.get("finding_type") or "").strip().upper(),
        str(finding.get("indicator_key") or "").strip().lower(),
        str(finding.get("tahun") or "").strip().lower(),
        str(finding.get("kecamatan") or "").strip().lower(),
        doc_ids[0],
        doc_ids[1],
        str(finding.get("row_label") or "").strip().lower(),
        str(finding.get("col_label") or "").strip().lower(),
    ]
    details = finding.get("details") or {}
    eff_subperiod = str(
        subperiod or finding.get("subperiod") or details.get("subperiod") or ""
    ).strip().lower()
    if eff_subperiod:
        parts.append(f"subperiod:{eff_subperiod}")
    if parts[0] == "EXTRACTION_ANOMALY":
        parts.append(str(finding.get("table_id_a") or "").strip().lower())
        parts.append(str(details.get("anomaly_type") or "").strip().upper())

    payload = "|".join(parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]

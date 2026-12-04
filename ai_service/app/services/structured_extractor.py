"""Deterministic, page-grounded structured procurement requirement extraction."""

import re

from app.schemas.document import (
    ExtractedProductField,
    IndianStandardCitation,
    MissingOrAmbiguousItem,
    PageExtraction,
    QuantityItem,
    RequirementEvidenceItem,
    StructuredProcurementOutput,
    TechnicalSpecItem,
)

# Regex matching Indian Standards references like:
# IS 10322 (Part 5/Sec 3): 2012, IS/IEC 60529: 2001, IS 269:2015, IS 8034
IS_STANDARD_REGEX = re.compile(
    r"\b(IS(?:\s*/\s*IEC)?\s+\d{2,6}(?:\s*\([^)]+\))?(?:\s*:\s*\d{4})?)\b",
    re.IGNORECASE,
)

PRODUCT_LABEL_PATTERNS = [
    re.compile(r"(?:PROCUREMENT ITEM|TENDER ITEM|NAME OF WORK|ITEM DESCRIPTION|PRODUCT NAME)\s*[:\-\n]\s*([^\n]{4,140})", re.IGNORECASE),
    re.compile(r"\b(?:Product Name|Equipment Name|Item Title)\s+([^\n]{4,140})", re.IGNORECASE),
    re.compile(r"(?:Supply(?:,?\s*installation)?(?:\s*and\s*commissioning)?\s+of)\s+([^\n.;]{4,120})", re.IGNORECASE),
]

SPEC_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Power / Capacity Rating", re.compile(r"\b(\d+(?:\.\d+)?)\s*(kW|MW|W|Watt|Watts|HP|kVA|MVA|VA)\b", re.IGNORECASE)),
    ("Voltage Rating", re.compile(r"\b(\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?)\s*(kV|V|Volt|Volts)\b", re.IGNORECASE)),
    ("Ingress Protection", re.compile(r"\b(IP\s*[0-6][0-9])\b", re.IGNORECASE)),
    ("Luminous Efficacy", re.compile(r"\b(\d+(?:\.\d+)?)\s*(lm/W|lumens/watt)\b", re.IGNORECASE)),
    ("Surge Protection", re.compile(r"\b(\d+(?:\.\d+)?)\s*(kV)\s*(?:surge|SPD)\b", re.IGNORECASE)),
    ("Compressive Strength / Pressure", re.compile(r"\b(\d+(?:\.\d+)?)\s*(MPa|N/mm2|kg/cm2|PN\s*\d+)\b", re.IGNORECASE)),
    ("Steel / Material Grade", re.compile(r"\b(Fe\s*\d{3}[A-Z]?|OPC\s*(?:33|43|53)|PE-?(?:63|80|100)|SS\s*\d{3}|XLPE)\b", re.IGNORECASE)),
    ("Frequency", re.compile(r"\b(\d+(?:\.\d+)?)\s*(Hz)\b", re.IGNORECASE)),
    ("Temperature Range", re.compile(r"(-?\d+\s*°?\s*C\s*(?:to|-)\s*\+?\d+\s*°?\s*C)", re.IGNORECASE)),
]

QUANTITY_PATTERN = re.compile(
    r"\b(\d[\d,]*(?:\.\d+)?)\s+(Nos\.?|Units?|Sets?|MT|Tons?|Tonnes?|kg|km|Meters?|Metres?|Bags?|Lots?|Pieces?|Pcs)\b",
    re.IGNORECASE,
)


def _split_lines_and_sentences(text: str) -> list[str]:
    """Split a page into clean candidate lines/clauses without crossing page boundaries."""
    raw_segments = re.split(r"(?:\n+|(?<=[.;])\s+)", text)
    cleaned: list[str] = []
    for seg in raw_segments:
        s = re.sub(r"\s+", " ", seg).strip()
        if len(s) >= 8:
            cleaned.append(s)
    return cleaned


def _clip_excerpt(text: str, limit: int = 240) -> str:
    s = re.sub(r"\s+", " ", text).strip()
    return s if len(s) <= limit else s[: limit - 3].rstrip() + "..."


def _normalize_is_code(raw_code: str) -> tuple[str, str | None, str | None]:
    collapsed = re.sub(r"\s+", " ", raw_code).strip()
    collapsed = re.sub(r"\s*:\s*", ":", collapsed)
    year_match = re.search(r":(\d{4})$", collapsed)
    year = year_match.group(1) if year_match else None
    part_match = re.search(r"\(([^)]+)\)", collapsed)
    part_section = part_match.group(1).strip() if part_match else None
    normalized = collapsed.upper().replace("PART", "Part").replace("SEC", "Sec")
    return normalized, year, part_section


def extract_structured_procurement(
    pages: list[PageExtraction],
    fallback_title: str | None = None,
) -> StructuredProcurementOutput:
    """
    Deterministically extract structured procurement fields from page-indexed text.
    Every non-missing item preserves source_page and verbatim supporting_text.
    """
    product_field = ExtractedProductField(value=None, confidence=0.0, uncertain=True)
    tech_specs: list[TechnicalSpecItem] = []
    is_citations: list[IndianStandardCitation] = []
    testing_reqs: list[RequirementEvidenceItem] = []
    cert_reqs: list[RequirementEvidenceItem] = []
    safety_reqs: list[RequirementEvidenceItem] = []
    install_reqs: list[RequirementEvidenceItem] = []
    quantities: list[QuantityItem] = []

    seen_specs: set[tuple[str, str, int]] = set()
    seen_is: set[tuple[str, int]] = set()
    seen_reqs: set[tuple[str, str, int]] = set()
    seen_qty: set[tuple[str, str, int]] = set()

    for page in pages:
        if page.status != "extracted" or not page.text:
            continue

        page_num = page.page_number

        # 1. Product / equipment name (prefer complete untruncated matches across pages)
        if product_field.value is None or product_field.uncertain:
            for idx, pattern in enumerate(PRODUCT_LABEL_PATTERNS):
                m = pattern.search(page.text)
                if m:
                    raw_val = re.sub(r"\s+", " ", m.group(1)).strip()
                    is_truncated = raw_val.endswith("...") or raw_val.endswith("…")
                    candidate = raw_val.strip(" :-.").rstrip("…")
                    candidate = re.sub(r"\s+\d{1,3}%\s+(?:High|Medium|Low)$", "", candidate, flags=re.IGNORECASE).strip()
                    if len(candidate) >= 4 and not candidate.lower().startswith("not specified"):
                        conf = 0.55 if is_truncated else (0.9 if idx == 0 else 0.72)
                        is_uncertain = is_truncated or idx > 0
                        if product_field.value is None or (product_field.uncertain and not is_uncertain) or conf > product_field.confidence:
                            product_field = ExtractedProductField(
                                value=candidate[:140],
                                confidence=conf,
                                uncertain=is_uncertain,
                                source_page=page_num,
                                supporting_text=_clip_excerpt(m.group(0)),
                            )
                        if not is_uncertain:
                            break

        segments = _split_lines_and_sentences(page.text)

        for seg in segments:
            lower = seg.lower()

            # 2. Indian Standards citations
            for m in IS_STANDARD_REGEX.finditer(seg):
                raw_std = m.group(1).strip()
                norm_code, year, part_sec = _normalize_is_code(raw_std)
                key = (norm_code, page_num)
                if key not in seen_is:
                    seen_is.add(key)
                    is_citations.append(
                        IndianStandardCitation(
                            standard_number=re.sub(r"\s+", " ", raw_std),
                            normalized_code=norm_code,
                            year=year,
                            part_section=part_sec,
                            source_page=page_num,
                            supporting_text=_clip_excerpt(seg),
                        )
                    )

            # 3. Technical specifications
            for param_name, spec_regex in SPEC_PATTERNS:
                for m in spec_regex.finditer(seg):
                    val = m.group(1).strip()
                    unit = m.group(2).strip() if m.lastindex and m.lastindex >= 2 else None
                    spec_key = (param_name, f"{val}{unit or ''}", page_num)
                    if spec_key not in seen_specs and len(tech_specs) < 40:
                        seen_specs.add(spec_key)
                        tech_specs.append(
                            TechnicalSpecItem(
                                parameter=param_name,
                                value=val,
                                unit=unit,
                                source_page=page_num,
                                supporting_text=_clip_excerpt(seg),
                            )
                        )

            # 4. Quantities and units
            for m in QUANTITY_PATTERN.finditer(seg):
                qty, unit = m.group(1).strip(), m.group(2).strip()
                qkey = (qty, unit.lower(), page_num)
                if qkey not in seen_qty and len(quantities) < 25:
                    seen_qty.add(qkey)
                    quantities.append(
                        QuantityItem(
                            quantity=qty,
                            unit=unit,
                            context=_clip_excerpt(seg, 120),
                            source_page=page_num,
                            supporting_text=_clip_excerpt(seg),
                        )
                    )

            # 5. Testing requirements
            if any(k in lower for k in ("type test", "routine test", "acceptance test", "nabl", "test report", "compressive", "hydrostatic", "photometric", "tensile")):
                rkey = ("testing", seg[:80].lower(), page_num)
                if rkey not in seen_reqs and len(testing_reqs) < 20:
                    seen_reqs.add(rkey)
                    std_match = IS_STANDARD_REGEX.search(seg)
                    testing_reqs.append(
                        RequirementEvidenceItem(
                            requirement=_clip_excerpt(seg, 180),
                            category="Testing",
                            standard_ref=std_match.group(1).strip() if std_match else None,
                            source_page=page_num,
                            supporting_text=_clip_excerpt(seg),
                        )
                    )

            # 6. Certification requirements
            if any(k in lower for k in ("bis", "isi mark", "crs", "cml", "qco", "quality control order", "bee star", "almm", "meity", "dpiit")):
                rkey = ("certification", seg[:80].lower(), page_num)
                if rkey not in seen_reqs and len(cert_reqs) < 20:
                    seen_reqs.add(rkey)
                    scheme = "BIS CRS" if "crs" in lower else ("BEE Star" if "bee" in lower else ("BIS ISI Scheme-I" if ("isi" in lower or "cml" in lower or "qco" in lower) else "BIS/Statutory"))
                    authority = "MeitY" if "meity" in lower else ("BEE" if "bee" in lower else ("DPIIT" if "dpiit" in lower else None))
                    cert_reqs.append(
                        RequirementEvidenceItem(
                            requirement=_clip_excerpt(seg, 180),
                            category="Certification",
                            scheme=scheme,
                            authority=authority,
                            source_page=page_num,
                            supporting_text=_clip_excerpt(seg),
                        )
                    )

            # 7. Safety requirements
            if any(k in lower for k in ("safety", "surge", "earthing", "insulation", "overload", "fire", "shock", "ip65", "ip66", "ip68")):
                rkey = ("safety", seg[:80].lower(), page_num)
                if rkey not in seen_reqs and len(safety_reqs) < 20:
                    seen_reqs.add(rkey)
                    safety_reqs.append(
                        RequirementEvidenceItem(
                            requirement=_clip_excerpt(seg, 180),
                            category="Safety",
                            source_page=page_num,
                            supporting_text=_clip_excerpt(seg),
                        )
                    )

            # 8. Installation requirements
            if any(k in lower for k in ("installation", "commissioning", "erection", "pole mounting", "laying", "jointing", "workmanship")):
                rkey = ("installation", seg[:80].lower(), page_num)
                if rkey not in seen_reqs and len(install_reqs) < 20:
                    seen_reqs.add(rkey)
                    install_reqs.append(
                        RequirementEvidenceItem(
                            requirement=_clip_excerpt(seg, 180),
                            category="Installation",
                            source_page=page_num,
                            supporting_text=_clip_excerpt(seg),
                        )
                    )

    if product_field.value is None and fallback_title and fallback_title.strip():
        product_field = ExtractedProductField(
            value=fallback_title.strip()[:140],
            confidence=0.35,
            uncertain=True,
            source_page=None,
            supporting_text="Derived from user-supplied filename/title; not explicitly matched in document text.",
        )

    # 9. Ambiguous or missing requirements audit (only flag what is genuinely absent)
    missing: list[MissingOrAmbiguousItem] = []
    if product_field.value is None or product_field.uncertain:
        missing.append(
            MissingOrAmbiguousItem(
                field="product_name",
                severity="MEDIUM",
                reason="Product/equipment title could not be extracted with high certainty from explicit tender headings.",
                source_page=product_field.source_page,
            )
        )
    if not is_citations:
        missing.append(
            MissingOrAmbiguousItem(
                field="indian_standards",
                severity="HIGH",
                reason="No explicit BIS/Indian Standard reference numbers (e.g., IS xxxx) were detected in extractable PDF text.",
            )
        )
    if not testing_reqs:
        missing.append(
            MissingOrAmbiguousItem(
                field="testing_requirements",
                severity="HIGH",
                reason="No explicit laboratory type, routine, or acceptance testing requirements were detected.",
            )
        )
    if not cert_reqs:
        missing.append(
            MissingOrAmbiguousItem(
                field="certification_requirements",
                severity="HIGH",
                reason="No explicit BIS ISI/CRS/QCO or BEE statutory certification clauses were detected.",
            )
        )
    if not quantities:
        missing.append(
            MissingOrAmbiguousItem(
                field="quantities_and_units",
                severity="LOW",
                reason="No explicit numeric quantities with procurement units (Nos, MT, Sets, km) were detected.",
            )
        )

    return StructuredProcurementOutput(
        product_name=product_field,
        technical_specifications=tech_specs,
        indian_standards=is_citations,
        testing_requirements=testing_reqs,
        certification_requirements=cert_reqs,
        safety_requirements=safety_reqs,
        installation_requirements=install_reqs,
        quantities_and_units=quantities,
        ambiguous_or_missing_requirements=missing,
    )

from __future__ import annotations

import re
from pathlib import Path
from typing import ClassVar

from .domain import FinancialValue
from .normalization import normalize_line_item, parse_number

# Currency and restatement markers are matched against every candidate line, so
# they are compiled once here instead of on each row.
_CELL = r"(?:[-−]?[$€£]?\(?\d[\d,]*(?:\.\d+)?%?\)?|[-−—–]|n/?a|not available)"
_LINE_PATTERN = re.compile(
    rf"^\s*([A-Za-z][A-Za-z ,.'&/()†‡*–—-]{{2,90}}?)\s+((?:[$€£]\s*)?{_CELL}(?:\s+.*)?)\s*$",
    re.IGNORECASE,
)
_CELL_PATTERN = re.compile(rf"(?:[$€£]\s*)?{_CELL}(?=\s|$)", re.IGNORECASE)
_NOTE_PATTERN = re.compile(r"\bnotes?\b", re.IGNORECASE)
_EUR_PATTERN = re.compile(r"\bEUR\b", re.IGNORECASE)
_GBP_PATTERN = re.compile(r"\bGBP\b", re.IGNORECASE)
_USD_PATTERN = re.compile(r"\bUSD\b", re.IGNORECASE)
_RESTATED_PATTERN = re.compile(r"restated", re.IGNORECASE)

# Statement-scale tokens as they actually appear in filing headers: "in thousands",
# "amounts in $ millions", "millions of dollars", "(000s)", "in 000's", "US$ mm".
# The old pattern only recognised "in|amounts in thousands|millions|billions", so
# "(000s)" and "in $ thousands" fell through and a "thousands" table was read as
# dollars — every absolute-amount threshold rule then mis-scales by 1000x while
# ratio rules look fine.
_SCALE_TOKENS = {
    "thousand": "thousand", "thousands": "thousands", "000s": "thousands", "000": "thousands",
    "million": "million", "millions": "millions", "mn": "millions", "mm": "millions",
    "billion": "billion", "billions": "billions", "bn": "billions",
}
# The numeric-looking alternatives must not match the digit triple inside an
# ordinary amount: "1,000" / "5,000" / "1,000,000" are values, not a "thousands"
# declaration, and reading them as one scaled their row by 1000x.
_SCALE_PATTERN = re.compile(
    r"(?<![0-9.,])(thousands?|millions?|billions?|000s|000|mn|mm|bn)\b", re.IGNORECASE
)


class DocumentParser:
    """Extracts page text, sections, and conservative line-item candidates.

    Native PDF text is preferred. OCR is intentionally an explicit fallback so
    low-quality OCR cannot silently become high-confidence financial evidence.
    """
    SECTION_PATTERNS: ClassVar[dict[str, str]] = {"balance_sheet":r"balance sheets?|statement of financial position","income_statement":r"statements? of (operations|income)","cash_flow":r"statements? of cash flows?","md&a":r"management.?s discussion","risk_factors":r"risk factors","auditor_report":r"report of independent"}

    def extract_pages(self,path:str|Path)->dict[int,str]:
        path=Path(path)
        if path.suffix.lower()==".txt": return {1:path.read_text(encoding="utf-8")}
        try:
            import pymupdf as fitz
        except ImportError as exc: raise RuntimeError("PDF support requires PyMuPDF; install project dependencies.") from exc
        with fitz.open(path) as doc:
            return {i + 1: page.get_text("text") for i, page in enumerate(doc)}

    def aligned_tables(self, path, pages):
        """Recover table candidates without replacing the original page evidence."""
        import pymupdf

        candidates = {}
        with pymupdf.open(path) as doc:
            for number, raw in pages.items():
                aligned = self._page_text(doc[number - 1], raw)
                if aligned != raw:
                    candidates[number] = aligned
        return candidates

    @staticmethod
    def _page_text(page, raw) -> str:
        """Join isolated table cells only under aligned two-year coordinates."""
        if not re.search(r"(?m)^(?:19|20)\d\d\s*\n(?:19|20)\d\d$", raw):
            return raw
        lines = {}
        for x, y, right, _, text, *_ in page.get_text("words", sort=True):
            lines.setdefault(round(y, 1), []).append((x, right, text))
        columns = None
        recovered = 0
        result = []
        for y in sorted(lines):
            words = sorted(lines[y])
            tokens = [w[2] for w in words]
            years = [w for w in words if re.fullmatch(r"(?:19|20)\d\d", w[2])]
            label = normalize_line_item(" ".join(tokens[:-2])) if len(words) > 2 else None
            if not label and len(years) == 2 and [w[2] for w in years] == tokens[-2:]:
                if len(set(tokens[-2:])) != 2 or years[1][0] - years[0][1] <= 8:
                    return raw
                columns = years
            elif label:
                if not columns or any(
                    min(abs(cell[0] - col[0]), abs(cell[1] - col[1])) > 5
                    for cell, col in zip(words[-2:], columns)
                ):
                    return raw
                recovered += 1
            result.append(" ".join(tokens))
        return "\n".join(result) if recovered else raw

    def identify_sections(self,pages:dict[int,str])->dict[str,list[int]]:
        found={k:[] for k in self.SECTION_PATTERNS}
        for page,text in pages.items():
            for name,pat in self.SECTION_PATTERNS.items():
                if re.search(pat,text,re.IGNORECASE):found[name].append(page)
        return found

    def extract_values(self,pages:dict[int,str],document:str,default_year:int,currency="USD",scale=None)->list[FinancialValue]:
        out=[]
        # A financial row has a label followed by values.  Capture the complete
        # label (including commas and "net") and postpone value selection until
        # the table's local column header is known.  Page-global year zip mapping
        # misread note numbers as values and unrelated narrative years as columns.
        for page,text in pages.items():
            lines=text.splitlines()
            header=" ".join(lines[:15])
            detected_currency="EUR" if "€" in text or _EUR_PATTERN.search(header) else "GBP" if "£" in text or _GBP_PATTERN.search(header) else "USD" if "$" in text or _USD_PATTERN.search(header) else currency
            scale_match=_SCALE_PATTERN.search(header)
            detected_scale=_SCALE_TOKENS.get(scale_match.group(1).lower()) if scale_match else scale
            statement=next((name for name,pat in self.SECTION_PATTERNS.items() if name in {"balance_sheet","income_statement","cash_flow"} and re.search(pat,header,re.IGNORECASE)),"unknown")
            active_years: list[int] = []
            active_context = ""
            has_notes = False
            for line_number, line in enumerate(lines):
                m = _LINE_PATTERN.match(line)
                key = normalize_line_item(m.group(1)) if m else None
                if not key:
                    header_years = [int(y) for y in re.findall(r"\b(?:19|20)\d{2}\b", line)]
                    if len(header_years) >= 2 and len(set(header_years)) == len(header_years):
                        active_years = header_years
                        has_notes = bool(_NOTE_PATTERN.search(line))
                        active_context = " ".join(lines[max(0, line_number - 3):line_number + 1])
                    continue

                # Preserve empty-cell markers before removing the Note column. A
                # blank with no marker cannot safely be assigned to either year.
                mapped_years = active_years or [default_year]
                row = m.group(2)
                raws = _CELL_PATTERN.findall(row)
                ambiguous = (
                    len(raws) != len(mapped_years) + int(has_notes)
                    or bool(_CELL_PATTERN.sub("", row).strip())
                )
                values = [""] * len(mapped_years) if ambiguous else raws[int(has_notes):]
                context = f"{active_context} {line}"
                local_currency="EUR" if "€" in context or _EUR_PATTERN.search(context) else "GBP" if "£" in context or _GBP_PATTERN.search(context) else detected_currency
                local_scale_match=_SCALE_PATTERN.search(context)
                local_scale=_SCALE_TOKENS.get(local_scale_match.group(1).lower()) if local_scale_match else detected_scale
                for raw,year in zip(values,mapped_years):
                    value=parse_number(raw,local_scale)
                    out.append(FinancialValue(key,value,year,statement,currency=local_currency,document=document,page=page,source_text=line.strip(),confidence=.8 if statement!="unknown" else .65,restated=bool(_RESTATED_PATTERN.search(context))))
        return out

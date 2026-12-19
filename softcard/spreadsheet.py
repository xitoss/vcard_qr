"""A small .xlsx file: one sheet, a bold first row, and every cell is text.

Text cells keep phone numbers as they are (+880…, 017…), and nothing that a
visitor typed can run as a formula, which is what happens with CSV files.
"""

import io
import zipfile
from typing import Iterable, List, Sequence
from xml.sax.saxutils import escape

MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml."
_PARTS = {
    "[Content_Types].xml":
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="%ssheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="%sworksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="%sstyles+xml"/></Types>' % (_TYPE, _TYPE, _TYPE),
    "_rels/.rels":
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="%s/officeDocument" Target="xl/workbook.xml"/></Relationships>' % _REL,
    "xl/_rels/workbook.xml.rels":
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="%s/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="%s/styles" Target="styles.xml"/></Relationships>' % (_REL, _REL),
    # Style 0: text; style 1: bold text; both wrap. 49 is the "Text" number format.
    "xl/styles.xml":
        '<styleSheet xmlns="%s"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
        '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
        '<borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="2">'
        '<xf numFmtId="49" fontId="0" applyNumberFormat="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>'
        '<xf numFmtId="49" fontId="1" applyNumberFormat="1" applyFont="1"/></cellXfs></styleSheet>' % _MAIN,
}


def _row(number: int, cells: Iterable[str], style: int) -> str:
    return '<row r="%d">%s</row>' % (number, "".join(
        '<c r="%s%d" t="inlineStr" s="%d"><is><t xml:space="preserve">%s</t></is></c>' % (chr(65 + i), number, style, escape(text))
        for i, text in enumerate(cells)))


def xlsx(title: str, columns: Sequence, rows: Iterable[Sequence[str]]) -> bytes:
    """columns: (heading, width in characters), at most 26."""
    sheet: List[str] = [_HEAD, '<worksheet xmlns="%s"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" '
                        'activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>' % _MAIN]
    sheet += ['<col min="%d" max="%d" width="%d" customWidth="1"/>' % (i, i, width) for i, (_, width) in enumerate(columns, 1)]
    sheet += ["</cols><sheetData>", _row(1, [c[0] for c in columns], 1)]
    sheet += [_row(n, cells, 0) for n, cells in enumerate(rows, 2)]
    sheet.append("</sheetData></worksheet>")
    book = ('<workbook xmlns="%s" xmlns:r="%s"><sheets><sheet name="%s" sheetId="1" r:id="rId1"/></sheets></workbook>'
            % (_MAIN, _REL, escape(title, {'"': "&quot;"})))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in _PARTS.items():
            z.writestr(name, _HEAD + text)
        z.writestr("xl/workbook.xml", _HEAD + book)
        z.writestr("xl/worksheets/sheet1.xml", "".join(sheet))
    return out.getvalue()

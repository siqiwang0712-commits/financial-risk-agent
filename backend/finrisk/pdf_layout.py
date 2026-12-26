"""Paginated text-only PDF layout. No raster decoding, HTML, remote assets or scripts."""

import re
from functools import lru_cache

import pymupdf as pdf

INK = (0.07, 0.24, 0.20)
PAPER = (1, 1, 1)
TINT = (0.93, 0.96, 0.94)
LEFT, RIGHT, BOTTOM = 46, 549, 788


@lru_cache(maxsize=512)
def width(char, font):
    if ord(char) > 255:
        return 1
    return pdf.get_text_length(char, fontname=font, fontsize=1)


def lines(text, points, size, font):
    """Measure the built-in Latin and full-width runs, breaking long locators too."""
    line = ""
    used = 0
    for token in re.findall(r"[!-~]+|[^!-~]", " ".join(str(text).split())):
        length = sum(width(c, font) for c in token) * size
        if line and used + length > points:
            yield line.rstrip()
            line, used = "", 0
        if not line and token == " ":
            continue
        for c in token:
            step = width(c, font) * size
            if line and used + step > points:
                yield line
                line, used = "", 0
            line += c
            used += step
    yield line


class Report:
    def __init__(self, title, header, footer):
        self.doc = pdf.open()
        self.doc.set_metadata({"title": title, "author": "FinRisk-Agent"})
        self.header, self.footer = header, footer
        self.new_page()

    def new_page(self):
        self.page = self.doc.new_page(width=595, height=842)
        self.draw(LEFT, 34, self.header, 9, "hebo")
        self.draw(LEFT, 816, self.footer, 8)
        self.draw(525, 816, str(len(self.doc)), 8)
        self.page.draw_line((LEFT, 44), (RIGHT, 44), color=INK, width=0.7)
        self.y = 60

    def draw(self, x, y, text, size, font="helv", color=INK):
        for run in re.findall(r"[\x20-\xff]+|[^\x20-\xff]+", text):
            face = "china-s" if ord(run[0]) > 255 else font
            self.page.insert_text(
                (x, y), run, fontsize=size, fontname=face, color=color
            )
            x += size * sum(width(c, font) for c in run)

    def space(self, height):
        if self.y + height > BOTTOM:
            self.new_page()

    def put(self, text, size=10):
        font = "hebo" if size > 12 else "helv"
        if size > 12:
            self.space(size * 1.5 + 42)
            self.y += 6
        for line in lines(text, RIGHT - LEFT, size, font):
            self.space(size * 1.4)
            self.draw(LEFT, self.y + size, line, size, font)
            self.y += size * 1.4
        self.y += 5

    def table(self, rows, widths):
        def cells(row, font):
            return [
                list(lines(v, w - 10, 8, font))
                for v, w in zip(row, widths, strict=True)
            ]

        def paint(block, font, fill, ink):
            height = max(map(len, block)) * 11 + 8
            x = LEFT
            self.page.draw_rect(
                (x, self.y, x + sum(widths), self.y + height), color=None, fill=fill
            )
            for column, w in zip(block, widths, strict=True):
                for i, line in enumerate(column):
                    self.draw(x + 5, self.y + 12 + 11 * i, line, 8, font, ink)
                x += w
            self.y += height

        header = cells(rows[0], "hebo")
        self.space(55 + 11 * max(map(len, header)))
        paint(header, "hebo", INK, PAPER)
        for i, row in enumerate(rows[1:]):
            block = cells(row, "helv")
            while length := max(map(len, block)):
                count = int((BOTTOM - self.y - 8) // 11)
                if count < min(4, length):
                    self.new_page()
                    paint(header, "hebo", INK, PAPER)
                    continue
                paint([c[:count] for c in block], "helv", PAPER if i % 2 else TINT, INK)
                block = [c[count:] for c in block]
        self.y += 8

    def finish(self):
        with self.doc:
            return self.doc.tobytes(garbage=3, deflate=True)

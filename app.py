def texto_en_rect(page: fitz.Page, r: fitz.Rect) -> str:
    palabras = page.get_text("words")
    dentro = []
    for x0, y0, x1, y1, palabra, *_ in palabras:
        if fitz.Rect(x0, y0, x1, y1).intersects(r):
            dentro.append(palabra)
    return " ".join(dentro)

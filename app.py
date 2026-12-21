import io
import re
import fitz  # pymupdf
import streamlit as st
from pypdf import PdfReader, PdfWriter

st.set_page_config(page_title="Editor de PDF - Streamlit", page_icon="📄", layout="wide")
st.title("📄 Editor de PDF con Python y Streamlit")

def parse_page_ranges(expr: str, total_pages: int) -> list[int]:
    if not expr.strip():
        return []
    indices = []
    for part in expr.split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
            m = re.fullmatch(r"(\d+)\s*-\s*(\d+)", token)
            if not m:
                raise ValueError(f"Rango inválido: '{token}'")
            a, b = int(m.group(1)), int(m.group(2))
            if a < 1 or b > total_pages or a > b:
                raise ValueError(f"Rango fuera de límites: '{token}'")
            indices.extend(range(a - 1, b))
        else:
            if not token.isdigit():
                raise ValueError(f"Página inválida: '{token}'")
            p = int(token)
            if p < 1 or p > total_pages:
                raise ValueError(f"Página fuera de límites: {p}")
            indices.append(p - 1)
    return indices

def writer_to_bytes(writer: PdfWriter) -> bytes:
    buf = io.BytesIO()
    writer.write(buf)
    buf.seek(0)
    return buf.getvalue()

modo = st.sidebar.radio(
    "Operación",
    [
        "Unir varios PDF",
        "Extraer páginas",
        "Rotar páginas",
        "Reordenar páginas",
        "Eliminar páginas",
        "Tapar/redactar texto",
        "Reemplazar texto (PDF digital)",
    ],
)
salida = st.sidebar.text_input("Nombre del archivo de salida", value="XANDER.pdf")
if not salida.lower().endswith(".pdf"):
    salida += ".pdf"

if modo == "Unir varios PDF":
    files = st.file_uploader("Sube 2 o más PDF", type=["pdf"], accept_multiple_files=True)
    if files and len(files) >= 2 and st.button("Generar PDF unido", type="primary"):
        writer = PdfWriter()
        for f in files:
            for page in PdfReader(io.BytesIO(f.getvalue())).pages:
                writer.add_page(page)
        st.download_button("⬇️ Descargar", writer_to_bytes(writer), file_name=salida, mime="application/pdf")

elif modo in ("Tapar/redactar texto", "Reemplazar texto (PDF digital)"):
    uploaded = st.file_uploader("Sube un PDF", type=["pdf"])
    if uploaded:
        buscar = st.text_input("Texto a buscar")
        reemplazo = ""
        color_tapar = (0, 0, 0)
        if modo == "Reemplazar texto (PDF digital)":
            reemplazo = st.text_input("Texto nuevo")
        else:
            estilo = st.selectbox("Color de cobertura", ["Negro", "Blanco"])
            color_tapar = (0, 0, 0) if estilo == "Negro" else (1, 1, 1)

        if st.button("Aplicar cambios", type="primary") and buscar:
            doc = fitz.open(stream=uploaded.getvalue(), filetype="pdf")
            coincidencias = 0
            for page in doc:
                rects = page.search_for(buscar)
                coincidencias += len(rects)
                for r in rects:
                    if modo == "Tapar/redactar texto":
                        page.add_redact_annot(r, fill=color_tapar)
                    else:
                        page.add_redact_annot(r, text=reemplazo, fontsize=10, fill=(1, 1, 1))
                page.apply_redactions()

            out = io.BytesIO()
            doc.save(out)
            doc.close()
            st.info(f"Coincidencias procesadas: {coincidencias}")
            if coincidencias == 0:
                st.warning("No se encontró texto seleccionable. Si es escaneado, requiere OCR previo.")
            st.download_button("⬇️ Descargar PDF editado", out.getvalue(), file_name=salida, mime="application/pdf")

else:
    uploaded = st.file_uploader("Sube un PDF", type=["pdf"])
    if uploaded:
        reader = PdfReader(io.BytesIO(uploaded.getvalue()))
        total = len(reader.pages)
        st.caption(f"Total de páginas: {total}")
        if modo == "Extraer páginas":
            expr = st.text_input("Páginas (ej. 1, 3-5)", value="1")
            if st.button("Extraer", type="primary"):
                idxs = parse_page_ranges(expr, total)
                writer = PdfWriter()
                for i in idxs:
                    writer.add_page(reader.pages[i])
                st.download_button("⬇️ Descargar", writer_to_bytes(writer), file_name=salida, mime="application/pdf")
        elif modo == "Rotar páginas":
            angle = st.selectbox("Ángulo", [90, 180, 270])
            expr = st.text_input("Páginas (vacío = todas)", value="")
            if st.button("Rotar", type="primary"):
                targets = set(range(total)) if not expr.strip() else set(parse_page_ranges(expr, total))
                writer = PdfWriter()
                for i, p in enumerate(reader.pages):
                    if i in targets:
                        p.rotate(angle)
                    writer.add_page(p)
                st.download_button("⬇️ Descargar", writer_to_bytes(writer), file_name=salida, mime="application/pdf")
        elif modo == "Reordenar páginas":
            orden = st.text_area("Nuevo orden", value=", ".join(str(i) for i in range(1, total + 1)))
            if st.button("Reordenar", type="primary"):
                idxs = [int(x.strip()) - 1 for x in orden.split(",") if x.strip()]
                writer = PdfWriter()
                for i in idxs:
                    writer.add_page(reader.pages[i])
                st.download_button("⬇️ Descargar", writer_to_bytes(writer), file_name=salida, mime="application/pdf")
        elif modo == "Eliminar páginas":
            expr = st.text_input("Páginas a eliminar (ej. 2, 6-7)", value="")
            if st.button("Eliminar", type="primary"):
                rm = set(parse_page_ranges(expr, total))
                writer = PdfWriter()
                for i, p in enumerate(reader.pages):
                    if i not in rm:
                        writer.add_page(p)
                st.download_button("⬇️ Descargar", writer_to_bytes(writer), file_name=salida, mime="application/pdf")

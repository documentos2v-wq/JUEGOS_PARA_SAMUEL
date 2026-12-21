import io
import re
import streamlit as st
from pypdf import PdfReader, PdfWriter

st.set_page_config(page_title="Editor de PDF - Streamlit", page_icon="📄", layout="wide")
st.title("📄 Editor de PDF con Python y Streamlit")
st.caption("Une, extrae, rota, reordena o elimina páginas sin salir del navegador.")


def parse_page_ranges(expr: str, total_pages: int) -> list[int]:
    """Convierte expresiones como '1, 3-5, 8' en índices 0-based validados."""
    if not expr.strip():
        return []
    indices: list[int] = []
    for part in expr.split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
            match = re.fullmatch(r"(\d+)\s*-\s*(\d+)", token)
            if not match:
                raise ValueError(f"Rango inválido: '{token}'")
            start, end = int(match.group(1)), int(match.group(2))
            if start < 1 or end > total_pages or start > end:
                raise ValueError(f"Rango fuera de límites (1-{total_pages}): '{token}'")
            indices.extend(range(start - 1, end))
        else:
            if not token.isdigit():
                raise ValueError(f"Número de página inválido: '{token}'")
            page = int(token)
            if page < 1 or page > total_pages:
                raise ValueError(f"Página fuera de límites (1-{total_pages}): {page}")
            indices.append(page - 1)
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
    ],
)

output_name = st.sidebar.text_input("Nombre del archivo de salida", value="XANDER.pdf")
if not output_name.lower().endswith(".pdf"):
    output_name += ".pdf"

if modo == "Unir varios PDF":
    files = st.file_uploader("Sube 2 o más PDF en el orden deseado", type=["pdf"], accept_multiple_files=True)
    if files and len(files) >= 2:
        st.write("Archivos cargados:")
        for i, f in enumerate(files, start=1):
            st.write(f"{i}. {f.name}")

        if st.button("Generar PDF unido", type="primary"):
            writer = PdfWriter()
            for f in files:
                reader = PdfReader(io.BytesIO(f.getvalue()))
                for page in reader.pages:
                    writer.add_page(page)

            data = writer_to_bytes(writer)
            st.success(f"Listo: se unieron {len(files)} archivos ({len(writer.pages)} páginas).")
            st.download_button("⬇️ Descargar PDF unido", data=data, file_name=output_name, mime="application/pdf")
    elif files:
        st.info("Sube al menos 2 archivos PDF para unirlos.")

else:
    uploaded = st.file_uploader("Sube un archivo PDF", type=["pdf"], accept_multiple_files=False)
    if uploaded:
        reader = PdfReader(io.BytesIO(uploaded.getvalue()))
        total = len(reader.pages)
        st.info(f"Archivo: **{uploaded.name}** — Total de páginas: **{total}**")

        if modo == "Extraer páginas":
            expr = st.text_input("Páginas a extraer (ej. 1, 3-5, 9)", value="1")
            if st.button("Extraer", type="primary"):
                try:
                    idxs = parse_page_ranges(expr, total)
                    writer = PdfWriter()
                    for idx in idxs:
                        writer.add_page(reader.pages[idx])
                    data = writer_to_bytes(writer)
                    st.success(f"Extraídas {len(idxs)} páginas.")
                    st.download_button("⬇️ Descargar extracción", data=data, file_name=output_name, mime="application/pdf")
                except ValueError as e:
                    st.error(str(e))

        elif modo == "Rotar páginas":
            angle = st.selectbox("Ángulo de rotación horario", [90, 180, 270])
            scope = st.radio("Aplicar a", ["Todas las páginas", "Solo rango"], horizontal=True)
            expr = ""
            if scope == "Solo rango":
                expr = st.text_input("Páginas a rotar (ej. 1, 2-4)", value="1")

            if st.button("Aplicar rotación", type="primary"):
                try:
                    targets = set(range(total)) if scope == "Todas las páginas" else set(parse_page_ranges(expr, total))
                    writer = PdfWriter()
                    for idx, page in enumerate(reader.pages):
                        if idx in targets:
                            page.rotate(angle)
                        writer.add_page(page)
                    data = writer_to_bytes(writer)
                    st.success(f"Rotación de {angle}° aplicada a {len(targets)} página(s).")
                    st.download_button("⬇️ Descargar PDF rotado", data=data, file_name=output_name, mime="application/pdf")
                except ValueError as e:
                    st.error(str(e))

        elif modo == "Reordenar páginas":
            default_order = ", ".join(str(i) for i in range(1, total + 1))
            order_expr = st.text_area("Nuevo orden de páginas (separadas por coma)", value=default_order)
            if st.button("Guardar nuevo orden", type="primary"):
                try:
                    tokens = [t.strip() for t in order_expr.split(",") if t.strip()]
                    if len(tokens) != total:
                        raise ValueError(f"Debes indicar exactamente {total} páginas (recibidas: {len(tokens)}).")
                    new_order = []
                    for t in tokens:
                        if not t.isdigit():
                            raise ValueError(f"Valor inválido: '{t}'")
                        p = int(t)
                        if p < 1 or p > total:
                            raise ValueError(f"Página fuera de rango: {p}")
                        new_order.append(p - 1)
                    if set(new_order) != set(range(total)):
                        raise ValueError("No debe haber páginas duplicadas ni omitidas al reordenar.")

                    writer = PdfWriter()
                    for idx in new_order:
                        writer.add_page(reader.pages[idx])
                    data = writer_to_bytes(writer)
                    st.success("Orden actualizado.")
                    st.download_button("⬇️ Descargar PDF reordenado", data=data, file_name=output_name, mime="application/pdf")
                except ValueError as e:
                    st.error(str(e))

        elif modo == "Eliminar páginas":
            expr = st.text_input("Páginas a eliminar (ej. 2, 6-7)", value="")
            if st.button("Eliminar páginas", type="primary"):
                try:
                    to_remove = set(parse_page_ranges(expr, total))
                    if len(to_remove) >= total:
                        raise ValueError("No puedes eliminar todas las páginas del PDF.")
                    writer = PdfWriter()
                    for idx, page in enumerate(reader.pages):
                        if idx not in to_remove:
                            writer.add_page(page)
                    data = writer_to_bytes(writer)
                    st.success(f"Eliminadas {len(to_remove)} página(s). Quedan {len(writer.pages)}.")
                    st.download_button("⬇️ Descargar PDF editado", data=data, file_name=output_name, mime="application/pdf")
                except ValueError as e:
                    st.error(str(e))

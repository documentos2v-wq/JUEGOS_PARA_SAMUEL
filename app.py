import io
import re
import fitz
import streamlit as st

st.set_page_config(page_title="Editor PDF - Estilo Nitro", page_icon="📄", layout="wide")
st.title("📄 Editor de PDF (Streamlit)")
st.caption("Estructura de páginas, vista previa, corrección visual sobre hoja, sellos y redacción.")

def parse_ranges(expr: str, total: int) -> list[int]:
    if not expr.strip():
        return []
    out = []
    for part in expr.split(","):
        t = part.strip()
        if not t:
            continue
        if "-" in t:
            m = re.fullmatch(r"(\d+)\s*-\s*(\d+)", t)
            if not m:
                raise ValueError(f"Rango inválido: '{t}'")
            a, b = int(m.group(1)), int(m.group(2))
            if a < 1 or b > total or a > b:
                raise ValueError(f"Rango fuera de límites: '{t}'")
            out.extend(range(a - 1, b))
        else:
            if not t.isdigit():
                raise ValueError(f"Página inválida: '{t}'")
            p = int(t)
            if p < 1 or p > total:
                raise ValueError(f"Página fuera de límites: {p}")
            out.append(p - 1)
    return out

def render_page_png(doc: fitz.Document, page_idx: int, zoom: float = 1.2) -> bytes:
    page = doc[page_idx]
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    return pix.tobytes("png")

def hex_to_rgb01(hex_color: str) -> tuple[float, float, float]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

salida = st.sidebar.text_input("Archivo de salida", value="XANDER.pdf")
if not salida.lower().endswith(".pdf"):
    salida += ".pdf"

tab_edit, tab_merge, tab_pages = st.tabs(["✍️ Editar / Corregir hoja", "➕ Unir PDFs", "🗂️ Páginas"])

with tab_edit:
    uploaded = st.file_uploader("Sube un PDF", type=["pdf"], key="pdf_edit")
    if uploaded:
        doc = fitz.open(stream=uploaded.getvalue(), filetype="pdf")
        total = len(doc)

        col_prev, col_tools = st.columns([1.3, 1])
        with col_tools:
            page_num = st.number_input("Página", min_value=1, max_value=total, value=1)
            p_idx = page_num - 1

            accion = st.selectbox(
                "Herramienta",
                [
                    "Insertar / corregir texto (con parche)",
                    "Tapar dato (redacción definitiva)",
                    "Sello / marca de agua",
                ],
            )

            if accion == "Insertar / corregir texto (con parche)":
                st.caption("Coloca un parche del color del fondo y escribe el texto encima (en puntos PDF).")
                texto = st.text_input("Texto a escribir")
                x = st.number_input("X (izq)", min_value=0.0, value=72.0, step=5.0)
                y = st.number_input("Y (arriba)", min_value=0.0, value=72.0, step=5.0)
                w = st.number_input("Ancho parche", min_value=10.0, value=180.0, step=10.0)
                h = st.number_input("Alto parche", min_value=10.0, value=22.0, step=2.0)
                fontsize = st.slider("Tamaño letra", 6, 36, 11)
                parche_hex = st.color_picker("Color parche", "#FFFFFF")
                texto_hex = st.color_picker("Color texto", "#000000")

                if st.button("Aplicar en esta página", type="primary"):
                    page = doc[p_idx]
                    rect = fitz.Rect(x, y, x + w, y + h)
                    page.draw_rect(rect, color=None, fill=hex_to_rgb01(parche_hex))
                    page.insert_textbox(rect, texto, fontsize=fontsize, color=hex_to_rgb01(texto_hex))
                    st.session_state["edit_bytes"] = doc.tobytes()

            elif accion == "Tapar dato (redacción definitiva)":
                modo_red = st.radio("Modo", ["Buscar texto", "Por coordenadas"], horizontal=True)
                color_red = st.selectbox("Bloque", ["Negro", "Blanco"])
                fill_col = (0, 0, 0) if color_red == "Negro" else (1, 1, 1)
                if modo_red == "Buscar texto":
                    objetivo = st.text_input("Texto a ocultar")
                    if st.button("Redactar", type="primary") and objetivo:
                        page = doc[p_idx]
                        rects = page.search_for(objetivo)
                        for r in rects:
                            page.add_redact_annot(r, fill=fill_col)
                        page.apply_redactions()
                        st.info(f"Ocultadas {len(rects)} coincidencia(s).")
                        st.session_state["edit_bytes"] = doc.tobytes()
                else:
                    x = st.number_input("X", min_value=0.0, value=72.0, step=5.0, key="rx")
                    y = st.number_input("Y", min_value=0.0, value=72.0, step=5.0, key="ry")
                    w = st.number_input("Ancho", min_value=10.0, value=140.0, step=10.0, key="rw")
                    h = st.number_input("Alto", min_value=10.0, value=20.0, step=2.0, key="rh")
                    if st.button("Aplicar bloque", type="primary"):
                        page = doc[p_idx]
                        page.add_redact_annot(fitz.Rect(x, y, x + w, y + h), fill=fill_col)
                        page.apply_redactions()
                        st.session_state["edit_bytes"] = doc.tobytes()

            else:
                sello = st.text_input("Texto del sello", value="VISADO")
                opacidad = st.slider("Opacidad", 0.1, 0.9, 0.35)
                if st.button("Estampar sello en todas las páginas", type="primary"):
                    for page in doc:
                        r = page.rect
                        page.insert_text(
                            (r.width * 0.35, r.height * 0.5),
                            sello,
                            fontsize=42,
                            color=(0.8, 0.1, 0.1),
                            fill_opacity=opacidad,
                        )
                    st.session_state["edit_bytes"] = doc.tobytes()

            final_bytes = st.session_state.get("edit_bytes", uploaded.getvalue())
            st.download_button("⬇️ Descargar PDF editado", final_bytes, file_name=salida, mime="application/pdf")

        with col_prev:
            vis_doc = fitz.open(stream=st.session_state.get("edit_bytes", uploaded.getvalue()), filetype="pdf")
            st.image(render_page_png(vis_doc, min(p_idx, len(vis_doc) - 1)), use_container_width=True)
            vis_doc.close()
        doc.close()

with tab_merge:
    files = st.file_uploader("Sube 2 o más PDF", type=["pdf"], accept_multiple_files=True, key="pdf_merge")
    if files and len(files) >= 2 and st.button("Unir PDFs", type="primary"):
        out_doc = fitz.open()
        for f in files:
            src = fitz.open(stream=f.getvalue(), filetype="pdf")
            out_doc.insert_pdf(src)
            src.close()
        st.download_button("⬇️ Descargar unido", out_doc.tobytes(), file_name=salida, mime="application/pdf")
        out_doc.close()

with tab_pages:
    up_p = st.file_uploader("Sube un PDF", type=["pdf"], key="pdf_pages")
    if up_p:
        doc = fitz.open(stream=up_p.getvalue(), filetype="pdf")
        total = len(doc)
        st.write(f"Páginas: {total}")
        op = st.radio("Acción", ["Extraer", "Rotar", "Eliminar"], horizontal=True)
        expr = st.text_input("Páginas (ej. 1, 3-5)", value="1")
        angle = st.selectbox("Ángulo", [90, 180, 270]) if op == "Rotar" else 0
        if st.button("Procesar", type="primary"):
            idxs = parse_ranges(expr, total)
            if op == "Extraer":
                nd = fitz.open()
                for i in idxs:
                    nd.insert_pdf(doc, from_page=i, to_page=i)
                st.download_button("⬇️ Descargar", nd.tobytes(), file_name=salida, mime="application/pdf")
                nd.close()
            elif op == "Rotar":
                for i in idxs:
                    doc[i].set_rotation((doc[i].rotation + angle) % 360)
                st.download_button("⬇️ Descargar", doc.tobytes(), file_name=salida, mime="application/pdf")
            else:
                keep = [i for i in range(total) if i not in set(idxs)]
                nd = fitz.open()
                for i in keep:
                    nd.insert_pdf(doc, from_page=i, to_page=i)
                st.download_button("⬇️ Descargar", nd.tobytes(), file_name=salida, mime="application/pdf")
                nd.close()
        doc.close()

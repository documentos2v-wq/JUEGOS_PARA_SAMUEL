import base64
import io
from pathlib import Path
import fitz
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Editor PDF - Clic directo", page_icon="📄", layout="wide")
st.title("📄 Editor de PDF (clic sobre la hoja)")

_click_pdf = components.declare_component("click_pdf", path=str(Path(__file__).parent / "click_pdf"))

def hex_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

salida = st.sidebar.text_input("Archivo de salida", value="XANDER.pdf")
if not salida.lower().endswith(".pdf"):
    salida += ".pdf"

uploaded = st.file_uploader("Sube un PDF", type=["pdf"])
if uploaded:
    if st.session_state.get("pdf_name") != uploaded.name or st.session_state.get("pdf_size") != uploaded.size:
        st.session_state["pdf_bytes"] = uploaded.getvalue()
        st.session_state["pdf_name"] = uploaded.name
        st.session_state["pdf_size"] = uploaded.size
        st.session_state["sel"] = None

    doc = fitz.open(stream=st.session_state["pdf_bytes"], filetype="pdf")
    total = len(doc)

    col_hoja, col_panel = st.columns([1.6, 1])
    with col_panel:
        p_num = st.number_input("Página", min_value=1, max_value=total, value=1)
        page = doc[p_num - 1]
        rect_page = page.rect

        modo = st.radio("Al soltar el clic/arrastre", ["Reemplazar texto (parche + texto)", "Tapar dato (bloque)"])
        nuevo_texto = st.text_input("Texto nuevo", placeholder="Ej. 2,500.00") if modo.startswith("Reemplazar") else ""
        tam = st.slider("Tamaño de letra", 5, 24, 7)
        fondo = st.color_picker("Color del parche", "#FFFFFF")
        color_txt = st.color_picker("Color del texto", "#000000")

        sel = st.session_state.get("sel")
        if sel:
            st.caption(f"Selección: x={sel['x']:.2f}, y={sel['y']:.2f}, w={sel['w']:.2f}, h={sel['h']:.2f}")
            if st.button("Aplicar cambio en la selección", type="primary"):
                r = fitz.Rect(
                    sel["x"] * rect_page.width,
                    sel["y"] * rect_page.height,
                    (sel["x"] + sel["w"]) * rect_page.width,
                    (sel["y"] + sel["h"]) * rect_page.height,
                )
                page.draw_rect(r, color=None, fill=hex_rgb(fondo))
                if modo.startswith("Reemplazar") and nuevo_texto:
                    page.insert_textbox(r, nuevo_texto, fontsize=tam, color=hex_rgb(color_txt), align=fitz.TEXT_ALIGN_RIGHT)
                st.session_state["pdf_bytes"] = doc.tobytes()
                st.session_state["sel"] = None
                st.rerun()
        else:
            st.info("Haz clic o arrastra un rectángulo sobre el texto en la hoja de la izquierda.")

        st.download_button("⬇️ Descargar PDF editado", st.session_state["pdf_bytes"], file_name=salida, mime="application/pdf")

    with col_hoja:
        pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False)
        b64 = base64.b64encode(pix.tobytes("png")).decode()
        picked = _click_pdf(src=f"data:image/png;base64,{b64}", key=f"page_{p_num}_{len(st.session_state['pdf_bytes'])}")
        if isinstance(picked, dict) and "x" in picked:
            st.session_state["sel"] = picked

    doc.close()

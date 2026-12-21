import base64
from pathlib import Path
import fitz
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Editor PDF - Clic directo", page_icon="📄", layout="wide")
st.markdown("### 📄 Editor de PDF (clic y arrastre sobre la hoja)")

_click_pdf = components.declare_component("click_pdf", path=str(Path(__file__).parent / "click_pdf"))

def hex_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

salida = st.sidebar.text_input("Archivo de salida", value="XANDER.pdf")
if not salida.lower().endswith(".pdf"):
    salida += ".pdf"

uploaded = st.file_uploader("Sube un PDF", type=["pdf"])
if uploaded:
    file_sig = f"{uploaded.name}:{uploaded.size}"
    if st.session_state.get("file_sig") != file_sig:
        st.session_state["file_sig"] = file_sig
        st.session_state["pdf_bytes"] = uploaded.getvalue()
        st.session_state["sel"] = None
        st.session_state["version"] = 0

    doc = fitz.open(stream=st.session_state["pdf_bytes"], filetype="pdf")
    total = len(doc)

    c1, c2, c3, c4, c5 = st.columns([1, 1.4, 2.2, 1, 1.3])
    with c1:
        p_num = st.number_input("Página", min_value=1, max_value=total, value=1)
    with c2:
        modo = st.selectbox("Acción", ["Reemplazar (parche + texto)", "Tapar (bloque)"])
    with c3:
        nuevo_texto = st.text_input("Texto nuevo", placeholder="Ej. 2,500.00", disabled=modo.startswith("Tapar"))
    with c4:
        tam = st.number_input("Tamaño", min_value=5, max_value=30, value=7)
    with c5:
        zoom_pct = st.selectbox("Zoom hoja", [100, 140, 180, 220], index=1)

    page = doc[p_num - 1]
    rect_page = page.rect

    sel = st.session_state.get("sel")
    a1, a2, a3 = st.columns([1.4, 1.4, 1.4])
    with a1:
        alineacion = st.selectbox("Alineación", ["Derecha (montos)", "Izquierda (texto)"])
    with a2:
        aplicar = st.button("✅ Aplicar en selección", type="primary", disabled=not sel)
    with a3:
        st.download_button("⬇️ Descargar PDF", st.session_state["pdf_bytes"], file_name=salida, mime="application/pdf")

    if sel:
        st.caption(f"Selección activa — x:{sel['x']:.2f}, y:{sel['y']:.2f}, w:{sel['w']:.2f}, h:{sel['h']:.2f}")
    else:
        st.info("Arrastra un rectángulo rojo sobre el número o texto que quieres cambiar y luego pulsa **Aplicar en selección**.")

    if aplicar and sel:
        r = fitz.Rect(
            sel["x"] * rect_page.width,
            sel["y"] * rect_page.height,
            (sel["x"] + sel["w"]) * rect_page.width,
            (sel["y"] + sel["h"]) * rect_page.height,
        )
        page.draw_rect(r, color=None, fill=(1, 1, 1))
        if modo.startswith("Reemplazar") and nuevo_texto.strip():
            align = fitz.TEXT_ALIGN_RIGHT if alineacion.startswith("Derecha") else fitz.TEXT_ALIGN_LEFT
            page.insert_textbox(r, nuevo_texto.strip(), fontsize=tam, color=(0, 0, 0), align=align)
        st.session_state["pdf_bytes"] = doc.tobytes()
        st.session_state["version"] = st.session_state.get("version", 0) + 1
        st.rerun()

    pix = page.get_pixmap(matrix=fitz.Matrix(2.2, 2.2), alpha=False)
    b64 = base64.b64encode(pix.tobytes("png")).decode()
    picked = _click_pdf(
        src=f"data:image/png;base64,{b64}",
        scale=zoom_pct / 100.0,
        baseWidth=950,
        key=f"canvas_{p_num}_{st.session_state.get('version', 0)}",
    )
    if isinstance(picked, dict) and "x" in picked:
        st.session_state["sel"] = picked
        st.rerun()

    doc.close()

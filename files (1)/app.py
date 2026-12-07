"""Checklist integrado de Sistemas de Gestión: ISO 9001 · ISO 14001 · ISO 45001."""
import io
from datetime import date

import pandas as pd
import streamlit as st

from requisitos import CLAUSULAS, ESTADOS, NORMAS, PUNTAJE, REQUISITOS

st.set_page_config(page_title="Checklist SIG ISO 9001 · 14001 · 45001",
                   page_icon="✅", layout="wide")

CAMPOS = ("estado", "evidencia", "accion")

# --------------------------------------------------------------------------
# Estado de sesión
# --------------------------------------------------------------------------
if "respuestas" not in st.session_state:
    st.session_state.respuestas = {}


def guardar(rid: str, campo: str) -> None:
    """Copia el valor del widget al almacén persistente (sobrevive a los filtros)."""
    st.session_state.respuestas.setdefault(rid, {})[campo] = st.session_state[f"w_{campo}_{rid}"]


def valor(rid: str, campo: str):
    default = "Sin evaluar" if campo == "estado" else ""
    return st.session_state.respuestas.get(rid, {}).get(campo, default)


def construir_df() -> pd.DataFrame:
    filas = []
    for r in REQUISITOS:
        fila = {
            "ID": r["id"],
            "Cláusula": r["clausula"],
            "Requisito": r["titulo"],
            "Pregunta de verificación": r["pregunta"],
        }
        for n in NORMAS:
            fila[n] = n in r["normas"]
        fila["Estado"] = valor(r["id"], "estado")
        fila["Evidencia / observaciones"] = valor(r["id"], "evidencia")
        fila["Acción / hallazgo"] = valor(r["id"], "accion")
        filas.append(fila)
    return pd.DataFrame(filas)


def metricas(df: pd.DataFrame) -> dict:
    aplicables = df[df["Estado"] != "No aplica"]
    evaluados = aplicables[aplicables["Estado"] != "Sin evaluar"]
    pts = evaluados["Estado"].map(PUNTAJE).sum()
    return {
        "total": len(aplicables),
        "evaluados": len(evaluados),
        "avance": len(evaluados) / len(aplicables) if len(aplicables) else 0.0,
        "cumplimiento": pts / len(evaluados) if len(evaluados) else 0.0,
        "no_cumple": int((evaluados["Estado"] == "No cumple").sum()),
        "parcial": int((evaluados["Estado"] == "Cumple parcialmente").sum()),
    }


def importar_csv(archivo) -> int:
    datos = pd.read_csv(archivo, dtype=str).fillna("")
    n = 0
    for _, f in datos.iterrows():
        rid = f.get("ID", "")
        if rid not in {r["id"] for r in REQUISITOS}:
            continue
        estado = f.get("Estado", "Sin evaluar")
        st.session_state.respuestas[rid] = {
            "estado": estado if estado in ESTADOS else "Sin evaluar",
            "evidencia": f.get("Evidencia / observaciones", ""),
            "accion": f.get("Acción / hallazgo", ""),
        }
        n += 1
    # Fuerza a los widgets a releer los valores importados
    for k in [k for k in st.session_state if k.startswith("w_")]:
        del st.session_state[k]
    return n


# --------------------------------------------------------------------------
# Barra lateral
# --------------------------------------------------------------------------
with st.sidebar:
    st.title("✅ Checklist SIG")
    st.caption("ISO 9001 · ISO 14001 · ISO 45001")

    st.subheader("Datos de la auditoría")
    organizacion = st.text_input("Organización", key="organizacion")
    auditor = st.text_input("Auditor / responsable", key="auditor")
    fecha = st.date_input("Fecha", value=date.today(), key="fecha")

    st.subheader("Normas del sistema")
    normas_sel = st.multiselect("Normas a verificar", NORMAS, default=NORMAS)

    st.subheader("Filtros")
    clausulas_sel = st.multiselect(
        "Cláusulas", list(CLAUSULAS), default=list(CLAUSULAS),
        format_func=lambda c: f"{c}. {CLAUSULAS[c]}")
    estados_sel = st.multiselect("Estado", ESTADOS, default=ESTADOS)
    busqueda = st.text_input("Buscar texto")

    st.subheader("Retomar avance")
    subido = st.file_uploader("Cargar CSV exportado", type="csv")
    if subido and st.button("Importar avance", use_container_width=True):
        st.success(f"{importar_csv(subido)} requisitos cargados.")
        st.rerun()
    if st.button("🗑️ Reiniciar checklist", use_container_width=True):
        st.session_state.respuestas = {}
        for k in [k for k in st.session_state if k.startswith("w_")]:
            del st.session_state[k]
        st.rerun()

if not normas_sel:
    st.warning("Selecciona al menos una norma en la barra lateral.")
    st.stop()

# --------------------------------------------------------------------------
# Datos filtrados
# --------------------------------------------------------------------------
df_full = construir_df()
mask_normas = df_full[normas_sel].any(axis=1)
df_sis = df_full[mask_normas].copy()  # requisitos del sistema integrado elegido

st.title("Lista de verificación integrada de sistemas de gestión")
st.caption(
    "Calidad (ISO 9001) · Ambiental (ISO 14001) · Seguridad y Salud en el Trabajo (ISO 45001) "
    "— basada en la estructura de alto nivel (Anexo SL). Los requisitos comunes se verifican una sola vez."
)

m_glob = metricas(df_sis)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Requisitos integrados", len(df_sis))
c2.metric("Avance de evaluación", f"{m_glob['avance']:.0%}")
c3.metric("Cumplimiento", f"{m_glob['cumplimiento']:.0%}")
c4.metric("No conformidades", m_glob["no_cumple"])
st.progress(m_glob["avance"])

tab_check, tab_res, tab_exp = st.tabs(["📋 Checklist", "📊 Resultados", "📥 Exportar"])

# --------------------------------------------------------------------------
# Pestaña checklist
# --------------------------------------------------------------------------
with tab_check:
    visibles = 0
    for cl, nombre in CLAUSULAS.items():
        if cl not in clausulas_sel:
            continue
        items = [r for r in REQUISITOS
                 if r["clausula"] == cl and any(n in r["normas"] for n in normas_sel)]
        items = [r for r in items if valor(r["id"], "estado") in estados_sel]
        if busqueda:
            q = busqueda.lower()
            items = [r for r in items if q in (r["titulo"] + r["pregunta"] + r["id"]).lower()]
        if not items:
            continue

        st.subheader(f"{cl}. {nombre}")
        for r in items:
            visibles += 1
            rid = r["id"]
            with st.container(border=True):
                insignias = " ".join(
                    f":green-badge[{n}]" if n in r["normas"] else f":gray-badge[~~{n}~~]"
                    for n in NORMAS if n in normas_sel)
                st.markdown(f"**{rid} · {r['titulo']}**  \n{insignias}")
                st.write(r["pregunta"])

                esp = {n: t for n, t in r["especifico"].items() if n in normas_sel}
                if esp:
                    with st.expander("Particularidades por norma"):
                        for n, t in esp.items():
                            st.markdown(f"- **{n}:** {t}")
                st.caption(f"📎 Evidencia sugerida: {r['evidencia']}")

                ca, cb, cc = st.columns([1, 2, 2])
                ca.selectbox("Estado", ESTADOS,
                             index=ESTADOS.index(valor(rid, "estado")),
                             key=f"w_estado_{rid}", on_change=guardar, args=(rid, "estado"))
                cb.text_area("Evidencia / observaciones", value=valor(rid, "evidencia"),
                             key=f"w_evidencia_{rid}", height=90,
                             on_change=guardar, args=(rid, "evidencia"))
                cc.text_area("Acción / hallazgo", value=valor(rid, "accion"),
                             key=f"w_accion_{rid}", height=90,
                             on_change=guardar, args=(rid, "accion"))
    if visibles == 0:
        st.info("No hay requisitos que coincidan con los filtros.")

# --------------------------------------------------------------------------
# Pestaña resultados
# --------------------------------------------------------------------------
with tab_res:
    st.subheader("Cumplimiento por norma")
    cols = st.columns(len(normas_sel))
    for col, n in zip(cols, normas_sel):
        m = metricas(df_full[df_full[n]])
        col.metric(n, f"{m['cumplimiento']:.0%}",
                   help=f"{m['evaluados']} de {m['total']} requisitos evaluados")
        col.progress(m["avance"], text=f"Avance {m['avance']:.0%}")

    st.subheader("Cumplimiento por cláusula (sistema integrado)")
    filas = []
    for cl, nombre in CLAUSULAS.items():
        sub = df_sis[df_sis["Cláusula"] == cl]
        if sub.empty:
            continue
        m = metricas(sub)
        filas.append({"Cláusula": f"{cl}. {nombre}", "Requisitos": m["total"],
                      "Evaluados": m["evaluados"],
                      "Cumplimiento (%)": round(m["cumplimiento"] * 100, 1),
                      "Parciales": m["parcial"], "No cumple": m["no_cumple"]})
    res = pd.DataFrame(filas)
    st.bar_chart(res.set_index("Cláusula")["Cumplimiento (%)"], horizontal=True)
    st.dataframe(res, hide_index=True, use_container_width=True)

    st.subheader("Hallazgos: requisitos que no cumplen o cumplen parcialmente")
    hall = df_sis[df_sis["Estado"].isin(["No cumple", "Cumple parcialmente"])]
    if hall.empty:
        st.success("Sin hallazgos registrados todavía.")
    else:
        st.dataframe(hall[["ID", "Requisito", "Estado", "Evidencia / observaciones",
                           "Acción / hallazgo"]],
                     hide_index=True, use_container_width=True)

    with st.expander("Ver matriz de correlación entre normas"):
        matriz = df_full[["ID", "Requisito"] + NORMAS].copy()
        for n in NORMAS:
            matriz[n] = matriz[n].map({True: "●", False: ""})
        st.dataframe(matriz, hide_index=True, use_container_width=True)

# --------------------------------------------------------------------------
# Pestaña exportar
# --------------------------------------------------------------------------
with tab_exp:
    st.subheader("Descargar resultados")
    export = df_sis.copy()
    for n in NORMAS:
        export[n] = export[n].map({True: "Sí", False: ""})

    cabecera = pd.DataFrame({
        "Campo": ["Organización", "Auditor", "Fecha", "Normas evaluadas",
                  "Avance", "Cumplimiento global"],
        "Valor": [organizacion, auditor, str(fecha), ", ".join(normas_sel),
                  f"{m_glob['avance']:.0%}", f"{m_glob['cumplimiento']:.0%}"]})

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xls:
        cabecera.to_excel(xls, sheet_name="Resumen", index=False)
        res.to_excel(xls, sheet_name="Por cláusula", index=False)
        export.to_excel(xls, sheet_name="Checklist", index=False)
        for hoja in xls.sheets.values():
            for col in hoja.columns:
                largo = max(len(str(c.value or "")) for c in col)
                hoja.column_dimensions[col[0].column_letter].width = min(max(12, largo), 60)

    st.download_button("📗 Descargar Excel (informe)", buf.getvalue(),
                       file_name=f"checklist_sig_{fecha}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    st.download_button("📄 Descargar CSV (para retomar el avance luego)",
                       df_full.to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"checklist_sig_{fecha}.csv", mime="text/csv")
    st.info("Streamlit no guarda datos entre sesiones: descarga el CSV y cárgalo "
            "desde la barra lateral para continuar más tarde.")

st.divider()
st.caption("Herramienta de apoyo. Las preguntas son guías de auditoría redactadas de forma "
           "general; consulta siempre las versiones vigentes de las normas ISO.")

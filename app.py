import urllib.parse
import pandas as pd
import streamlit as st
from risco_enchentes import consultar_risco_bairro, norm
from llm_requisitos import analisar_conversa_requisitos, FiltrosImoveis

st.set_page_config(page_title="POA Imóveis IA — ODS 11", page_icon="🏘️", layout="wide")

CSV_PATH = "imoveis_poa_TRATADO.csv"
ITENS_POR_PAGINA = 15

st.markdown("""
<style>
    .stApp { background-color: #f5f7fa; }
    .card-imovel {
        background: #ffffff;
        border-radius: 14px;
        padding: 18px 22px;
        margin-bottom: 14px;
        border: 1px solid #e2e8f0;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
    }
    .card-header { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap; }
    .card-titulo { font-size: 1.15rem; font-weight: 700; color: #1e293b; }
    .card-portal { font-size: 0.78rem; font-weight: 600; color: #475569; background: #f1f5f9; padding: 3px 10px; border-radius: 999px; }
    .card-preco { font-size: 1.45rem; font-weight: 800; color: #0f766e; margin: 6px 0; }
    .card-specs { font-size: 0.92rem; color: #334155; margin-bottom: 10px; }
    .card-desc { font-size: 0.86rem; color: #64748b; margin-bottom: 12px; line-height: 1.4; }
    .badge-risco { display: inline-block; padding: 4px 12px; border-radius: 999px; font-size: 0.8rem; font-weight: 700; }
    .risco-verde { background: #dcfce7; color: #166534; }
    .risco-amarelo { background: #fef9c3; color: #854d0e; }
    .risco-vermelho { background: #fee2e2; color: #991b1b; }
    .risco-cinza { background: #f1f5f9; color: #475569; }
    .obs-risco { font-size: 0.8rem; color: #475569; margin-top: 4px; margin-bottom: 12px; }
    .btn-link {
        display: inline-block; padding: 7px 14px; border-radius: 8px;
        font-size: 0.85rem; font-weight: 600; text-decoration: none; margin-right: 8px;
    }
    .btn-primary { background: #2563eb; color: #ffffff !important; }
    .btn-secondary { background: #e2e8f0; color: #1e293b !important; }
</style>
""", unsafe_allow_html=True)

@st.cache_data
def carregar_base_tratada() -> pd.DataFrame:
    df = pd.read_csv(CSV_PATH)
    for col in ["preco", "area_m2", "quartos", "banheiros", "vagas"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    df["bairro_exibicao"] = df["bairro"].fillna("Não informado")
    df["tipo_exibicao"] = df["tipo_imovel"].fillna("Não informado")
    df["bairro_norm"] = df["bairro"].fillna("").apply(norm)
    df["tipo_norm"] = df["tipo_imovel"].fillna("").apply(norm)
    df["finalidade_norm"] = df["finalidade"].fillna("").apply(norm)
    df["titulo_norm"] = df["titulo"].fillna("").apply(norm)

    bairros_unicos = df["bairro_exibicao"].unique()
    mapa_risco = {b: consultar_risco_bairro(b) for b in bairros_unicos}

    df["status_risco"] = df["bairro_exibicao"].map(lambda b: mapa_risco[b]["status_risco"])
    df["cota_ref"] = df["bairro_exibicao"].map(lambda b: mapa_risco[b]["cota_ref"])
    df["indice_onu"] = df["bairro_exibicao"].map(lambda b: mapa_risco[b]["indice_onu"])
    df["observacao_risco"] = df["bairro_exibicao"].map(lambda b: mapa_risco[b]["observacao_risco"])
    return df

def fmt_int_nulo(val, sufixo=""):
    if pd.isna(val):
        return "Não informado"
    return f"{int(val)}{sufixo}"

def render_badge_ambiental(status: str, cota: str) -> str:
    if status == "SEGURO":
        return f'<span class="badge-risco risco-verde">🟢 Área Segura / Sem histórico recente ({cota})</span>'
    if status == "MITIGACAO":
        return f'<span class="badge-risco risco-amarelo">🟡 Histórico de alagamento — Em mitigação / Parcial ({cota})</span>'
    if status == "RISCO":
        return f'<span class="badge-risco risco-vermelho">🔴 Área de risco / Atingida por enchentes ({cota})</span>'
    return '<span class="badge-risco risco-cinza">⚪ Bairro não mapeado na base hídrica</span>'

if "chat" not in st.session_state:
    st.session_state.chat = []
if "perguntas_feitas" not in st.session_state:
    st.session_state.perguntas_feitas = 0
if "opcoes_rapidas" not in st.session_state:
    st.session_state.opcoes_rapidas = [
        "Casa para alugar com quintal para pet",
        "Apartamento para comprar até R$ 600 mil em área segura",
        "Imóvel com 2 quartos e garagem perto do Partenon",
    ]
if "filtros" not in st.session_state:
    st.session_state.filtros = FiltrosImoveis().model_dump()
if "resumo_llm" not in st.session_state:
    st.session_state.resumo_llm = ""
if "limite_exibicao" not in st.session_state:
    st.session_state.limite_exibicao = ITENS_POR_PAGINA

df_base = carregar_base_tratada()
bairros_disponiveis = sorted(df_base["bairro"].dropna().unique().tolist())

def processar_entrada_usuario(texto: str):
    st.session_state.chat.append({"role": "user", "content": texto})
    st.session_state.limite_exibicao = ITENS_POR_PAGINA
    try:
        decisao = analisar_conversa_requisitos(
            st.session_state.chat,
            bairros_disponiveis,
            st.session_state.perguntas_feitas,
        )
        atual = st.session_state.filtros
        novo = decisao.filtros.model_dump()
        for k, v in novo.items():
            if v not in (None, [], False):
                atual[k] = v
            elif k == "apenas_seguro_enchente" and v is True:
                atual[k] = True
        st.session_state.filtros = atual
        st.session_state.resumo_llm = decisao.resumo_requisitos

        if decisao.acao == "perguntar" and decisao.pergunta_curta:
            st.session_state.perguntas_feitas += 1
            st.session_state.chat.append({"role": "assistant", "content": decisao.pergunta_curta})
            st.session_state.opcoes_rapidas = decisao.opcoes_rapidas or []
        else:
            msg_ok = f"Filtros aplicados! ({decisao.resumo_requisitos})"
            st.session_state.chat.append({"role": "assistant", "content": msg_ok})
            st.session_state.opcoes_rapidas = []
    except Exception as e:
        st.session_state.chat.append({
            "role": "assistant",
            "content": f"Não foi possível consultar o Gemini agora ({e}). Você pode usar os filtros rápidos abaixo."
        })

st.title("🏘️ POA Imóveis IA — Recomendação & Resiliência Urbana (ODS 11)")
st.caption("Base unificada e deduplicada de Porto Alegre cruzada com matriz de risco hídrico por bairro.")

col_in, col_reset = st.columns([6, 1])
with col_in:
    pedido_txt = st.chat_input("Descreva o imóvel que você procura (ex.: casa para alugar com pátio e garagem)...")
with col_reset:
    if st.button("🔄 Nova busca", use_container_width=True):
        st.session_state.chat = []
        st.session_state.perguntas_feitas = 0
        st.session_state.filtros = FiltrosImoveis().model_dump()
        st.session_state.resumo_llm = ""
        st.session_state.limite_exibicao = ITENS_POR_PAGINA
        st.session_state.opcoes_rapidas = [
            "Casa para alugar com quintal para pet",
            "Apartamento para comprar até R$ 600 mil em área segura",
            "Imóvel com 2 quartos e garagem perto do Partenon",
        ]
        st.rerun()

if pedido_txt:
    processar_entrada_usuario(pedido_txt)
    st.rerun()

if st.session_state.chat:
    with st.container(border=True):
        for msg in st.session_state.chat[-4:]:
            if msg["role"] == "user":
                st.markdown(f"**Você:** {msg['content']}")
            else:
                st.markdown(f"**🤖 Assistente:** {msg['content']}")

if st.session_state.opcoes_rapidas:
    cols_btn = st.columns(len(st.session_state.opcoes_rapidas))
    for idx, opcao in enumerate(st.session_state.opcoes_rapidas):
        if cols_btn[idx].button(opcao, key=f"quick_{idx}_{len(st.session_state.chat)}", use_container_width=True):
            processar_entrada_usuario(opcao)
            st.rerun()

st.markdown("### Filtros Ativos")
f = st.session_state.filtros

col_toggle, col_chips = st.columns([2, 5])
with col_toggle:
    seguro_toggle = st.toggle(
        "🛡️ Mostrar apenas bairros sem risco de enchente",
        value=bool(f.get("apenas_seguro_enchente", False)),
    )
    if seguro_toggle != bool(f.get("apenas_seguro_enchente", False)):
        st.session_state.filtros["apenas_seguro_enchente"] = seguro_toggle
        st.session_state.limite_exibicao = ITENS_POR_PAGINA
        st.rerun()

chips = []
if f.get("finalidade"):
    chips.append(("finalidade", None, f"Finalidade: {f['finalidade'].capitalize()}"))
for t in f.get("tipos", []):
    chips.append(("tipos", t, f"Tipo: {t}"))
if f.get("preco_max") is not None:
    chips.append(("preco_max", None, f"Até R$ {float(f['preco_max']):,.0f}".replace(",", ".")))
if f.get("quartos_min") is not None:
    chips.append(("quartos_min", None, f"{int(f['quartos_min'])}+ quartos"))
if f.get("vagas_min") is not None:
    chips.append(("vagas_min", None, f"{int(f['vagas_min'])}+ vagas"))
for b in f.get("bairros", []):
    chips.append(("bairros", b, f"Bairro: {b}"))
for kw in f.get("keywords_titulo", []):
    chips.append(("keywords_titulo", kw, f"Palavra-chave: {kw}"))

with col_chips:
    if not chips and not f.get("apenas_seguro_enchente"):
        st.caption("Nenhum filtro restritivo ativo — exibindo melhores oportunidades gerais.")
    else:
        chip_cols = st.columns(min(len(chips) + 1, 5)) if chips else []
        for i, (campo, item_val, label) in enumerate(chips):
            col_atual = chip_cols[i % len(chip_cols)]
            if col_atual.button(f"✕ {label}", key=f"chip_{campo}_{item_val}_{i}"):
                if item_val is None:
                    st.session_state.filtros[campo] = None
                else:
                    st.session_state.filtros[campo] = [x for x in st.session_state.filtros[campo] if x != item_val]
                st.session_state.limite_exibicao = ITENS_POR_PAGINA
                st.rerun()

df_filtrado = df_base.copy()

if f.get("finalidade"):
    df_filtrado = df_filtrado[df_filtrado["finalidade_norm"] == norm(f["finalidade"])]
if f.get("tipos"):
    tipos_alvo = [norm(t) for t in f["tipos"]]
    df_filtrado = df_filtrado[df_filtrado["tipo_norm"].isin(tipos_alvo)]
if f.get("preco_max") is not None:
    df_filtrado = df_filtrado[df_filtrado["preco"] <= float(f["preco_max"])]
if f.get("quartos_min") is not None:
    df_filtrado = df_filtrado[df_filtrado["quartos"].fillna(-1) >= int(f["quartos_min"])]
if f.get("vagas_min") is not None:
    df_filtrado = df_filtrado[df_filtrado["vagas"].fillna(-1) >= int(f["vagas_min"])]
if f.get("bairros"):
    bairros_alvo = [norm(b) for b in f["bairros"] if b]
    if bairros_alvo:
        df_filtrado = df_filtrado[df_filtrado["bairro_norm"].apply(lambda x: any(b in x for b in bairros_alvo))]
if f.get("keywords_titulo"):
    kws = [norm(k) for k in f["keywords_titulo"] if k]
    if kws:
        df_filtrado = df_filtrado[df_filtrado["titulo_norm"].apply(lambda t: any(k in t for k in kws))]
if f.get("apenas_seguro_enchente"):
    df_filtrado = df_filtrado[df_filtrado["status_risco"] == "SEGURO"]

df_filtrado = df_filtrado.copy()
df_filtrado["preco_m2"] = df_filtrado["preco"] / df_filtrado["area_m2"].replace(0, pd.NA)
df_filtrado = df_filtrado.sort_values(
    by=["indice_onu", "preco_m2", "preco"],
    ascending=[False, True, True],
    na_position="last",
).reset_index(drop=True)

st.divider()
c_res, c_dl = st.columns([4, 1])
with c_res:
    st.subheader(f"Resultados Encontrados: {len(df_filtrado)} imóveis")
with c_dl:
    if not df_filtrado.empty:
        cols_export = [
            "finalidade", "tipo_exibicao", "bairro_exibicao", "preco", "area_m2",
            "quartos", "banheiros", "vagas", "status_risco", "cota_ref", "portal", "titulo", "url"
        ]
        csv_bytes = df_filtrado[cols_export].to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")
        st.download_button(
            "⬇️ Exportar CSV",
            data=csv_bytes,
            file_name="imoveis_poa_filtrados.csv",
            mime="text/csv",
            use_container_width=True,
        )

if df_filtrado.empty:
    st.warning("Nenhum imóvel atendeu exatamente a todos os filtros combinados. Remova algum chip acima para ampliar a busca.")
else:
    exibir_df = df_filtrado.head(st.session_state.limite_exibicao)
    for _, row in exibir_df.iterrows():
        tipo_txt = row["tipo_exibicao"]
        bairro_txt = row["bairro_exibicao"]
        portal_txt = row.get("portal", "Portal")
        fin_txt = str(row.get("finalidade", "")).capitalize()
        preco_fmt = f"R$ {row['preco']:,.0f}".replace(",", ".") if pd.notna(row["preco"]) else "Sob consulta"
        area_fmt = f"{row['area_m2']:.0f} m²" if pd.notna(row["area_m2"]) else "Área não informada"
        quartos_fmt = fmt_int_nulo(row["quartos"], " quartos")
        banheiros_fmt = fmt_int_nulo(row["banheiros"], " banheiros")
        vagas_fmt = fmt_int_nulo(row["vagas"], " vagas")

        titulo_limpo = str(row.get("titulo") or "Anúncio sem descrição detalhada.")[:210]
        badge_html = render_badge_ambiental(row["status_risco"], row["cota_ref"])
        obs_risco = row["observacao_risco"]

        url_anuncio = row.get("url", "#")
        query_mapa = urllib.parse.quote(f"{bairro_txt}, Porto Alegre - RS")
        url_mapa = f"https://www.google.com/maps/search/?api=1&query={query_mapa}"

        st.markdown(f"""
        <div class="card-imovel">
            <div class="card-header">
                <div class="card-titulo">{tipo_txt} · {bairro_txt} ({fin_txt})</div>
                <div class="card-portal">Fonte: {portal_txt}</div>
            </div>
            <div class="card-preco">{preco_fmt}</div>
            <div class="card-specs">
                📐 {area_fmt} &nbsp;|&nbsp; 🛏️ {quartos_fmt} &nbsp;|&nbsp; 🚿 {banheiros_fmt} &nbsp;|&nbsp; 🚗 {vagas_fmt}
            </div>
            <div>{badge_html}</div>
            <div class="obs-risco">{obs_risco}</div>
            <div class="card-desc">{titulo_limpo}...</div>
            <div>
                <a href="{url_anuncio}" target="_blank" class="btn-link btn-primary">Ver anúncio original ↗</a>
                <a href="{url_mapa}" target="_blank" class="btn-link btn-secondary">📍 Ver bairro no mapa</a>
            </div>
        </div>
        """, unsafe_allow_html=True)

    if len(df_filtrado) > st.session_state.limite_exibicao:
        if st.button(f"Carregar mais imóveis ({len(df_filtrado) - st.session_state.limite_exibicao} restantes)", use_container_width=True):
            st.session_state.limite_exibicao += ITENS_POR_PAGINA
            st.rerun()

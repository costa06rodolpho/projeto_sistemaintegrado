# Usuários:
 #   tecnico  / tec123  -> Técnico de Manutenção (Dashboard de monitoramento)
  #  gestor   / ges123  -> Gestor de Manutenção (Indicadores de disponibilidade)
   # producao / pro123  -> Produção (Planejamento de metas)

import calendar
import hashlib

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Sistema Integrado",
    page_icon="🛠️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Remove o botão de minimizar/expandir a aba lateral
st.markdown(
    """
    <style>
    [data-testid="stSidebarCollapseButton"],
    [data-testid="stSidebarCollapsedControl"],
    [data-testid="collapsedControl"] { display: none !important; }
    </style>
    """,
    unsafe_allow_html=True,
)


# ----------------------------------------------------------------------
# Autenticação
# ----------------------------------------------------------------------
def hash_senha(senha: str) -> str:
    return hashlib.sha256(senha.encode()).hexdigest()


# Em produção, use banco de dados / st.secrets / provedor de identidade.
USUARIOS = {
    "tecnico": {"senha": hash_senha("tec123"), "perfil": "tecnico", "nome": "Técnico de Manutenção"},
    "gestor": {"senha": hash_senha("ges123"), "perfil": "gestor", "nome": "Gestor de Manutenção"},
    "producao": {"senha": hash_senha("pro123"), "perfil": "producao", "nome": "Produção"},
}


def autenticar(usuario: str, senha: str):
    dados = USUARIOS.get(usuario.strip().lower())
    if dados and dados["senha"] == hash_senha(senha):
        return dados
    return None


def logout():
    for chave in ("autenticado", "usuario", "perfil", "nome"):
        st.session_state.pop(chave, None)
    st.rerun()


# ----------------------------------------------------------------------
# Página 1 - Login
# ----------------------------------------------------------------------
def pagina_login():
    _, centro, _ = st.columns([1, 1, 1])
    with centro:
        st.title("🛠️ Sistema Integrado")
        st.subheader("Acesso ao sistema")
        with st.form("form_login"):
            usuario = st.text_input("Usuário")
            senha = st.text_input("Senha", type="password")
            entrar = st.form_submit_button("Entrar", use_container_width=True)

        if entrar:
            dados = autenticar(usuario, senha)
            if dados:
                st.session_state.update(
                    autenticado=True,
                    usuario=usuario.strip().lower(),
                    perfil=dados["perfil"],
                    nome=dados["nome"],
                )
                st.rerun()
            else:
                st.error("Usuário ou senha inválidos.")


# ----------------------------------------------------------------------
# Dados simulados
# ----------------------------------------------------------------------
@st.cache_data
def dados_maquinas():
    rng = np.random.default_rng(42)
    ativos = [f"Máquina {i:02d}" for i in range(1, 11)]
    status = rng.choice(["Operando", "Parada", "Manutenção", "Alerta"], size=10, p=[0.55, 0.1, 0.15, 0.2])
    return pd.DataFrame(
        {
            "Ativo": ativos,
            "Status": status,
            "Temperatura (°C)": rng.normal(70, 10, 10).round(1),
            "Tensão (V)": rng.normal(380, 8, 10).round(1),
            "Corrente (A)": rng.normal(35, 5, 10).round(1),
            "Vazão (m³/h)": rng.normal(120, 25, 10).clip(0).round(1),
        }
    )


@st.cache_data
def dados_disponibilidade():
    rng = np.random.default_rng(7)
    ativos = [f"Máquina {i:02d}" for i in range(1, 11)]
    mtbf = rng.uniform(80, 400, 10)  # horas entre falhas
    mttr = rng.uniform(2, 20, 10)  # horas para reparo
    df = pd.DataFrame({"Ativo": ativos, "MTBF (h)": mtbf.round(1), "MTTR (h)": mttr.round(1)})
    df["Disponibilidade (%)"] = (df["MTBF (h)"] / (df["MTBF (h)"] + df["MTTR (h)"]) * 100).round(2)
    return df

# ----------------------------------------------------------------------
# Página 2 - Técnico de Manutenção: Dashboard de monitoramento
# ----------------------------------------------------------------------
def pagina_tecnico():
    st.title("📟 Dashboard de Monitoramento")
    df = dados_maquinas()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Operando", int((df["Status"] == "Operando").sum()))
    c2.metric("Em alerta", int((df["Status"] == "Alerta").sum()))
    c3.metric("Em manutenção", int((df["Status"] == "Manutenção").sum()))
    c4.metric("Paradas", int((df["Status"] == "Parada").sum()))

    st.subheader("Estado dos ativos")
    cores = {"Operando": "#c8e6c9", "Alerta": "#fff59d", "Manutenção": "#bbdefb", "Parada": "#ffcdd2"}
    st.dataframe(
        df.style.map(lambda v: f"background-color: {cores.get(v, '')}; color: black", subset=["Status"]),
        use_container_width=True,
        hide_index=True,
    )

    st.subheader("Medidor de vazão")
    vazao_max = 200.0  # fundo de escala do medidor (m³/h)
    col_sel, col_val = st.columns([1, 2])
    with col_sel:
        ativo = st.selectbox("Ativo", df["Ativo"])
    vazao = float(df.loc[df["Ativo"] == ativo, "Vazão (m³/h)"].iloc[0])
    with col_val:
        st.metric("Vazão atual", f"{vazao:.1f} m³/h")
        st.progress(min(vazao / vazao_max, 1.0), text=f"{vazao / vazao_max:.0%} do fundo de escala ({vazao_max:.0f} m³/h)")
    st.metric("Vazão total (todos os ativos)", f"{df['Vazão (m³/h)'].sum():.1f} m³/h")

    st.subheader("Alertas de corrente")
    limite = st.number_input("Limite de corrente X (A)", min_value=0.0, value=40.0, step=0.5)
    alertas = df[df["Corrente (A)"] > limite]
    if alertas.empty:
        st.success("Nenhum ativo com corrente acima do limite.")
    else:
        for _, linha in alertas.iterrows():
            st.warning(f"{linha['Ativo']}: corrente de {linha['Corrente (A)']} A (limite {limite} A)")

# ----------------------------------------------------------------------
# Página 3 - Gestor de Manutenção: Indicadores de disponibilidade
# ----------------------------------------------------------------------
def pagina_gestor():
    st.title("📊 Indicadores de Disponibilidade")
    df = dados_disponibilidade()
    meta = st.slider("Meta de disponibilidade (%)", 80.0, 99.0, 95.0, 0.5)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Disponibilidade média", f"{df['Disponibilidade (%)'].mean():.2f}%")
    c2.metric("MTBF médio", f"{df['MTBF (h)'].mean():.1f} h")
    c3.metric("MTTR médio", f"{df['MTTR (h)'].mean():.1f} h")
    c4.metric("Ativos abaixo da meta", int((df["Disponibilidade (%)"] < meta).sum()))

    st.subheader("Disponibilidade por ativo")
    # Gráfico fixo
    grafico = (
        alt.Chart(df)
        .mark_bar()
        .encode(
            x=alt.X("Ativo:N", sort=None, title=None),
            y=alt.Y("Disponibilidade (%):Q", scale=alt.Scale(domain=[-100, 100])),
            tooltip=["Ativo", "Disponibilidade (%)"],
        )
        .properties(height=350)
    )
    st.altair_chart(grafico, use_container_width=True)

    st.subheader("Detalhamento")
    st.dataframe(
        df.sort_values("Disponibilidade (%)").style.map(
            lambda v: "background-color: #ffcdd2; color: black" if v < meta else "",
            subset=["Disponibilidade (%)"],
        ),
        use_container_width=True,
        hide_index=True,
    )
# ----------------------------------------------------------------------
# Página 4 - Produção: Planejamento de metas
# ----------------------------------------------------------------------
MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]


def pagina_producao():
    st.title("🎯 Planejamento de Metas de Produção")

    ano = pd.Timestamp.now().year
    if "plano" not in st.session_state:
        st.session_state.plano = pd.DataFrame(
            {
                "Mês": MESES,
                "Dias": [calendar.monthrange(ano, i)[1] for i in range(1, 13)],
                "Meta diária (un)": [350] * 12,
                "Capacidade mensal (un)": [11000] * 12,
            }
        )

    with st.form("form_meta"):
        st.subheader("Definir meta diária")
        c1, c2 = st.columns(2)
        mes = c1.selectbox("Mês", MESES)
        nova_meta = c2.number_input("Meta diária (un/dia)", min_value=0, step=10, value=350)
        if st.form_submit_button("Aplicar"):
            idx = MESES.index(mes)
            st.session_state.plano.loc[idx, "Meta diária (un)"] = nova_meta
            st.success(f"Meta diária de {mes} atualizada para {nova_meta} un/dia.")

    st.subheader("Plano anual (editável)")
    st.session_state.plano = st.data_editor(
        st.session_state.plano,
        use_container_width=True,
        hide_index=True,
        disabled=["Mês", "Dias"],
        num_rows="fixed",
    )

    plano = st.session_state.plano.copy()
    plano["Meta mensal (un)"] = plano["Meta diária (un)"] * plano["Dias"]

    fmt = lambda n: f"{int(n):,}".replace(",", ".")
    c1, c2, c3 = st.columns(3)
    c1.metric("Meta anual", fmt(plano["Meta mensal (un)"].sum()))
    c2.metric("Capacidade anual", fmt(plano["Capacidade mensal (un)"].sum()))
    c3.metric("Folga de capacidade", fmt(plano["Capacidade mensal (un)"].sum() - plano["Meta mensal (un)"].sum()))

    risco = plano[plano["Meta mensal (un)"] > plano["Capacidade mensal (un)"]]
    if not risco.empty:
        st.error("Meses com meta acima da capacidade: " + ", ".join(risco["Mês"]))

    st.download_button(
        "Baixar plano (CSV)",
        plano.to_csv(index=False).encode("utf-8"),
        "plano_metas.csv",
        "text/csv",
    )

# ----------------------------------------------------------------------
# Roteamento por perfil
# ----------------------------------------------------------------------
PAGINAS = {
    "tecnico": pagina_tecnico,
    "gestor": pagina_gestor,
    "producao": pagina_producao,
}


def main():
    if not st.session_state.get("autenticado"):
        pagina_login()
        return

    with st.sidebar:
        st.write(f"👤 **{st.session_state['nome']}**")
        st.caption(f"Usuário: {st.session_state['usuario']}")
        if st.button("Sair", use_container_width=True):
            logout()

    PAGINAS[st.session_state["perfil"]]()

main()
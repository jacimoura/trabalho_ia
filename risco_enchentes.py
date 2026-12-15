import unicodedata
import pandas as pd
import streamlit as st

def norm(valor) -> str:
    if not isinstance(valor, str) or pd.isna(valor):
        return ""
    s = unicodedata.normalize("NFKD", valor.lower().strip())
    return "".join(c for c in s if not unicodedata.combining(c))

MATRIZ_RISCO_POA = {
    "arquipelago": ("RISCO", "Cota < 3.0m", 0.25, "Área insular no delta do Jacuí; inundação recorrente severa."),
    "sarandi": ("RISCO", "Cota < 3.5m", 0.42, "Rompimento/extravasamento do sistema de diques do Gravataí; histórico crítico em 2024."),
    "humaita": ("RISCO", "Cota < 3.5m", 0.45, "Planície de inundação junto à Arena/Gravataí; dependente de casas de bombas."),
    "navegantes": ("RISCO", "Cota < 3.5m", 0.48, "Zona baixa próxima ao Guaíba; histórico de alagamento em 2024."),
    "sao geraldo": ("RISCO", "Cota < 3.5m", 0.50, "Eixo Av. Ceará/Farrapos; retenção hídrica severa em eventos extremos."),
    "farrapos": ("RISCO", "Cota < 3.5m", 0.46, "Baixa altitude junto à BR-290; histórico de inundação prolongada."),
    "anchieta": ("RISCO", "Cota < 3.5m", 0.44, "Planície norte próxima ao rio Gravataí e aeroporto."),
    "marcilio dias": ("RISCO", "Cota < 3.5m", 0.49, "Próximo à orla norte; vulnerável a cheias do Guaíba."),
    "praia de belas": ("RISCO", "Cota < 3.6m", 0.57, "Área aterrada sobre a orla; atingida em 2024 por refluxo e falha de bombeamento."),
    "menino deus": ("RISCO", "Cota < 3.6m", 0.56, "Planície próxima à orla e Arroio Dilúvio; severamente atingido em 2024."),
    "cidade baixa": ("RISCO", "Cota < 3.6m", 0.58, "Cota baixa com histórico de alagamento e refluxo do Guaíba/Dilúvio."),
    "centro historico": ("RISCO", "Cota < 3.6m", 0.55, "Setores baixos (Mauá/Voluntários/Orla) atingidos; partes altas (Duque/Independência) seguras."),
    "cristal": ("RISCO", "Cota < 3.8m", 0.59, "Orla sul próxima à foz do Arroio Cavalhada; setores baixos atingidos."),

    "floresta": ("MITIGACAO", "Cota 3.6m - 4.5m", 0.62, "Parte baixa próxima à Farrapos atingida; porção leste mais elevada em mitigação."),
    "azenha": ("MITIGACAO", "Cota 4.0m - 6.0m", 0.68, "Pontos pontuais junto ao Arroio Dilúvio; fora da mancha principal do Guaíba."),
    "santana": ("MITIGACAO", "Cota 4.5m - 8.0m", 0.72, "Alagamentos pontuais próximos à Av. Ipiranga/Dilúvio em chuvas extremas."),
    "cavalhada": ("MITIGACAO", "Cota 4.0m - 8.0m", 0.70, "Trechos próximos ao Arroio Cavalhada sujeitos a acúmulo pluvial."),
    "ponta grossa": ("MITIGACAO", "Cota < 4.0m", 0.60, "Orla extremo sul sujeita à elevação do nível do Guaíba."),
    "belem novo": ("MITIGACAO", "Cota < 4.0m", 0.63, "Setores ribeirinhos sujeitos a ressaca e cheia do Guaíba."),
    "lami": ("MITIGACAO", "Cota < 4.0m", 0.61, "Orla extremo sul; áreas próximas à margem com restrição hídrica."),
    "guaruja": ("MITIGACAO", "Cota < 4.2m", 0.65, "Trechos junto à orla sul com histórico de elevação do Guaíba."),
    "vila assuncao": ("MITIGACAO", "Cota 4.0m - 10.0m", 0.74, "Orla imediata sujeita à cheia; miolo residencial elevado."),
    "ipanema": ("MITIGACAO", "Cota > 4.5m", 0.78, "Apenas calçadão/orla imediata sofre cheia; miolo residencial elevado e seguro."),
    "restinga": ("MITIGACAO", "Cota 8.0m - 20.0m", 0.75, "Fora da mancha do Guaíba; pontos isolados de microdrenagem em arroios locais."),

    "moinhos de vento": ("SEGURO", "Cota > 20.0m", 0.92, "Cota altimétrica elevada; sem histórico de inundação flúvio-lacustre."),
    "mont serrat": ("SEGURO", "Cota > 45.0m", 0.94, "Topografia elevada; máxima segurança hídrica."),
    "auxiliadora": ("SEGURO", "Cota > 22.0m", 0.90, "Região segura fora da cota de inundação."),
    "bela vista": ("SEGURO", "Cota > 40.0m", 0.94, "Ponto alto da cidade; máxima segurança hídrica."),
    "petropolis": ("SEGURO", "Cota > 35.0m", 0.93, "Topografia elevada; sem histórico de enchente."),
    "bom fim": ("SEGURO", "Cota > 15.0m", 0.89, "Fora da mancha de inundação; alta resiliência urbana."),
    "independencia": ("SEGURO", "Cota > 25.0m", 0.91, "Espigão central alto; infraestrutura consolidada e segura."),
    "rio branco": ("SEGURO", "Cota > 22.0m", 0.90, "Região elevada e fora da mancha de inundação."),
    "santa cecilia": ("SEGURO", "Cota > 20.0m", 0.89, "Região elevada e resiliente."),
    "higienopolis": ("SEGURO", "Cota > 25.0m", 0.90, "Região segura fora da cota de inundação."),
    "boa vista": ("SEGURO", "Cota > 30.0m", 0.91, "Região segura fora da cota de inundação."),
    "tres figueiras": ("SEGURO", "Cota > 35.0m", 0.92, "Região elevada e resiliente."),
    "chacara das pedras": ("SEGURO", "Cota > 28.0m", 0.90, "Região elevada e resiliente."),
    "jardim europa": ("SEGURO", "Cota > 22.0m", 0.91, "Drenagem moderna planejada e cota segura."),
    "vila ipiranga": ("SEGURO", "Cota > 20.0m", 0.87, "Fora da mancha de inundação."),
    "jardim lindoia": ("SEGURO", "Cota > 18.0m", 0.86, "Zona norte elevada e segura."),
    "passo da areia": ("SEGURO", "Cota > 16.0m", 0.85, "Fora da mancha de inundação do Guaíba/Gravataí."),
    "cristo redentor": ("SEGURO", "Cota > 20.0m", 0.86, "Topografia elevada na zona norte."),
    "sao joao": ("SEGURO", "Cota > 15.0m", 0.84, "Setor residencial elevado fora da mancha principal."),
    "sao sebastiao": ("SEGURO", "Cota > 18.0m", 0.85, "Zona norte elevada e segura."),
    "jardim sao pedro": ("SEGURO", "Cota > 15.0m", 0.86, "Fora da mancha de inundação."),
    "jardim itu": ("SEGURO", "Cota > 25.0m", 0.87, "Topografia elevada."),
    "jardim sabara": ("SEGURO", "Cota > 25.0m", 0.86, "Topografia elevada."),
    "jardim floresta": ("SEGURO", "Cota > 18.0m", 0.85, "Região segura na zona norte."),
    "santa maria goretti": ("SEGURO", "Cota > 14.0m", 0.82, "Majoritariamente fora da mancha crítica."),
    "jardim botanico": ("SEGURO", "Cota > 16.0m", 0.87, "Fora da mancha de inundação."),
    "jardim do salso": ("SEGURO", "Cota > 22.0m", 0.88, "Topografia elevada e segura."),
    "jardim carvalho": ("SEGURO", "Cota > 30.0m", 0.86, "Região de coxilhas elevadas."),
    "bom jesus": ("SEGURO", "Cota > 35.0m", 0.85, "Topografia elevada."),
    "vila jardim": ("SEGURO", "Cota > 25.0m", 0.86, "Região elevada."),
    "partenon": ("SEGURO", "Cota > 18.0m", 0.84, "Topografia elevada (eixo UniSenac/PUC seguro)."),
    "santo antonio": ("SEGURO", "Cota > 25.0m", 0.86, "Região elevada."),
    "medianeira": ("SEGURO", "Cota > 22.0m", 0.86, "Região elevada."),
    "gloria": ("SEGURO", "Cota > 30.0m", 0.86, "Topografia elevada."),
    "teresopolis": ("SEGURO", "Cota > 25.0m", 0.86, "Região de coxilhas elevadas."),
    "nonoai": ("SEGURO", "Cota > 15.0m", 0.85, "Região elevada; imune a cheias do Guaíba."),
    "camaqua": ("SEGURO", "Cota > 10.0m", 0.81, "Fora da mancha principal de inundação."),
    "tristeza": ("SEGURO", "Cota > 12.0m", 0.84, "Miolo residencial elevado e seguro."),
    "pedra redonda": ("SEGURO", "Cota > 10.0m", 0.82, "Relevo inclinado seguro."),
    "vila conceicao": ("SEGURO", "Cota > 12.0m", 0.83, "Região elevada."),
    "espirito santo": ("SEGURO", "Cota > 10.0m", 0.81, "Fora da mancha crítica."),
    "vila nova": ("SEGURO", "Cota > 20.0m", 0.84, "Zona sul elevada; sem histórico de inundação."),
    "abertura dos morros": ("SEGURO", "Cota > 20.0m", 0.83, "Topografia elevada na zona sul."),
    "hipica": ("SEGURO", "Cota > 12.0m", 0.82, "Fora da mancha do Guaíba."),
    "campo novo": ("SEGURO", "Cota > 15.0m", 0.82, "Região segura."),
    "belem velho": ("SEGURO", "Cota > 25.0m", 0.84, "Topografia elevada."),
    "cascata": ("SEGURO", "Cota > 40.0m", 0.85, "Região de morros elevada."),
    "sao jose": ("SEGURO", "Cota > 25.0m", 0.84, "Topografia elevada."),
    "vila joao pessoa": ("SEGURO", "Cota > 20.0m", 0.84, "Região elevada."),
    "agronomia": ("SEGURO", "Cota > 30.0m", 0.85, "Topografia elevada."),
    "lomba do pinheiro": ("SEGURO", "Cota > 40.0m", 0.84, "Região alta da zona leste."),
    "mario quintana": ("SEGURO", "Cota > 30.0m", 0.82, "Topografia elevada."),
    "morro santana": ("SEGURO", "Cota > 50.0m", 0.84, "Região de morro; zero risco de enchente."),
    "passo das pedras": ("SEGURO", "Cota > 20.0m", 0.82, "Majoritariamente elevado."),
    "rubem berta": ("SEGURO", "Cota > 18.0m", 0.81, "Zona norte fora da mancha principal."),
    "protasio alves": ("SEGURO", "Cota > 30.0m", 0.85, "Topografia elevada."),
}

@st.cache_data(ttl=86400)
def consultar_risco_bairro(bairro: str) -> dict:
    chave = norm(bairro)
    if chave in MATRIZ_RISCO_POA:
        status, cota, indice, obs = MATRIZ_RISCO_POA[chave]
        return {
            "status_risco": status,
            "cota_ref": cota,
            "indice_onu": indice,
            "observacao_risco": obs,
        }
    return {
        "status_risco": "NAO_MAPEADO",
        "cota_ref": "Não informada",
        "indice_onu": 0.65,
        "observacao_risco": "Bairro sem histórico crítico registrado na matriz local; recomenda-se validar cota da rua.",
    }

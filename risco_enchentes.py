import pandas as pd
from config import BAIRROS_POA, CSV_RISCO_ENCHENTES

# Matriz inicial de referência (Enchentes POA 2024 / Cota de Inundação Guaíba & Gravataí)
# Substitua ou enriqueça com dados oficiais da API GeoPOA (SMAMUS) / Defesa Civil
BAIRROS_ALTO_RISCO = {
    "Arquipelago", "Farrapos", "Humaita", "Navegantes", "Sao Geraldo",
    "Sao Joao", "Anchieta", "Sarandi", "Centro Historico", "Cidade Baixa",
    "Praia de Belas", "Menino Deus", "Floresta", "Marcilio Dias",
    "Santa Maria Goretti", "Ponta Grossa", "Lami", "Belem Novo",
    "Guaruja", "Ipanema", "Espirito Santo", "Serraria", "Cristal"
}

BAIRROS_MEDIO_RISCO = {
    "Azenha", "Santana", "Passo da Areia", "Santa Rosa de Lima",
    "Rubem Berta", "Mario Quintana", "Restinga", "Cavalhada", "Tristeza"
}


def gerar_matriz_risco_ods11(caminho_saida=CSV_RISCO_ENCHENTES):
    registros = []
    for bairro in BAIRROS_POA:
        if bairro in BAIRROS_ALTO_RISCO:
            nivel = "Alto"
            score_resiliencia = 3.5
            obs = "Área historicamente atingida pela mancha de inundação (cota >= 3,0m) ou falha de diques."
        elif bairro in BAIRROS_MEDIO_RISCO:
            nivel = "Medio"
            score_resiliencia = 6.5
            obs = "Risco moderado de alagamento pontual ou isolamento viário em eventos severos."
        else:
            nivel = "Baixo"
            score_resiliencia = 9.0
            obs = "Cota altimétrica elevada; fora da mancha principal de inundação."

        registros.append({
            "bairro": bairro,
            "nivel_risco_enchente": nivel,
            "indice_resiliencia_ods11": score_resiliencia,
            "observacao_risco": obs,
        })

    df = pd.DataFrame(registros)
    df.to_csv(caminho_saida, index=False, encoding="utf-8-sig")
    print(f"Matriz de Risco ODS 11 salva em {caminho_saida} ({len(df)} bairros).")
    return df


if __name__ == "__main__":
    gerar_matriz_risco_ods11()

import re
import pandas as pd
from config import CSV_BRUTO, CSV_TRATADO


def extrair_da_url_chaves(url):
    if "chavesnamao" not in str(url):
        return {}
    m = re.search(r"/imovel/(.*?)/(?:id-)?(\d+)", str(url))
    if not m:
        return {}
    slug = m.group(1)

    area_m = re.search(r"(\d+)m2", slug)
    area = float(area_m.group(1)) if area_m else None

    preco_m = re.search(r"RS(\d+)", slug)
    preco = float(preco_m.group(1)) if preco_m else None

    quartos_m = re.search(r"(\d+)-quarto", slug)
    quartos = float(quartos_m.group(1)) if quartos_m else None

    bairro_m = re.search(r"porto-alegre-([a-z-]+?)(?:-\d+m2|-\d+quarto|$)", slug)
    bairro = bairro_m.group(1).replace("-", " ").title() if bairro_m else None

    return {"preco_url": preco, "area_url": area, "quartos_url": quartos, "bairro_url": bairro}


def corrigir_finalidade_foxter(row):
    titulo = str(row.get("titulo", "")).lower()
    if "à venda" in titulo or "a venda" in titulo or "comprar" in titulo or "venda" in titulo:
        return "venda"
    elif "para alugar" in titulo or "alugar" in titulo or "locação" in titulo or "alocação" in titulo:
        return "aluguel"
    return row["finalidade"]


def assinatura_dedup(row):
    partes = [
        str(row.get("bairro") or "").lower().strip(),
        str(int(row["area_m2"]) if pd.notna(row.get("area_m2")) else ""),
        str(int(row["preco"] // 1000) if pd.notna(row.get("preco")) else ""),
        str(int(row["quartos"]) if pd.notna(row.get("quartos")) else ""),
        str(row.get("tipo_imovel") or "").lower().strip(),
    ]
    s = "|".join(partes).strip("|")
    return s if len(s) > 5 else None


def limpar_base_imoveis(caminho_entrada=CSV_BRUTO, caminho_saida=CSV_TRATADO):
    df = pd.read_csv(caminho_entrada)
    print(f"Total original: {len(df)} registros")

    # 1. Limpa Auxiliadora (dados replicados do header)
    df_aux = df[df["portal"] == "Auxiliadora"]
    df_aux_limpo = df_aux.drop_duplicates(subset=["preco", "area_m2", "bairro"], keep="first")
    df = pd.concat([df[df["portal"] != "Auxiliadora"], df_aux_limpo], ignore_index=True)

    # 2. Resgata dados reais do Chaves pela URL
    mask_chaves = df["portal"] == "Chaves"
    df_chaves = df[mask_chaves].copy()
    dados_url = df_chaves["url"].apply(extrair_da_url_chaves)
    df_chaves = pd.concat([df_chaves.reset_index(drop=True), pd.DataFrame(list(dados_url))], axis=1)

    df_chaves["preco"] = df_chaves["preco_url"].fillna(df_chaves["preco"])
    df_chaves["area_m2"] = df_chaves["area_url"].fillna(df_chaves["area_m2"])
    df_chaves["quartos"] = df_chaves["quartos_url"].fillna(df_chaves["quartos"])
    df_chaves["bairro"] = df_chaves["bairro_url"].fillna(df_chaves["bairro"])
    df_chaves = df_chaves.drop(columns=["preco_url", "area_url", "quartos_url", "bairro_url"], errors="ignore")
    df = pd.concat([df[~mask_chaves], df_chaves], ignore_index=True)

    # 3. Corrige finalidade e deduplica Foxter
    mask_foxter = df["portal"] == "Foxter"
    df_foxter = df[mask_foxter].copy()
    df_foxter["finalidade"] = df_foxter.apply(corrigir_finalidade_foxter, axis=1)
    df_foxter = df_foxter.drop_duplicates(
        subset=["preco", "area_m2", "quartos", "banheiros", "vagas", "bairro", "tipo_imovel"],
        keep="first",
    )
    df = pd.concat([df[~mask_foxter], df_foxter], ignore_index=True)

    # 4. Remove registros com header repetido (Chaves)
    df = df[~((df["preco"] == 5000.0) & (df["portal"] == "Chaves") & (df["bairro"] == "Centro Historico"))]
    df = df[~((df["preco"] == 20000.0) & (df["portal"] == "Chaves") & (df["bairro"] == "Santa Maria Goretti"))]
    df = df[~((df["preco"] == 3031.0) & (df["portal"] == "Chaves") & (df["bairro"] == "Moinhos de Vento"))]

    # 5. Deduplica por URL e remove URLs inválidas
    df = df.drop_duplicates(subset=["url"], keep="first")
    df = df[df["url"].notna() & df["url"].str.contains("http", na=False)]

    # 6. Deduplicação inteligente cross-portal
    df["_assinatura"] = df.apply(assinatura_dedup, axis=1)
    mask_valida = df["_assinatura"].notna()
    df_validos = df[mask_valida].drop_duplicates(subset=["_assinatura"], keep="first")
    df = pd.concat([df_validos, df[~mask_valida]], ignore_index=True).drop(columns=["_assinatura"])

    df.to_csv(caminho_saida, index=False, encoding="utf-8-sig")
    print(f"Base tratada salva em {caminho_saida}: {len(df)} registros únicos.")
    return df


if __name__ == "__main__":
    limpar_base_imoveis()

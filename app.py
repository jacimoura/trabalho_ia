import io
from typing import List, Literal, Optional

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from google import genai
from pydantic import BaseModel, Field

from config import CSV_RISCO_ENCHENTES, CSV_TRATADO, GEMINI_API_KEY, GEMINI_MODEL
from risco_enchentes import gerar_matriz_risco_ods11

app = FastAPI(
    title="Agente Imobiliário & Resiliência Urbana POA",
    description="Arquitetura de 3 camadas para recomendação de imóveis em Porto Alegre com análise de risco de enchentes (ODS 11).",
    version="1.0.0",
)


class FiltrosExtraidos(BaseModel):
    finalidade: Literal["venda", "aluguel"] = Field(default="venda", description="Finalidade da busca")
    bairros: Optional[List[str]] = Field(default=None, description="Lista de bairros desejados em Porto Alegre")
    tipos_imovel: Optional[List[str]] = Field(default=None, description="Ex: Apartamento, Casa, Sobrado, Studio")
    preco_min: Optional[float] = Field(default=None, description="Preço mínimo em R$")
    preco_max: Optional[float] = Field(default=None, description="Preço máximo em R$")
    area_min: Optional[float] = Field(default=None, description="Área mínima em m²")
    quartos_min: Optional[int] = Field(default=None, description="Número mínimo de quartos")
    vagas_min: Optional[int] = Field(default=None, description="Número mínimo de vagas de garagem")
    evitar_alto_risco_enchente: bool = Field(
        default=True,
        description="Se True, exclui bairros com nível de risco 'Alto' de inundação",
    )
    requisitos_implicitos_inferidos: List[str] = Field(
        default_factory=list,
        description="Requisitos deduzidos do contexto do usuário",
    )
    lacunas_informacao: List[str] = Field(
        default_factory=list,
        description="Perguntas/lacunas que ajudariam a refinar a busca (Prompt Reverso)",
    )


class ConsultaRequest(BaseModel):
    prompt: str = Field(..., min_length=5, description="Descrição em linguagem natural do imóvel desejado")
    limite_resultados: int = Field(default=20, ge=1, le=100)


def carregar_bases() -> pd.DataFrame:
    if not CSV_TRATADO.exists():
        raise FileNotFoundError(f"Base tratada não encontrada em {CSV_TRATADO}. Execute pipeline_ingestao.py primeiro.")

    df_imoveis = pd.read_csv(CSV_TRATADO)
    if not CSV_RISCO_ENCHENTES.exists():
        gerar_matriz_risco_ods11()
    df_risco = pd.read_csv(CSV_RISCO_ENCHENTES)

    df = df_imoveis.merge(df_risco, on="bairro", how="left")
    df["nivel_risco_enchente"] = df["nivel_risco_enchente"].fillna("Desconhecido")
    df["indice_resiliencia_ods11"] = df["indice_resiliencia_ods11"].fillna(5.0)
    return df


def interpretar_prompt_gemini(prompt_usuario: str) -> FiltrosExtraidos:
    if not GEMINI_API_KEY:
        raise RuntimeError("Variável de ambiente GEMINI_API_KEY não configurada.")

    client = genai.Client(api_key=GEMINI_API_KEY)
    instrucao = (
        "Você é um Analista de Requisitos Imobiliários em Porto Alegre (RS). "
        "Extraia os filtros objetivos do pedido do usuário, infira requisitos implícitos "
        "e aponte lacunas importantes para refinamento (Prompt Reverso)."
    )

    resp = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=f"{instrucao}\n\nPedido do cliente: {prompt_usuario}",
        config={
            "response_mime_type": "application/json",
            "response_schema": FiltrosExtraidos,
            "temperature": 0.1,
        },
    )
    return FiltrosExtraidos.model_validate_json(resp.text)


def filtrar_e_ranquear(df: pd.DataFrame, filtros: FiltrosExtraidos, limite: int) -> pd.DataFrame:
    res = df[df["finalidade"] == filtros.finalidade].copy()

    if filtros.bairros:
        bairros_norm = [b.lower().strip() for b in filtros.bairros]
        res = res[res["bairro"].fillna("").str.lower().isin(bairros_norm)]

    if filtros.tipos_imovel:
        tipos_norm = [t.lower().strip() for t in filtros.tipos_imovel]
        res = res[res["tipo_imovel"].fillna("").str.lower().isin(tipos_norm)]

    if filtros.preco_min is not None:
        res = res[res["preco"] >= filtros.preco_min]
    if filtros.preco_max is not None:
        res = res[res["preco"] <= filtros.preco_max]
    if filtros.area_min is not None:
        res = res[res["area_m2"] >= filtros.area_min]
    if filtros.quartos_min is not None:
        res = res[res["quartos"] >= filtros.quartos_min]
    if filtros.vagas_min is not None:
        res = res[res["vagas"] >= filtros.vagas_min]
    if filtros.evitar_alto_risco_enchente:
        res = res[res["nivel_risco_enchente"] != "Alto"]

    if res.empty:
        return res

    res["preco_m2"] = (res["preco"] / res["area_m2"]).round(2)
    p_min, p_max = res["preco_m2"].min(), res["preco_m2"].max()
    if p_max > p_min:
        score_custo = 1.0 - ((res["preco_m2"] - p_min) / (p_max - p_min))
    else:
        score_custo = 1.0

    score_ods = res["indice_resiliencia_ods11"] / 10.0
    res["score_recomendacao"] = ((0.65 * score_custo + 0.35 * score_ods) * 100).round(1)

    return res.sort_values(by="score_recomendacao", ascending=False).head(limite)


@app.get("/health")
def health_check():
    return {"status": "ok", "base_carregada": CSV_TRATADO.exists()}


@app.post("/recomendar")
def recomendar_imoveis(req: ConsultaRequest):
    try:
        df = carregar_bases()
        filtros = interpretar_prompt_gemini(req.prompt)
        ranqueados = filtrar_e_ranquear(df, filtros, req.limite_resultados)

        colunas_saida = [
            "score_recomendacao", "portal", "finalidade", "tipo_imovel", "bairro",
            "preco", "area_m2", "preco_m2", "quartos", "banheiros", "vagas",
            "nivel_risco_enchente", "indice_resiliencia_ods11", "url"
        ]
        imoveis_dict = ranqueados[[c for c in colunas_saida if c in ranqueados.columns]].fillna("").to_dict(orient="records")

        return {
            "analise_requisitos": filtros.model_dump(),
            "total_encontrado": len(imoveis_dict),
            "recomendacoes": imoveis_dict,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/recomendar/csv")
def exportar_recomendacoes_csv(req: ConsultaRequest):
    try:
        df = carregar_bases()
        filtros = interpretar_prompt_gemini(req.prompt)
        ranqueados = filtrar_e_ranquear(df, filtros, req.limite_resultados)

        buffer = io.StringIO()
        ranqueados.to_csv(buffer, index=False, encoding="utf-8-sig")
        buffer.seek(0)

        return StreamingResponse(
            iter([buffer.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=recomendacoes_poa.csv"},
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

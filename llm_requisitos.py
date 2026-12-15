import os
from typing import List, Optional, Literal
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
import streamlit as st

MODEL_ID = "gemini-3.5-flash-lite"

class FiltrosImoveis(BaseModel):
    finalidade: Optional[Literal["aluguel", "venda"]] = Field(
        None, description="Finalidade: 'aluguel' ou 'venda'."
    )
    tipos: List[str] = Field(
        default_factory=list,
        description="Lista dentre: Casa, Casa de condominio, Apartamento, Cobertura, Kitnet, Studio, Loft, Sobrado, Terreno."
    )
    preco_max: Optional[float] = Field(None, description="Valor máximo em R$ (aluguel mensal ou valor de compra).")
    quartos_min: Optional[int] = Field(None, description="Número mínimo de quartos.")
    vagas_min: Optional[int] = Field(None, description="Número mínimo de vagas de garagem.")
    bairros: List[str] = Field(
        default_factory=list,
        description="Lista de bairros de Porto Alegre desejados ou inferidos por região."
    )
    keywords_titulo: List[str] = Field(
        default_factory=list,
        description="Palavras-chave extras para buscar na coluna 'titulo' (ex: ['pet', 'quintal', 'pátio', 'varanda', 'mobiliado'])."
    )
    apenas_seguro_enchente: bool = Field(
        False,
        description="True se o usuário demonstrar preocupação com enchentes, alagamentos ou pedir local seguro."
    )

class RespostaAgenteRequisitos(BaseModel):
    acao: Literal["perguntar", "buscar"] = Field(
        description="'perguntar' se faltarem informações essenciais e ainda houver perguntas a fazer; 'buscar' quando já houver critérios suficientes."
    )
    pergunta_curta: Optional[str] = Field(
        None,
        description="Se acao=='perguntar', faça 1 pergunta curta, direta e amigável cobrindo as lacunas (máx. 2 frases)."
    )
    opcoes_rapidas: List[str] = Field(
        default_factory=list,
        description="Se acao=='perguntar', forneça de 2 a 4 botões de resposta rápida curtos para o usuário clicar."
    )
    resumo_requisitos: str = Field(
        description="Resumo técnico curto (Prompt Reverso) do que foi entendido até agora."
    )
    filtros: FiltrosImoveis

def _obter_api_key() -> str:
    try:
        return st.secrets["GEMINI_API_KEY"].strip()
    except Exception:
        return os.environ.get("GEMINI_API_KEY", "").strip()

def analisar_conversa_requisitos(
    historico_mensagens: List[dict],
    bairros_disponiveis: List[str],
    perguntas_ja_feitas: int
) -> RespostaAgenteRequisitos:
    api_key = _obter_api_key()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY não configurada no servidor (st.secrets ou variável de ambiente).")

    client = genai.Client(api_key=api_key)

    system_instruction = f"""
    Você é o Analista de Requisitos Imobiliários de Porto Alegre (ODS 11 - Resiliência Urbana).
    Seu objetivo é transformar o pedido do usuário em filtros exatos para um CSV de imóveis, fazendo no máximo 2 a 4 perguntas curtas antes de buscar.

    REGRAS DE ENGENHARIA DE REQUISITOS:
    1. Perguntas já feitas nesta sessão: {perguntas_ja_feitas} de no máximo 3.
       - Se perguntas_ja_feitas >= 3, você DEVE definir acao="buscar" imediatamente com o que tiver.
       - Se o usuário já informou finalidade (alugar/comprar) E pelo menos mais um critério claro (preço, bairro, tipo ou quartos), defina acao="buscar".
       - Se faltar finalidade (alugar vs. comprar) ou orçamento, defina acao="perguntar" e faça UMA pergunta objetiva com 2 a 4 'opcoes_rapidas' clicáveis.
    2. Inferência de requisitos implícitos:
       - "pet", "cachorro", "gato" -> adicione ["pet", "quintal", "pátio"] em keywords_titulo (se pedir casa, priorize tipos=["Casa", "Casa de condominio"]).
       - "carro" -> vagas_min = 1.
       - "medo de enchente", "sem alagamento", "área alta/segura" -> apenas_seguro_enchente = True.
       - "UniSenac" -> bairros=["Partenon"].
       - Regiões de POA: mapeie para bairros reais presentes nesta base: {bairros_disponiveis[:90]}.
    3. Use apenas os valores válidos para 'tipos': ["Casa", "Casa de condominio", "Apartamento", "Cobertura", "Kitnet", "Studio", "Loft", "Sobrado", "Terreno"].
    """

    conversa_formatada = "\n".join(
        f"{'Usuário' if m['role'] == 'user' else 'Assistente'}: {m['content']}"
        for m in historico_mensagens
    )

    resp = client.models.generate_content(
        model=MODEL_ID,
        contents=conversa_formatada,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            response_mime_type="application/json",
            response_schema=RespostaAgenteRequisitos,
            temperature=0.1,
        ),
    )
    return RespostaAgenteRequisitos.model_validate_json(resp.text)

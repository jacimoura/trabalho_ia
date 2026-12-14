import asyncio
from scraper_imoveis import executar_coleta, exportar_bruto
from limpeza_imoveis import limpar_base_imoveis


def rodar_pipeline_semanal():
    print("=== INICIANDO PIPELINE SEMANAL DE IMÓVEIS ===")
    res = asyncio.run(executar_coleta())
    print("\nResumo da coleta:")
    print(res)
    exportar_bruto()
    limpar_base_imoveis()
    print("=== PIPELINE CONCLUÍDO ===")


if __name__ == "__main__":
    rodar_pipeline_semanal()

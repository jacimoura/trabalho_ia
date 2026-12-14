import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

CIDADE = "Porto Alegre"
UF = "RS"
FINALIDADES = ["aluguel", "venda"]

# Diretórios relativos (compatível com execução local, Docker e CI/CD)
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("DATA_DIR", BASE_DIR / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

ARQUIVO_DB = DATA_DIR / "imoveis.sqlite3"
CSV_BRUTO = DATA_DIR / "imoveis_poa.csv"
CSV_TRATADO = DATA_DIR / "imoveis_poa_TRATADO.csv"
CSV_RISCO_ENCHENTES = DATA_DIR / "risco_enchentes_poa.csv"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = "gemini-3.5-flash-lite"

# Configurações do Scraper
HEADLESS = os.getenv("HEADLESS", "true").lower() == "true"
ESPERA_APOS_ABRIR = 3.0
MAX_PAGINAS_POR_SEED = 200
MAX_SCROLLS = 10
SCROLLS_ESTAVEIS = 3

BAIRROS_POA = [
    "Abertura dos Morros", "Agronomia", "Anchieta", "Arquipelago", "Auxiliadora",
    "Azenha", "Bela Vista", "Belem Novo", "Belem Velho", "Boa Vista", "Bom Fim",
    "Bom Jesus", "Camaqua", "Cascata", "Cavalhada", "Centro Historico",
    "Chacara das Pedras", "Cidade Baixa", "Cristal", "Cristo Redentor",
    "Espirito Santo", "Farrapos", "Farroupilha", "Floresta", "Gloria", "Guaruja",
    "Higienopolis", "Hipica", "Humaita", "Independencia", "Ipanema",
    "Jardim Botanico", "Jardim Carvalho", "Jardim do Salso", "Jardim Europa",
    "Jardim Floresta", "Jardim Itu", "Jardim Lindoia", "Jardim Sao Pedro",
    "Jardim Sabara", "Lageado", "Lami", "Lomba do Pinheiro", "Marcilio Dias",
    "Medianeira", "Menino Deus", "Moinhos de Vento", "Mario Quintana",
    "Mont Serrat", "Morro Santana", "Navegantes", "Nonoai", "Partenon",
    "Passo da Areia", "Passo das Pedras", "Pedra Redonda", "Petropolis",
    "Ponta Grossa", "Praia de Belas", "Protasio Alves", "Restinga", "Rubem Berta",
    "Santa Cecilia", "Santa Maria Goretti", "Santa Tereza", "Santana",
    "Santo Antonio", "Sarandi", "Serraria", "Setimo Ceu", "Sao Geraldo",
    "Sao Joao", "Sao Jose", "Sao Sebastiao", "Teresopolis", "Tristeza",
    "Tres Figueiras", "Vila Assuncao", "Vila Conceicao", "Vila Ipiranga",
    "Vila Jardim", "Vila Joao Pessoa", "Vila Nova"
]

BAIRROS_SLUG = [
    "abertura-dos-morros", "agronomia", "anchieta", "arquipelago", "auxiliadora",
    "azenha", "bela-vista", "belem-novo", "belem-velho", "boa-vista", "bom-fim",
    "bom-jesus", "camaqua", "cascata", "cavalhada", "centro-historico",
    "chacara-das-pedras", "cidade-baixa", "cristal", "cristo-redentor",
    "espirito-santo", "farrapos", "farroupilha", "floresta", "gloria", "guaruja",
    "higienopolis", "hipica", "humaita", "independencia", "ipanema",
    "jardim-botanico", "jardim-carvalho", "jardim-do-salso", "jardim-europa",
    "jardim-floresta", "jardim-itu", "jardim-lindoia", "jardim-sao-pedro",
    "jardim-sabara", "lageado", "lami", "lomba-do-pinheiro", "marcilio-dias",
    "medianeira", "menino-deus", "moinhos-de-vento", "mario-quintana",
    "mont-serrat", "morro-santana", "navegantes", "nonoai", "partenon",
    "passo-da-areia", "passo-das-pedras", "pedra-redonda", "petropolis",
    "ponta-grossa", "praia-de-belas", "protasio-alves", "restinga", "rubem-berta",
    "santa-cecilia", "santa-maria-goretti", "santa-tereza", "santana",
    "santo-antonio", "sarandi", "serraria", "setimo-ceu", "sao-geraldo",
    "sao-joao", "sao-jose", "sao-sebastiao", "teresopolis", "tristeza",
    "tres-figueiras", "vila-assuncao", "vila-conceicao", "vila-ipiranga",
    "vila-jardim", "vila-joao-pessoa", "vila-nova"
]

PORTAIS = [
    {
        "nome": "Auxiliadora",
        "base": "https://www.auxiliadorapredial.com.br",
        "urls": {
            "aluguel": [
                "https://www.auxiliadorapredial.com.br/alugar/residencial/rs+porto-alegre",
                "https://www.auxiliadorapredial.com.br/alugar/comercial/rs%2Bporto-alegre",
            ],
            "venda": [
                "https://www.auxiliadorapredial.com.br/comprar/residencial/rs+porto-alegre",
                "https://www.auxiliadorapredial.com.br/comprar/comercial/rs%2Bporto-alegre",
            ],
        },
        "detalhe_regex": r"/(?:imovel|imoveis)/",
        "fatiar": False,
    },
    {
        "nome": "Chaves",
        "base": "https://www.chavesnamao.com.br",
        "urls": {
            "aluguel": "https://www.chavesnamao.com.br/imoveis-para-alugar/rs-porto-alegre/",
            "venda": "https://www.chavesnamao.com.br/imoveis-a-venda/rs-porto-alegre/",
        },
        "detalhe_regex": r"(?:-id-\d+|/imovel/)",
        "fatiar": "preco",
    },
    {
        "nome": "Foxter",
        "base": "https://www.foxterciaimobiliaria.com.br",
        "urls": {
            "venda": "https://www.foxterciaimobiliaria.com.br/imoveis/a-venda/em-porto-alegre-rs",
            "aluguel": "https://www.foxterciaimobiliaria.com.br/imoveis/a-locar/em-porto-alegre-rs",
        },
        "detalhe_regex": r"/imovel/",
        "fatiar": False,
    },
    {
        "nome": "Freire",
        "base": "https://www.freireimoveis.com.br",
        "urls": {
            "venda": "https://www.freireimoveis.com.br/black-freire",
            "aluguel": "https://www.freireimoveis.com.br/black-freire",
        },
        "detalhe_regex": r"/(?:imovel|imoveis)/",
        "fatiar": False,
    },
    {
        "nome": "Loft",
        "base": "https://loft.com.br",
        "urls": {
            "venda": "https://loft.com.br/venda/imoveis/rs/porto-alegre",
            "aluguel": "https://loft.com.br/aluguel/imoveis/rs/porto-alegre",
        },
        "detalhe_regex": r"/imovel/",
        "fatiar": False,
    },
    {
        "nome": "QuintoAndar",
        "base": "https://www.quintoandar.com.br",
        "urls": {
            "aluguel": "https://www.quintoandar.com.br/alugar/imovel/porto-alegre-rs-brasil",
            "venda": "https://www.quintoandar.com.br/comprar/imovel/porto-alegre-rs-brasil",
        },
        "detalhe_regex": r"/imovel/\d+",
        "fatiar": "bairro",
    },
]

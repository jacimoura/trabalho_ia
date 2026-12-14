import asyncio
import hashlib
import json
import random
import re
import sqlite3
import unicodedata
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit, urlunsplit, parse_qsl, urlencode

import pandas as pd
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

from config import (
    ARQUIVO_DB,
    BAIRROS_POA,
    BAIRROS_SLUG,
    CIDADE,
    CSV_BRUTO,
    ESPERA_APOS_ABRIR,
    FINALIDADES,
    HEADLESS,
    MAX_PAGINAS_POR_SEED,
    MAX_SCROLLS,
    PORTAIS,
    SCROLLS_ESTAVEIS,
    UF,
)

CAMPOS = [
    "portal", "finalidade", "cidade", "uf", "bairro", "tipo_imovel",
    "preco", "area_m2", "quartos", "banheiros", "vagas", "url",
    "titulo", "coletado_em"
]


# ---------------- UTILS ----------------
def sem_acento(v):
    return "".join(c for c in unicodedata.normalize("NFD", str(v)) if unicodedata.category(c) != "Mn")


def slug_txt(v):
    return re.sub(r"[^a-z0-9]+", " ", sem_acento(v).lower()).strip()


def agora_iso():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def normalizar_url(url):
    p = urlsplit(url)
    q = [
        (k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
        if not k.lower().startswith("utm_")
        and k.lower() not in {"gclid", "fbclid", "mc_cid", "mc_eid", "referrer", "source"}
    ]
    q.sort()
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/") or "/", urlencode(q, doseq=True), ""))


def mesmo_portal(a, b):
    def raiz(h):
        h = (h or "").lower().split(":")[0]
        p = h.split(".")
        if len(p) >= 3 and p[-2:] in (["com", "br"], ["org", "br"], ["net", "br"]):
            return ".".join(p[-3:])
        return ".".join(p[-2:]) if len(p) >= 2 else h

    return raiz(urlsplit(a).netloc) == raiz(urlsplit(b).netloc)


def numero_brl(v):
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = re.sub(r"[^0-9,.-]", "", str(v)).strip()
    if not s:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s):
        s = s.replace(".", "")
    try:
        n = float(s)
        return n if n >= 0 else None
    except ValueError:
        return None


def extrair_preco(texto, finalidade):
    rx = re.compile(r"R\$\s*(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:,\d{1,2})?)", re.I)
    cands = []
    for m in rx.finditer(texto or ""):
        antes = texto[max(0, m.start() - 80):m.start()] or ""
        if re.search(r"(?:condom[ií]nio|iptu|taxa|seguro)\s*:?\s*$", antes, re.I):
            continue
        v = numero_brl(m.group(1))
        if v is None:
            continue
        s = 0
        depois = (texto[m.end():m.end() + 80] or "").lower()
        if "/mês" in depois or "/mes" in depois:
            s += 18 if finalidade == "aluguel" else -18
        cands.append((s, m.start(), v))
    if not cands:
        return None
    cands.sort(key=lambda x: (-x[0], x[1]))
    return cands[0][2]


def extrair_area(texto):
    for m in re.finditer(r"(?<!\d)(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[,.]\d+)?)\s*m(?:²|2)\b", texto or "", re.I):
        n = numero_brl(m.group(1))
        if n is not None and 5 <= n <= 100000:
            return n
    return None


def extrair_bairro(texto):
    alvo = slug_txt(texto)
    for b in sorted(BAIRROS_POA, key=lambda x: len(slug_txt(x)), reverse=True):
        if re.search(rf"\b{re.escape(slug_txt(b))}\b", alvo):
            return b
    return None


def extrair_tipo(texto):
    tipos = [
        ("Casa de condominio", r"casa (?:de|em) condom[ií]nio"),
        ("Apartamento", r"apartamento|apto\b"),
        ("Kitnet", r"kitnet|quitinete|jk\b"),
        ("Studio", r"studio|est[uú]dio"),
        ("Loft", r"loft"),
        ("Cobertura", r"cobertura"),
        ("Sobrado", r"sobrado"),
        ("Casa", r"\bcasa\b"),
        ("Terreno", r"terreno|lote"),
        ("Sala", r"sala"),
        ("Loja", r"loja|ponto comercial"),
        ("Galpao", r"galp[aã]o"),
        ("Predio", r"pr[eé]dio"),
        ("Chacara", r"fazenda|ch[aá]cara"),
    ]
    for n, rx in tipos:
        if re.search(rx, texto or "", re.I):
            return n
    return None


def extrair_campos(texto, finalidade):
    t = re.sub(r"\s+", " ", texto or "").strip()
    m_q = re.search(r"(\d+)\s*(?:quartos?|dorms?\.?|dormit[oó]rios?)", t, re.I)
    m_b = re.search(r"(\d+)\s*(?:banheiros?|wc\b)", t, re.I)
    m_v = re.search(r"(\d+)\s*(?:vagas?|garagens?)", t, re.I)
    return {
        "preco": extrair_preco(t, finalidade),
        "area_m2": extrair_area(t),
        "quartos": int(m_q.group(1)) if m_q else None,
        "banheiros": int(m_b.group(1)) if m_b else None,
        "vagas": int(m_v.group(1)) if m_v else None,
        "bairro": extrair_bairro(t),
        "tipo_imovel": extrair_tipo(t),
        "cidade_anuncio": "Porto Alegre" if re.search(r"porto\s+alegre", t, re.I) else None,
        "uf_anuncio": "RS" if re.search(r"\bRS\b|Rio Grande do Sul", t, re.I) else None,
    }


# ---------------- DB ----------------
def conectar_db():
    con = sqlite3.connect(ARQUIVO_DB, timeout=60)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA busy_timeout=60000")
    return con


def inicializar_db():
    with conectar_db() as con:
        con.execute(
            "CREATE TABLE IF NOT EXISTS anuncios ("
            "portal TEXT NOT NULL, finalidade TEXT NOT NULL, url TEXT NOT NULL, "
            "dados_json TEXT NOT NULL, atualizado_em TEXT, "
            "PRIMARY KEY (portal, finalidade, url))"
        )


def salvar_anuncios(regs):
    if not regs:
        return
    with conectar_db() as con:
        for r in regs:
            chave = (r["portal"], r["finalidade"], normalizar_url(r["url"]))
            row = con.execute(
                "SELECT dados_json FROM anuncios WHERE portal=? AND finalidade=? AND url=?",
                chave,
            ).fetchone()
            combinado = json.loads(row["dados_json"]) if row else {}
            for k, v in r.items():
                if v is not None and v != "":
                    combinado[k] = v
            combinado["coletado_em"] = agora_iso()
            con.execute(
                "INSERT INTO anuncios (portal, finalidade, url, dados_json, atualizado_em) "
                "VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(portal, finalidade, url) DO UPDATE SET "
                "dados_json=excluded.dados_json, atualizado_em=excluded.atualizado_em",
                (*chave, json.dumps(combinado, ensure_ascii=False, default=str), agora_iso()),
            )


def ler_anuncios():
    with conectar_db() as con:
        return [json.loads(r[0]) for r in con.execute("SELECT dados_json FROM anuncios").fetchall()]


# ---------------- FATIAS & PARSER ----------------
def gerar_fatias(portal, finalidade):
    nome = portal["nome"]
    fatiar = portal.get("fatiar")
    if fatiar == "bairro" and nome == "QuintoAndar":
        base = "https://www.quintoandar.com.br" + ("/alugar" if finalidade == "aluguel" else "/comprar") + "/imovel/"
        return [f"{base}{b}-porto-alegre-rs-brasil" for b in BAIRROS_SLUG]
    if fatiar == "preco" and nome == "Chaves":
        base = (
            "https://www.chavesnamao.com.br/imoveis-para-alugar/rs-porto-alegre/"
            if finalidade == "aluguel"
            else "https://www.chavesnamao.com.br/imoveis-a-venda/rs-porto-alegre/"
        )
        faixas = (
            [(0, 1000), (1000, 2000), (2000, 3500), (3500, 5000), (5000, 999999)]
            if finalidade == "aluguel"
            else [(0, 200000), (200000, 400000), (400000, 700000), (700000, 1200000), (1200000, 99999999)]
        )
        return [f"{base}?precoMin={a}&precoMax={b}" for a, b in faixas]
    u = portal["urls"][finalidade]
    return [u] if isinstance(u, str) else list(u)


def extrair_anuncios(html, portal, finalidade, url_base):
    soup = BeautifulSoup(html, "lxml")
    padrao = re.compile(portal["detalhe_regex"], re.I)
    out = {}
    for a in soup.select("a[href]"):
        href = (a.get("href") or "").strip()
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        url = normalizar_url(urljoin(url_base, href))
        if not mesmo_portal(url, portal["base"]) or not padrao.search(urlsplit(url).path):
            continue
        atual, melhor = a, a
        for _ in range(8):
            pai = atual.parent
            if pai is None or getattr(pai, "name", None) in ("body", "html"):
                break
            txt = pai.get_text(" ", strip=True)
            if len(txt) > 8000:
                break
            if txt:
                melhor = pai
            atual = pai
        texto = re.sub(r"\s+", " ", melhor.get_text(" ", strip=True)).strip()
        if url not in out or len(texto) > len(out[url].get("titulo", "")):
            campos = extrair_campos(texto, finalidade)
            out[url] = {
                "portal": portal["nome"],
                "finalidade": finalidade,
                "cidade": CIDADE,
                "uf": UF,
                **campos,
                "url": url,
                "titulo": texto[:240],
                "coletado_em": agora_iso(),
            }
    return list(out.values())


def antibot(html, texto):
    a = ((html or "")[:400000] + " " + (texto or "")[:3000]).lower()
    return any(
        s in a
        for s in ["captcha", "verify you are human", "acesso negado", "access denied", "request blocked", "unusual traffic"]
    )


def pagina_vazia(texto):
    t = slug_txt(texto)
    return any(
        slug_txt(f) in t
        for f in ["nenhum imovel encontrado", "sem resultados", "nenhum resultado encontrado", "nao encontramos", "nao ha imoveis"]
    )


# ---------------- PLAYWRIGHT HELPERS ----------------
async def expandir_page(page):
    anterior = await page.evaluate("() => document.querySelectorAll('a[href]').length")
    est = 0
    for _ in range(MAX_SCROLLS):
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await page.wait_for_timeout(700)
        atual = await page.evaluate("() => document.querySelectorAll('a[href]').length")
        if atual == anterior:
            est += 1
        else:
            est = 0
        anterior = atual
        if est >= SCROLLS_ESTAVEIS:
            break


async def _hash_links(page):
    try:
        return await page.evaluate(
            "() => {"
            "const hrefs = Array.from(document.querySelectorAll('a[href]')).map(a => a.href).sort();"
            "let h = 0; const s = hrefs.join('|');"
            "for (let i = 0; i < s.length; i++) { h = ((h << 5) - h) + s.charCodeAt(i); h |= 0; }"
            "return h.toString() + ':' + hrefs.length;"
            "}"
        )
    except Exception:
        return ""


async def tentar_proxima_pagina(page, portal_nome):
    hash_antes = await _hash_links(page)
    url_antes = page.url

    if portal_nome == "Auxiliadora":
        try:
            clicou = await page.evaluate(
                "() => {"
                "const elementos = Array.from(document.querySelectorAll('a, button, span, li, div'));"
                "for (let el of elementos) {"
                "  if (el.textContent.trim() === '2' && el.offsetParent !== null) { el.click(); return true; }"
                "}"
                "return false; }"
            )
            if clicou:
                await page.wait_for_timeout(5000)
                if page.url != url_antes or await _hash_links(page) != hash_antes:
                    return True, "js-clique-numero-2"
        except Exception:
            pass

        try:
            clicou_seta = await page.evaluate(
                "() => {"
                "const elementos = Array.from(document.querySelectorAll('a, button, span, li, div, svg, i'));"
                "for (let el of elementos) {"
                "  const txt = el.textContent.trim();"
                "  if (txt === '>' || txt === '»' || txt === 'Próxima' || txt === 'Próximo') { el.click(); return true; }"
                "}"
                "return false; }"
            )
            if clicou_seta:
                await page.wait_for_timeout(5000)
                if page.url != url_antes or await _hash_links(page) != hash_antes:
                    return True, "js-clique-seta"
        except Exception:
            pass

    if portal_nome == "Chaves":
        m = re.search(r"[?&]pg=(\d+)", url_antes)
        n = int(m.group(1)) + 1 if m else 2
        nova_url = re.sub(r"[?&]pg=\d+", "", url_antes)
        sep = "&" if "?" in nova_url else "?"
        nova_url = f"{nova_url}{sep}pg={n}"
        try:
            await page.goto(nova_url, wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_timeout(3000)
            if page.url != url_antes or await _hash_links(page) != hash_antes:
                return True, f"url pg={n}"
        except Exception:
            pass

    try:
        for txt in ["Próxima", "Próximo", ">", "»", "Next"]:
            btn = page.locator(f"a:has-text('{txt}'), button:has-text('{txt}')").first
            if await btn.count() > 0 and await btn.is_visible():
                await btn.click(timeout=2000)
                await page.wait_for_timeout(3000)
                if page.url != url_antes or await _hash_links(page) != hash_antes:
                    return True, txt
    except Exception:
        pass

    await page.wait_for_timeout(1000)
    if await _hash_links(page) != hash_antes:
        return True, "js-dom-mudou"

    return False, "sem botão"


async def processar_portal(ctx, portal, finalidade):
    nome = portal["nome"]
    seeds = gerar_fatias(portal, finalidade)
    print(f"\n[{nome} | {finalidade}] {len(seeds)} seed(s)")
    total_unicos = 0
    bloqueado = False
    urls_vistas = set()

    for seed in seeds:
        if bloqueado:
            break
        print(f"  → {seed}")
        page = await ctx.new_page()
        try:
            try:
                resp = await page.goto(seed, wait_until="domcontentloaded", timeout=90000)
            except Exception as e:
                print(f"    falha ao abrir: {type(e).__name__}")
                continue

            st = resp.status if resp else None
            if st in (403, 429, 503):
                print(f"    BLOQUEADO HTTP {st}")
                bloqueado = True
                break

            await page.wait_for_timeout(int(ESPERA_APOS_ABRIR * 1000))
            paginas = 0
            sigs_vistas = set()

            while paginas < MAX_PAGINAS_POR_SEED:
                await expandir_page(page)
                html = await page.content()
                try:
                    texto = await page.locator("body").inner_text(timeout=5000)
                except Exception:
                    texto = ""

                if antibot(html, texto):
                    print("    BLOQUEADO (antibot)")
                    bloqueado = True
                    break

                try:
                    regs = extrair_anuncios(html, portal, finalidade, page.url)
                except Exception as e:
                    print(f"    parser falhou: {e}")
                    break

                sig = hashlib.sha1("|".join(sorted(r["url"] for r in regs)).encode()).hexdigest() if regs else None
                if sig and sig in sigs_vistas:
                    print(f"    página {paginas+1} idêntica à anterior — fim")
                    break
                if sig:
                    sigs_vistas.add(sig)

                if not regs:
                    print(f"    página {paginas+1}: {'vazia' if pagina_vazia(texto) else '0 anúncios'}")
                    break

                novos = [r for r in regs if r["url"] not in urls_vistas]
                if novos:
                    salvar_anuncios(novos)
                    urls_vistas.update(r["url"] for r in novos)
                    total_unicos += len(novos)
                print(f"    página {paginas+1}: {len(regs)} anúncios ({len(novos)} novos)")

                paginas += 1
                avancou, motivo = await tentar_proxima_pagina(page, nome)
                if not avancou:
                    print(f"    → {motivo}")
                    break
                await page.wait_for_timeout(random.randint(1500, 3000))
        except Exception as e:
            print(f"    ERRO: {type(e).__name__}: {e}")
        finally:
            await page.close()

    print(f"[{nome} | {finalidade}] FINALIZADO — {total_unicos} únicos")
    return {"portal": nome, "finalidade": finalidade, "anuncios": total_unicos, "bloqueado": bloqueado}


async def executar_coleta():
    inicializar_db()
    resultados = []
    async with async_playwright() as pw:
        nav = await pw.chromium.launch(
            headless=HEADLESS,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-blink-features=AutomationControlled"],
        )
        ctx = await nav.new_context(
            locale="pt-BR",
            timezone_id="America/Sao_Paulo",
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        )
        try:
            for portal in PORTAIS:
                for fin in FINALIDADES:
                    print("\n" + "=" * 70 + f"\n{portal['nome']} | {fin}\n" + "=" * 70)
                    try:
                        r = await processar_portal(ctx, portal, fin)
                        resultados.append(r)
                    except Exception as e:
                        resultados.append({"portal": portal["nome"], "finalidade": fin, "erro": f"{type(e).__name__}: {e}"})
        finally:
            await ctx.close()
            await nav.close()
    return pd.DataFrame(resultados)


def exportar_bruto():
    regs = ler_anuncios()
    if not regs:
        print("\nNENHUM ANÚNCIO COLETADO.")
        return pd.DataFrame()
    df = pd.DataFrame(regs)
    for c in CAMPOS:
        if c not in df.columns:
            df[c] = None
    df = df[[c for c in CAMPOS if c in df.columns]].copy()
    for c in ["preco", "area_m2", "quartos", "banheiros", "vagas"]:
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df.to_csv(CSV_BRUTO, index=False, encoding="utf-8-sig")
    print(f"\nCSV Bruto salvo: {CSV_BRUTO} | {len(df)} registros | {df['portal'].nunique()} portais")
    return df


if __name__ == "__main__":
    res = asyncio.run(executar_coleta())
    print(res)
    exportar_bruto()

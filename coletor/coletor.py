#!/usr/bin/env python3
"""
Coletor de cotações do boi gordo por praça.

Lê as páginas públicas de cotação do Notícias Agrícolas (que republicam
Scot Consultoria, Cepea/Esalq, IMEA e Datagro), normaliza por estado/região
e grava site/dados.json, mantendo um histórico diário por praça.

Uso:
    python coletor.py                    # coleta e grava ../site/dados.json
    python coletor.py --saida outro.json
    python coletor.py --arquivo-scot pagina.html   # testa com HTML salvo

IMPORTANTE: os dados são de terceiros. Para uso comercial (app pago,
anúncios, revenda), peça autorização às fontes ou contrate o feed oficial.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

BASE = "https://www.noticiasagricolas.com.br/cotacoes/boi-gordo/"
FONTES = {
    "scot": BASE + "boi-gordo-scot-consultoria",
    "cepea": BASE + "boi-gordo-indicador-esalq-bmf",
    "imea": BASE + "boi-a-vista-imea",
    "datagro": BASE + "indicador-do-boi",
}
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; BoiGordoApp/1.0; +coleta diaria)",
    "Accept-Language": "pt-BR,pt;q=0.9",
}
DIAS_HISTORICO = 120

UFS = {
    "AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia",
    "CE": "Ceará", "DF": "Distrito Federal", "ES": "Espírito Santo", "GO": "Goiás",
    "MA": "Maranhão", "MT": "Mato Grosso", "MS": "Mato Grosso do Sul",
    "MG": "Minas Gerais", "PA": "Pará", "PB": "Paraíba", "PR": "Paraná",
    "PE": "Pernambuco", "PI": "Piauí", "RJ": "Rio de Janeiro",
    "RN": "Rio Grande do Norte", "RS": "Rio Grande do Sul", "RO": "Rondônia",
    "RR": "Roraima", "SC": "Santa Catarina", "SP": "São Paulo", "SE": "Sergipe",
    "TO": "Tocantins",
}


def sem_acento(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower()


NOME_PARA_UF = {sem_acento(v): k for k, v in UFS.items()}
NOME_PARA_UF.update({"sul de minas": "MG", "triangulo": "MG", "goiania": "GO", "cuiaba": "MT"})


def uf_da_praca(nome: str) -> str | None:
    """'SP Barretos' -> SP ; 'Alagoas' -> AL ; 'SC' -> SC."""
    n = nome.strip().rstrip("*").strip()
    m = re.match(r"^([A-Z]{2})\b", n)
    if m and m.group(1) in UFS:
        return m.group(1)
    chave = sem_acento(re.sub(r"\(.*?\)", "", n)).strip()
    if chave in NOME_PARA_UF:
        return NOME_PARA_UF[chave]
    for nome_uf, uf in NOME_PARA_UF.items():
        if chave.startswith(nome_uf):
            return uf
    return None


def num(txt: str) -> float | None:
    t = txt.strip().replace("R$", "").replace("%", "").replace(".", "").replace(",", ".").strip()
    try:
        return float(t)
    except ValueError:
        return None


def baixar(url: str, tentativas: int = 3) -> str:
    erro = None
    for i in range(tentativas):
        try:
            r = requests.get(url, headers=HEADERS, timeout=30)
            r.raise_for_status()
            r.encoding = r.apparent_encoding or "utf-8"
            return r.text
        except requests.RequestException as e:  # noqa: PERF203
            erro = e
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"Falha ao baixar {url}: {erro}")


DATA_RE = re.compile(r"(\d{2})/(\d{2})/(\d{4})")


def tabelas_com_data(html: str):
    """Devolve [(data_iso, cabecalho[], linhas[[...]])] na ordem da página (mais recente primeiro)."""
    soup = BeautifulSoup(html, "html.parser")
    saida = []
    for tab in soup.find_all("table"):
        # data: procura no bloco da cotação ou no texto imediatamente anterior
        data = None
        bloco = tab.find_parent(class_=re.compile("cotacao")) or tab.parent
        alvo = bloco.find(class_=re.compile("fechamento|data")) if bloco else None
        textos = [alvo.get_text(" ")] if alvo else []
        prev = tab.find_previous(string=DATA_RE)
        if prev:
            textos.append(str(prev))
        for t in textos:
            m = DATA_RE.search(t)
            if m:
                data = f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
                break
        cab = [th.get_text(" ", strip=True) for th in tab.select("thead th")] or \
              [c.get_text(" ", strip=True) for c in tab.find("tr").find_all(["th", "td"])]
        linhas = []
        for tr in tab.select("tbody tr") or tab.find_all("tr")[1:]:
            cels = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
            if cels and any(cels):
                linhas.append(cels)
        saida.append((data, cab, linhas))
    return saida


def col(cab: list[str], *chaves: str) -> int | None:
    for i, c in enumerate(cab):
        cn = sem_acento(c)
        if all(k in cn for k in chaves):
            return i
    return None


def parse_scot(html: str) -> dict:
    tabs = tabelas_com_data(html)
    if not tabs:
        raise ValueError("Nenhuma tabela da Scot encontrada")
    data, cab, linhas = tabs[0]
    i_bv = col(cab, "boi", "vista")
    i_bp = col(cab, "boi", "prazo")
    i_vv = col(cab, "vaca", "vista")
    pracas = []
    for l in linhas:
        nome = l[0]
        uf = uf_da_praca(nome)
        unidade = "R$/kg" if "(kg)" in nome.lower() or uf == "RS" else "R$/@"
        g = lambda i: num(l[i]) if i is not None and i < len(l) else None  # noqa: E731
        pracas.append({
            "praca": re.sub(r"\s*\(kg\)", "", nome).rstrip("*").strip(),
            "uf": uf,
            "boi_vista": g(i_bv if i_bv is not None else 1),
            "boi_prazo": g(i_bp),
            "vaca_vista": g(i_vv),
            "unidade": unidade,
        })
    return {"fonte": "Scot Consultoria", "data": data, "pracas": pracas}


def parse_simples(html: str, fonte: str) -> dict:
    """Tabelas 'Praça/Estado | Valor | Variação' (Datagro, IMEA, Cepea)."""
    tabs = tabelas_com_data(html)
    if not tabs:
        return {"fonte": fonte, "data": None, "itens": []}
    data, cab, linhas = tabs[0]
    itens = []
    for l in linhas:
        if len(l) < 2:
            continue
        valor = num(l[1])
        if valor is None:
            continue
        var = num(l[2]) if len(l) > 2 else None
        itens.append({"nome": l[0], "uf": uf_da_praca(l[0]), "valor": valor, "variacao": var})
    return {"fonte": fonte, "data": data, "itens": itens}


def atualizar_historico(anterior: dict, scot: dict) -> dict:
    hist = anterior.get("historico", {}) if anterior else {}
    data = scot.get("data")
    if not data:
        return hist
    for p in scot["pracas"]:
        if p["boi_vista"] is None:
            continue
        serie = [x for x in hist.get(p["praca"], []) if x[0] != data]
        serie.append([data, p["boi_vista"]])
        serie.sort()
        hist[p["praca"]] = serie[-DIAS_HISTORICO:]
    return hist


def coletar(arquivo_scot: str | None = None) -> dict:
    resultado: dict = {"atualizado_em": datetime.now(timezone.utc).isoformat(timespec="minutes")}
    html_scot = Path(arquivo_scot).read_text(encoding="utf-8") if arquivo_scot else baixar(FONTES["scot"])
    resultado["scot"] = parse_scot(html_scot)
    if not arquivo_scot:
        for chave, nome in (("cepea", "Cepea/Esalq"), ("imea", "IMEA"), ("datagro", "Datagro")):
            try:
                resultado[chave] = parse_simples(baixar(FONTES[chave]), nome)
            except Exception as e:  # uma fonte fora do ar não derruba a coleta
                print(f"[aviso] {nome}: {e}", file=sys.stderr)
    return resultado


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--saida", default=str(Path(__file__).resolve().parent.parent / "site" / "dados.json"))
    ap.add_argument("--arquivo-scot", help="HTML salvo da página da Scot (para testes)")
    a = ap.parse_args()

    saida = Path(a.saida)
    anterior = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    novo = coletar(a.arquivo_scot)
    if len(novo["scot"]["pracas"]) < 5:
        print("Poucas praças lidas — layout do site pode ter mudado. Mantendo dados anteriores.", file=sys.stderr)
        return 1
    # mantém fontes secundárias antigas se a coleta de hoje falhou
    for k in ("cepea", "imea", "datagro"):
        if k not in novo and k in anterior:
            novo[k] = anterior[k]
    novo["historico"] = atualizar_historico(anterior, novo["scot"])
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(json.dumps(novo, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"OK: {len(novo['scot']['pracas'])} praças, data {novo['scot']['data']} -> {saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

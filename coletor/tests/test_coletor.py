import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import coletor as c  # noqa: E402

HTML = (Path(__file__).parent / "fixture_scot.html").read_text(encoding="utf-8")


def test_uf():
    assert c.uf_da_praca("SP Barretos") == "SP"
    assert c.uf_da_praca("Alagoas") == "AL"
    assert c.uf_da_praca("Roraima") == "RR"
    assert c.uf_da_praca("MT Cuiabá*") == "MT"
    assert c.uf_da_praca("RS Oeste (kg)") == "RS"
    assert c.uf_da_praca("SC") == "SC"


def test_num():
    assert c.num("391,00") == 391.0
    assert c.num("R$ 3.694,65") == 3694.65
    assert c.num("-0,05%") == -0.05


def test_scot():
    d = c.parse_scot(HTML)
    assert d["data"] == "2026-12-09"
    assert len(d["pracas"]) == 33
    sp = d["pracas"][0]
    assert sp == {"praca": "SP Barretos", "uf": "SP", "boi_vista": 391.0, "boi_prazo": 395.0,
                  "vaca_vista": 371.0, "unidade": "R$/@"}
    rs = [p for p in d["pracas"] if p["uf"] == "RS"]
    assert rs[0]["unidade"] == "R$/kg" and rs[0]["praca"] == "RS Oeste"
    assert all(p["uf"] for p in d["pracas"])


def test_historico():
    d = c.parse_scot(HTML)
    h = c.atualizar_historico({"historico": {"SP Barretos": [["2026-12-08", 389.0]]}}, d)
    assert h["SP Barretos"] == [["2026-12-08", 389.0], ["2026-12-09", 391.0]]
    h2 = c.atualizar_historico({"historico": h}, d)  # rodar 2x no mesmo dia não duplica
    assert len(h2["SP Barretos"]) == 2

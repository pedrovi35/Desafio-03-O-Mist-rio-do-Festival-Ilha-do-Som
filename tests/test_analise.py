"""Testes: números de conferência da aba LEIA-ME e regras do roteiro do ponto crítico."""
import sys
from pathlib import Path

import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

import analise as a  # noqa: E402


@pytest.fixture(scope="module")
def vendas():
    return a.limpar_vendas()


@pytest.fixture(scope="module")
def relatos_teste():
    return a.preparar_relatos(RAIZ / "data" / "relatos_teste.csv")


def test_numeros_de_conferencia(vendas, relatos_teste):
    v, antes = vendas
    conf = a.conferir(v, antes, a.cruzar(v, relatos_teste))
    assert conf["ok"].all(), conf[~conf["ok"]]


def test_nomes_padronizados(vendas):
    v, _ = vendas
    assert sorted(v["setor"].unique()) == sorted(a.SETORES)
    assert sorted(v["faixa_horaria"].unique()) == a.FAIXAS
    assert v["estoque_zerado"].isin([True, False]).all()


def test_faixa_horaria_dos_relatos():
    assert a.faixa_da_hora(16) == "16h - 18h"
    assert a.faixa_da_hora(19) == "18h - 20h"
    assert a.faixa_da_hora(20) == "20h - 22h"
    assert a.faixa_da_hora(23) == "22h - 00h"
    assert pd.isna(a.faixa_da_hora(15))


def test_so_pontos_de_venda_e_tags_de_problema_contam(relatos_teste):
    problema = relatos_teste[relatos_teste["eh_problema"]]
    assert problema["setor"].isin(a.SETORES).all()
    assert problema["tag"].isin(a.TAGS_PROBLEMA).all()
    # Entrada (Fila) e Área Kids (Outro) ficam de fora
    assert "Entrada" not in set(problema["setor"])


def _cruzado_ficticio(relatos_por_quadro, variacoes):
    c = a._grade()
    c["relatos_problema"] = 0
    c["variacao"] = float("nan")
    for (setor, faixa), n in relatos_por_quadro.items():
        c.loc[(c.setor == setor) & (c.faixa_horaria == faixa), "relatos_problema"] = n
    for (setor, faixa), v in variacoes.items():
        c.loc[(c.setor == setor) & (c.faixa_horaria == faixa), "variacao"] = v
    return c


def _relatos_ficticios(linhas):
    r = pd.DataFrame(linhas, columns=["setor", "faixa_horaria", "tag", "estrelas"])
    r["eh_problema"] = True
    return r


def test_roteiro_pula_quadro_com_vendas_em_alta():
    # Exemplo resolvido do tutorial: Bar Central 20-22 (6, +30%) é pulado; Bar Lagoa 18-20 (4, -12%) é o crítico.
    c = _cruzado_ficticio(
        {("Bar Central", "20h - 22h"): 6, ("Bar Lagoa", "18h - 20h"): 4, ("Praça de Alimentação", "16h - 18h"): 2},
        {("Bar Central", "20h - 22h"): 0.30, ("Bar Lagoa", "18h - 20h"): -0.12},
    )
    r = _relatos_ficticios(
        [("Bar Lagoa", "18h - 20h", "Fila", 2)] * 3 + [("Bar Lagoa", "18h - 20h", "Pagamento", 1)]
    )
    pc = a.encontrar_ponto_critico(c, r)
    assert pc.rotulo == "Bar Lagoa, 18h - 20h"
    assert pc.principal_motivo == "Fila"
    assert pc.qtd_relatos == 4
    assert pc.variacao_texto == "-12%"


def test_primeira_faixa_sem_comparacao_e_pulada():
    c = _cruzado_ficticio(
        {("Bar Central", "16h - 18h"): 5, ("Bar Lagoa", "20h - 22h"): 2},
        {("Bar Lagoa", "20h - 22h"): -0.05},
    )
    r = _relatos_ficticios([("Bar Lagoa", "20h - 22h", "Estoque", 2)] * 2)
    assert a.encontrar_ponto_critico(c, r).rotulo == "Bar Lagoa, 20h - 22h"


def test_empate_de_relatos_prefere_maior_queda():
    c = _cruzado_ficticio(
        {("Bar Central", "22h - 00h"): 3, ("Bar Lagoa", "22h - 00h"): 3},
        {("Bar Central", "22h - 00h"): -0.05, ("Bar Lagoa", "22h - 00h"): -0.30},
    )
    r = _relatos_ficticios([("Bar Lagoa", "22h - 00h", "Estoque", 2)] * 3)
    assert a.encontrar_ponto_critico(c, r).setor == "Bar Lagoa"


def test_pipeline_completo_gera_resumo_no_contrato(tmp_path):
    out = a.rodar(RAIZ / "data" / "relatos_teste.csv", tmp_path, graficos=False)
    res = pd.read_csv(tmp_path / "resumo.csv")
    assert list(res.columns) == [
        "ponto_critico",
        "principal_motivo",
        "qtd_relatos_ponto_critico",
        "variacao_vendas",
        "recomendacoes",
    ]
    assert len(res) == 1
    assert res.loc[0, "principal_motivo"] in a.TAGS_PROBLEMA
    assert res.loc[0, "recomendacoes"].count(")") >= 3
    assert len(out["cruzado"]) == 16


def test_relatos_reais_batem_com_a_conferencia():
    r = a.preparar_relatos(RAIZ / "data" / "relatos_site.csv")
    assert len(r) == a.CONFERENCIA_RELATOS["relatos_total"]
    assert r["tag"].isin(a.TAGS_PROBLEMA).sum() == a.CONFERENCIA_RELATOS["relatos_problema"]
    assert r["faixa_horaria"].notna().all()


def test_formato_da_variacao():
    base = dict(setor="X", faixa="Y", principal_motivo="Fila", qtd_relatos=1, motivos={}, empate_motivo=False,
                houve_queda=True)
    assert a.PontoCritico(variacao=-0.18532, **base).variacao_texto == "-18,5%"
    assert a.PontoCritico(variacao=-0.12, **base).variacao_texto == "-12%"
    assert a.PontoCritico(variacao=0.3, **base).variacao_texto == "+30%"
    assert a.PontoCritico(variacao=None, **base).variacao_texto == "sem faixa anterior"


def test_recomendacoes_focam_no_ponto_critico(tmp_path):
    out = a.rodar(RAIZ / "data" / "relatos_site.csv", tmp_path, graficos=False)
    pc = out["ponto_critico"]
    texto = out["resumo"].loc[0, "recomendacoes"]
    linhas = texto.split("\n")
    assert len(linhas) == 3
    assert all(pc.setor in l and l[:2] in {"1)", "2)", "3)"} for l in linhas)

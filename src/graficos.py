"""Gráficos do desafio: mapas de calor (vendas x relatos), variação, e os bônus."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm  # noqa: E402

from analise import FAIXAS, SETORES, eventos_de_venda  # noqa: E402

# Paleta: uma cor por "trabalho" (sequencial = um tom, claro -> escuro; divergente = dois polos + cinza).
TEXTO = "#191919"
TEXTO_2 = "#666666"
GRADE = "#e6e6e6"
AZUL = LinearSegmentedColormap.from_list("azul", ["#eef5fe", "#9dc8f7", "#338ced", "#1757ac", "#0e3d7e"])
LARANJA = LinearSegmentedColormap.from_list("laranja", ["#fef3ec", "#f9b48d", "#f47230", "#c4521a", "#8a3610"])
DIVERGENTE = LinearSegmentedColormap.from_list("div", ["#b3261e", "#ec4647", "#efefef", "#338ced", "#1757ac"])
DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
SERIES = {  # cor segue o setor, sempre na mesma ordem
    "Bar Central": "#257de0",
    "Bar Lagoa": "#f47230",
    "Bar Palco Principal": "#00b894",
    "Praça de Alimentação": "#f2a600",
}

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.edgecolor": GRADE,
        "axes.labelcolor": TEXTO_2,
        "xtick.color": TEXTO_2,
        "ytick.color": TEXTO_2,
        "axes.titlecolor": TEXTO,
        "axes.titleweight": "bold",
        "axes.titlesize": 11,
        "figure.dpi": 100,
        "savefig.dpi": 200,
        "savefig.bbox": "tight",
    }
)


def _cor_texto(cmap, norm, valor) -> str:
    r, g, b, _ = cmap(norm(valor))
    luminancia = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return "white" if luminancia < 0.5 else TEXTO


def _heatmap(ax, grade: pd.DataFrame, cmap, fmt, titulo, norm=None, destaque=None):
    valores = grade.to_numpy(dtype=float)
    if norm is None:
        norm = plt.Normalize(np.nanmin(valores), np.nanmax(valores))
    im = ax.imshow(np.ma.masked_invalid(valores), cmap=cmap, norm=norm, aspect="auto")
    ax.set_xticks(range(grade.shape[1]), grade.columns)
    ax.set_yticks(range(grade.shape[0]), grade.index)
    ax.tick_params(length=0)
    ax.xaxis.tick_top()
    for s in ax.spines.values():
        s.set_visible(False)
    # 2px de "respiro" entre as células
    ax.set_xticks(np.arange(-0.5, grade.shape[1]), minor=True)
    ax.set_yticks(np.arange(-0.5, grade.shape[0]), minor=True)
    ax.grid(which="minor", color="white", linewidth=3)
    ax.tick_params(which="minor", length=0)
    for i in range(grade.shape[0]):
        for j in range(grade.shape[1]):
            v = valores[i, j]
            txt = "—" if np.isnan(v) else fmt(v)
            cor = TEXTO_2 if np.isnan(v) else _cor_texto(cmap, norm, v)
            ax.text(j, i, txt, ha="center", va="center", color=cor, fontsize=9)
    if destaque is not None:
        i, j = destaque
        ax.add_patch(plt.Rectangle((j - 0.47, i - 0.47), 0.94, 0.94, fill=False, ec=TEXTO, lw=2.2))
    ax.set_title(titulo, loc="left", pad=28)
    return im


def _grade(cruzado: pd.DataFrame, coluna: str) -> pd.DataFrame:
    return cruzado.pivot_table(index="setor", columns="faixa_horaria", values=coluna, aggfunc="sum", dropna=False).reindex(
        index=SETORES, columns=FAIXAS
    )


def _reais_k(v):
    return f"R$ {v/1000:.1f} mil".replace(".", ",")


def mapas_lado_a_lado(cruzado, pc, saida: Path) -> Path:
    destaque = (SETORES.index(pc.setor), FAIXAS.index(pc.faixa))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 3.8), gridspec_kw={"wspace": 0.45})
    _heatmap(a1, _grade(cruzado, "valor_vendido"), AZUL, _reais_k,
             "Vendas por setor e faixa (2 dias)\ncor forte = vendeu mais", destaque=destaque)
    _heatmap(a2, _grade(cruzado, "relatos_problema"), LARANJA, lambda v: f"{v:.0f}",
             "Relatos de problema (Fila, Estoque, Pagamento)\ncor forte = mais reclamações", destaque=destaque)
    fig.text(0.01, -0.04, f"Quadro com contorno = ponto crítico: {pc.rotulo} · variação {pc.variacao_texto}",
             color=TEXTO_2, fontsize=9)
    caminho = saida / "mapas_calor.png"
    fig.savefig(caminho)
    plt.close(fig)
    return caminho


def mapa_variacao(cruzado, pc, saida: Path) -> Path:
    grade = cruzado.pivot(index="setor", columns="faixa_horaria", values="variacao").reindex(index=SETORES, columns=FAIXAS)
    lim = np.nanmax(np.abs(grade.to_numpy(dtype=float)))
    norm = TwoSlopeNorm(vcenter=0, vmin=-lim, vmax=lim)
    fig, ax = plt.subplots(figsize=(7, 3.6))
    _heatmap(ax, grade, DIVERGENTE, lambda v: f"{v*100:+.0f}%",
             "Variação das vendas vs. faixa anterior do mesmo setor\nvermelho = caiu · azul = subiu",
             norm=norm, destaque=(SETORES.index(pc.setor), FAIXAS.index(pc.faixa)))
    caminho = saida / "mapa_variacao.png"
    fig.savefig(caminho)
    plt.close(fig)
    return caminho


def mapa_estrelas(cruzado, saida: Path) -> Path:
    fig, ax = plt.subplots(figsize=(7, 3.6))
    # Invertido: cor forte = nota pior (mais grave)
    _heatmap(ax, _grade(cruzado, "media_estrelas").replace(0, np.nan), LARANJA.reversed(), lambda v: f"{v:.1f}★",
             "Média de estrelas por setor e faixa\ncor forte = experiência pior · — = sem relato",
             norm=plt.Normalize(1, 5))
    caminho = saida / "bonus_media_estrelas.png"
    fig.savefig(caminho)
    plt.close(fig)
    return caminho


def grafico_noite(vendas, saida: Path) -> Path:
    eventos = eventos_de_venda(vendas)
    dias = sorted(vendas["data"].unique())
    fig, eixos = plt.subplots(1, len(dias), figsize=(13, 4.2), sharey=True)
    for ax, dia in zip(np.atleast_1d(eixos), dias):
        d = vendas[vendas["data"] == dia]
        for setor in SETORES:
            s = d[d["setor"] == setor].sort_values("horario")
            ax.plot(s["horario"], s["valor_vendido"] / 1000, color=SERIES[setor], lw=2, label=setor)
        ev = eventos[eventos["data"] == dia]
        for _, e in ev.iterrows():
            ax.plot(e["horario"], e["valor_vendido"] / 1000, "o", ms=8, mfc="white", mec=TEXTO, mew=1.6, zorder=5)
        ax.set_title(f"{pd.Timestamp(dia):%d/%m} ({DIAS[pd.Timestamp(dia).weekday()]})", loc="left")
        ax.grid(axis="y", color=GRADE)
        ax.set_axisbelow(True)
        for s in ["top", "right", "left"]:
            ax.spines[s].set_visible(False)
        ax.tick_params(axis="x", rotation=45, length=0)
        ax.tick_params(axis="y", length=0)
    np.atleast_1d(eixos)[0].set_ylabel("Valor vendido por meia-hora (R$ mil)")
    handles, labels = np.atleast_1d(eixos)[0].get_legend_handles_labels()
    handles.append(plt.Line2D([], [], marker="o", ls="", ms=8, mfc="white", mec=TEXTO, mew=1.6))
    labels.append("pico de transações recusadas (≥ 9)")
    fig.legend(handles, labels, loc="upper center", ncol=5, frameon=False, bbox_to_anchor=(0.5, 1.06))
    caminho = saida / "bonus_vendas_da_noite.png"
    fig.savefig(caminho)
    plt.close(fig)
    return caminho


def dispersao_correlacao(cruzado, saida: Path) -> tuple[Path, float]:
    c = cruzado.dropna(subset=["variacao"])
    r = c["relatos_problema"].corr(c["variacao"])
    fig, ax = plt.subplots(figsize=(6.5, 4))
    for setor in SETORES:
        s = c[c["setor"] == setor]
        ax.scatter(s["relatos_problema"], s["variacao"] * 100, s=60, color=SERIES[setor], ec="white", lw=1.5, label=setor)
    ax.axhline(0, color=TEXTO_2, lw=1)
    ax.set_xlabel("Relatos de problema no quadro")
    ax.set_ylabel("Variação vs. faixa anterior (%)")
    ax.set_title(f"Reclamações x variação das vendas (r = {r:.2f}, n = {len(c)})", loc="left")
    ax.grid(color=GRADE)
    ax.set_axisbelow(True)
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    ax.legend(frameon=False, fontsize=8, loc="best")
    caminho = saida / "bonus_correlacao.png"
    fig.savefig(caminho)
    plt.close(fig)
    return caminho, r


def gerar_todos(vendas, relatos, cruzado, pc, saida: Path) -> list[Path]:
    return [
        mapas_lado_a_lado(cruzado, pc, saida),
        mapa_variacao(cruzado, pc, saida),
        mapa_estrelas(cruzado, saida),
        grafico_noite(vendas, saida),
        dispersao_correlacao(cruzado, saida)[0],
    ]

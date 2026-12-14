"""Desafio 03 · O Mistério do Festival Ilha do Som — frente de Ciência de Dados.

Pipeline em 5 etapas (as mesmas do tutorial do squad):

1. limpar_vendas      -> padroniza setor/faixa, converte "R$ 1.100,11" em número, remove cópias
2. preparar_relatos   -> cria faixa_horaria a partir de data_hora e marca os relatos de problema
3. cruzar             -> resume vendas e relatos por setor + faixa e junta (16 linhas, igual à aba Cruzamento)
4. variação           -> compara cada faixa com a faixa anterior do mesmo setor
5. ponto_critico      -> roteiro "Do mapa ao ponto crítico" e preenchimento da aba Resumo

Uso:
    python src/analise.py --relatos data/relatos_teste.csv
    python src/analise.py --relatos relatos_reais.csv --saida outputs/reais
"""
from __future__ import annotations

import argparse
import unicodedata
import warnings
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
VENDAS_PADRAO = RAIZ / "data" / "raw" / "vendas_festival_ilha_do_som.xlsx"

SETORES = ["Bar Central", "Bar Lagoa", "Bar Palco Principal", "Praça de Alimentação"]
FAIXAS = ["16h - 18h", "18h - 20h", "20h - 22h", "22h - 00h"]
TAGS_VALIDAS = ["Fila", "Estoque", "Pagamento", "Elogio", "Outro"]
TAGS_PROBLEMA = ["Fila", "Estoque", "Pagamento"]
CHAVES = ["setor", "faixa_horaria"]

# Números de conferência da aba LEIA-ME (não são a resposta do desafio).
CONFERENCIA = {
    "linhas_antes": 134,
    "linhas_depois": 128,
    "setores": 4,
    "faixas": 4,
    "soma_valor": 225_993.47,
    "soma_recusadas": 339,
    "bar_central_16_18": 5_665.44,
    "linhas_cruzamento": 16,
}
CONFERENCIA_RELATOS = {"relatos_total": 49, "relatos_problema": 39}


# --------------------------------------------------------------------------- utilidades
def _sem_acento(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", str(texto))
    return "".join(c for c in texto if not unicodedata.combining(c)).strip().lower()


# Qualquer grafia (maiúscula, sem acento, nome curto) -> nome oficial do contrato.
_APELIDOS_SETOR = {_sem_acento(s): s for s in SETORES} | {
    "bar principal": "Bar Palco Principal",
    "praca de alimentacao": "Praça de Alimentação",
}


def padronizar_local(valor) -> str:
    """Devolve o nome oficial do ponto de venda; locais sem vendas (Entrada, palcos...) ficam como vieram."""
    if pd.isna(valor):
        return valor
    return _APELIDOS_SETOR.get(_sem_acento(valor), str(valor).strip())


def padronizar_faixa(valor) -> str:
    """'20:00-22:00', '20h-22h', '20h - 22h' -> '20h - 22h'."""
    if pd.isna(valor):
        return valor
    inicio = int(str(valor).strip()[:2])
    return {16: FAIXAS[0], 18: FAIXAS[1], 20: FAIXAS[2], 22: FAIXAS[3]}[inicio]


def texto_para_reais(serie: pd.Series) -> pd.Series:
    """'R$ 1.100,11' -> 1100.11 (aceita também valores que já são número)."""
    if pd.api.types.is_numeric_dtype(serie):
        return serie.astype(float)
    return (
        serie.astype(str)
        .str.replace("R$", "", regex=False)
        .str.replace(".", "", regex=False)
        .str.replace(",", ".", regex=False)
        .str.strip()
        .astype(float)
    )


def faixa_da_hora(hora: int):
    if 16 <= hora < 18:
        return FAIXAS[0]
    if 18 <= hora < 20:
        return FAIXAS[1]
    if 20 <= hora < 22:
        return FAIXAS[2]
    if 22 <= hora < 24:
        return FAIXAS[3]
    return pd.NA  # fora do horário de funcionamento dos bares


def _ler_tabela(caminho: Path) -> pd.DataFrame:
    caminho = Path(caminho)
    if caminho.suffix.lower() in {".xlsx", ".xls"}:
        return pd.read_excel(caminho, dtype=str)
    return pd.read_csv(caminho, dtype=str, encoding="utf-8-sig")


# --------------------------------------------------------------------------- 1. vendas
def limpar_vendas(caminho: Path = VENDAS_PADRAO) -> tuple[pd.DataFrame, int]:
    """Lê a base da produtora e devolve (vendas limpas, linhas antes da limpeza)."""
    bruto = _ler_tabela(caminho)
    linhas_antes = len(bruto)

    v = bruto.copy()
    v["setor"] = v["setor"].map(padronizar_local)
    v["faixa_horaria"] = v["faixa_horaria"].map(padronizar_faixa)
    v["data"] = pd.to_datetime(v["data"].str[:10], dayfirst="/" in str(v["data"].iloc[0])).dt.date
    v["horario"] = v["horario"].astype(str).str[:5]
    v["estoque_zerado"] = v["estoque_zerado"].map(_sem_acento).map({"sim": True, "nao": False})
    v["valor_vendido"] = texto_para_reais(v["valor_vendido"])
    for col in ["caixas_abertos", "qtd_vendas", "transacoes_recusadas"]:
        v[col] = pd.to_numeric(v[col], errors="coerce")

    # Cópias são linhas idênticas depois de padronizar (mesmo setor, dia, horário e números).
    v = v.drop_duplicates().reset_index(drop=True)

    sobra = v.duplicated(subset=["data", "setor", "horario"]).sum()
    if sobra:
        warnings.warn(f"{sobra} meia(s)-hora(s) ainda aparecem duas vezes com números diferentes.")
    return v, linhas_antes


# --------------------------------------------------------------------------- 2. relatos
def preparar_relatos(caminho: Path) -> pd.DataFrame:
    """Lê os relatos no formato do contrato de entrada e cria hora, faixa_horaria e eh_problema."""
    r = _ler_tabela(caminho)
    r.columns = [_sem_acento(c).replace(" ", "_") for c in r.columns]
    obrigatorias = {"autor", "data_hora", "estrelas", "local", "tag"}
    faltando = obrigatorias - set(r.columns)
    if faltando:
        raise ValueError(f"Relatos fora do contrato: faltam as colunas {sorted(faltando)}")
    if "id_relato" not in r.columns:
        r.insert(0, "id_relato", [f"{i:03d}" for i in range(1, len(r) + 1)])
    if "comentario" not in r.columns:
        r["comentario"] = ""

    r = r.dropna(subset=["data_hora"]).copy()
    texto = r["data_hora"].astype(str).str.replace(" às ", " ", regex=False).str.strip()
    r["data_hora_dt"] = pd.to_datetime(texto, format="%d/%m/%Y %H:%M", errors="coerce")
    invalidas = r["data_hora_dt"].isna().sum()
    if invalidas:
        warnings.warn(f"{invalidas} relato(s) com data_hora fora do formato 'dd/mm/aaaa às hh:mm'.")

    r["data"] = r["data_hora_dt"].dt.date
    r["hora"] = r["data_hora_dt"].dt.hour
    r["faixa_horaria"] = r["hora"].map(lambda h: faixa_da_hora(int(h)) if pd.notna(h) else pd.NA)
    r["estrelas"] = pd.to_numeric(r["estrelas"], errors="coerce")
    r["local"] = r["local"].map(padronizar_local)
    r["tag"] = r["tag"].astype(str).str.strip().str.capitalize()

    tags_fora = sorted(set(r["tag"]) - set(TAGS_VALIDAS))
    if tags_fora:
        warnings.warn(f"Tags fora do contrato (serão tratadas como não-problema): {tags_fora}")

    r["ponto_de_venda"] = r["local"].isin(SETORES)
    r["eh_problema"] = r["tag"].isin(TAGS_PROBLEMA) & r["ponto_de_venda"] & r["faixa_horaria"].notna()
    return r.rename(columns={"local": "setor"})


# --------------------------------------------------------------------------- 3 e 4. cruzamento + variação
def _grade() -> pd.DataFrame:
    """As 16 combinações na mesma ordem da aba Cruzamento."""
    return pd.MultiIndex.from_product([SETORES, FAIXAS], names=CHAVES).to_frame(index=False)


def cruzar(vendas: pd.DataFrame, relatos: pd.DataFrame) -> pd.DataFrame:
    vendas_resumo = vendas.groupby(CHAVES, as_index=False).agg(
        valor_vendido=("valor_vendido", "sum"),
        transacoes_recusadas=("transacoes_recusadas", "sum"),
        meias_horas=("horario", "count"),
        meias_horas_estoque_zerado=("estoque_zerado", "sum"),
        caixas_abertos_medio=("caixas_abertos", "mean"),
    )

    problemas = relatos[relatos["eh_problema"]]
    relatos_resumo = problemas.groupby(CHAVES, as_index=False).agg(
        relatos_problema=("id_relato", "count"),
        relatos_fila=("tag", lambda s: (s == "Fila").sum()),
        relatos_estoque=("tag", lambda s: (s == "Estoque").sum()),
        relatos_pagamento=("tag", lambda s: (s == "Pagamento").sum()),
    )
    # Média de estrelas usa todos os relatos do local/faixa (igual à fórmula MÉDIASES do tutorial).
    estrelas = (
        relatos[relatos["ponto_de_venda"]]
        .groupby(CHAVES, as_index=False)
        .agg(media_estrelas=("estrelas", "mean"), relatos_total=("id_relato", "count"))
    )

    c = (
        _grade()
        .merge(vendas_resumo, on=CHAVES, how="left")
        .merge(relatos_resumo, on=CHAVES, how="left")
        .merge(estrelas, on=CHAVES, how="left")
    )
    contagens = [col for col in c.columns if col.startswith("relatos_")]
    c[contagens] = c[contagens].fillna(0).astype(int)

    # Passo 5 do tutorial: venda da faixa anterior dentro do mesmo setor (grade já está em ordem).
    c["venda_faixa_anterior"] = c.groupby("setor")["valor_vendido"].shift(1)
    c["variacao"] = c["valor_vendido"] / c["venda_faixa_anterior"] - 1
    return c


def colunas_aba_cruzamento(c: pd.DataFrame) -> pd.DataFrame:
    """Só as colunas A:I da aba Cruzamento, na mesma ordem da planilha modelo."""
    return c[
        [
            "setor",
            "faixa_horaria",
            "valor_vendido",
            "transacoes_recusadas",
            "relatos_problema",
            "relatos_estoque",
            "media_estrelas",
            "venda_faixa_anterior",
            "variacao",
        ]
    ]


# --------------------------------------------------------------------------- 5. ponto crítico
@dataclass
class PontoCritico:
    setor: str
    faixa: str
    principal_motivo: str
    qtd_relatos: int
    variacao: float | None
    motivos: dict[str, int]
    empate_motivo: bool
    houve_queda: bool
    trilha: list[str] = field(default_factory=list)

    @property
    def rotulo(self) -> str:
        return f"{self.setor}, {self.faixa}"

    @property
    def variacao_texto(self) -> str:
        if self.variacao is None or pd.isna(self.variacao):
            return "sem faixa anterior"
        pct = round(self.variacao * 100, 1)
        texto = f"{pct:+.0f}%" if pct == int(pct) else f"{pct:+.1f}%".replace(".", ",")
        return texto.replace("+", "") if pct < 0 else texto


def encontrar_ponto_critico(cruzado: pd.DataFrame, relatos: pd.DataFrame) -> PontoCritico:
    """Roteiro do tutorial: do quadro com mais relatos de problema para o próximo, até achar queda de vendas.

    Desempate (premissa nossa): com o mesmo número de relatos, olha primeiro o quadro em que as vendas
    caíram mais, porque é ali que a reclamação custou mais dinheiro.
    """
    fila = cruzado[cruzado["relatos_problema"] > 0].sort_values(
        ["relatos_problema", "variacao"], ascending=[False, True], na_position="last"
    )
    if fila.empty:
        raise ValueError("Nenhum relato de problema nos 4 pontos de venda: não há ponto crítico.")

    trilha, escolhido, houve_queda = [], None, False
    for _, q in fila.iterrows():
        rotulo = f"{q.setor}, {q.faixa_horaria} ({q.relatos_problema} relatos)"
        if pd.isna(q.variacao):
            trilha.append(f"{rotulo}: primeira faixa, sem faixa anterior para comparar -> próximo")
            continue
        if q.variacao < 0:
            trilha.append(f"{rotulo}: vendas {q.variacao:+.1%} -> PONTO CRÍTICO")
            escolhido, houve_queda = q, True
            break
        trilha.append(f"{rotulo}: vendas {q.variacao:+.1%}, subiram mesmo com reclamação -> próximo")

    if escolhido is None:
        # Nenhum quadro com reclamação teve queda: fica o de mais relatos, sinalizado.
        escolhido = fila.iloc[0]
        trilha.append("Nenhum quadro com reclamação teve queda de vendas; usando o de mais relatos.")

    sel = relatos[
        relatos["eh_problema"]
        & (relatos["setor"] == escolhido.setor)
        & (relatos["faixa_horaria"] == escolhido.faixa_horaria)
    ]
    contagem = sel["tag"].value_counts()
    maximo = contagem.max()
    empatadas = contagem[contagem == maximo].index.tolist()
    if len(empatadas) > 1:
        # Desempate: a tag com pior média de estrelas (experiência mais grave).
        media = sel[sel["tag"].isin(empatadas)].groupby("tag")["estrelas"].mean().sort_values()
        motivo = media.index[0]
        trilha.append(f"Empate entre {empatadas}; desempate pela menor média de estrelas -> {motivo}")
    else:
        motivo = empatadas[0]

    return PontoCritico(
        setor=escolhido.setor,
        faixa=escolhido.faixa_horaria,
        principal_motivo=motivo,
        qtd_relatos=int(escolhido.relatos_problema),
        variacao=None if pd.isna(escolhido.variacao) else float(escolhido.variacao),
        motivos=contagem.to_dict(),
        empate_motivo=len(empatadas) > 1,
        houve_queda=houve_queda,
        trilha=trilha,
    )


# --------------------------------------------------------------------------- diagnóstico pelo lado das vendas
def eventos_de_venda(vendas: pd.DataFrame, limite_recusadas: int = 9) -> pd.DataFrame:
    """Meias-horas com pico de transações recusadas e a receita que deixou de entrar.

    Receita esperada = média das meias-horas vizinhas (antes e depois) do mesmo setor e dia.
    É uma estimativa conservadora para dimensionar a perda, não um número contábil.
    """
    v = vendas.sort_values(["setor", "data", "horario"]).copy()
    grupo = v.groupby(["setor", "data"])["valor_vendido"]
    vizinhas = pd.concat([grupo.shift(1), grupo.shift(-1)], axis=1).mean(axis=1)
    v["valor_esperado"] = vizinhas
    v["perda_estimada"] = (v["valor_esperado"] - v["valor_vendido"]).clip(lower=0)
    ev = v[v["transacoes_recusadas"] >= limite_recusadas]
    return ev[
        [
            "data",
            "setor",
            "horario",
            "faixa_horaria",
            "caixas_abertos",
            "transacoes_recusadas",
            "estoque_zerado",
            "valor_vendido",
            "valor_esperado",
            "perda_estimada",
        ]
    ].reset_index(drop=True)


def caixas_reduzidos(vendas: pd.DataFrame) -> pd.DataFrame:
    """Meias-horas com menos caixas abertos do que o padrão do setor (moda do setor)."""
    padrao = vendas.groupby("setor")["caixas_abertos"].agg(lambda s: s.mode().iloc[0]).rename("caixas_padrao")
    v = vendas.join(padrao, on="setor")
    return v[v["caixas_abertos"] < v["caixas_padrao"]][
        ["data", "setor", "horario", "faixa_horaria", "caixas_abertos", "caixas_padrao", "qtd_vendas", "valor_vendido"]
    ].reset_index(drop=True)


# --------------------------------------------------------------------------- recomendações (rascunho para o squad)
def _brl(valor: float) -> str:
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _no(setor: str) -> str:
    return f"na {setor}" if setor.startswith("Praça") else f"no {setor}"


def _entre(faixa: str) -> str:
    return "entre " + faixa.replace(" - ", " e ")


def _quadro_alvo(tema: str, pc: PontoCritico, cruzado: pd.DataFrame, vendas: pd.DataFrame) -> pd.Series:
    """Quadro (setor + faixa) onde cada tema tem a evidência mais forte."""
    if tema == pc.principal_motivo:
        return cruzado[(cruzado.setor == pc.setor) & (cruzado.faixa_horaria == pc.faixa)].iloc[0]
    if tema == "Pagamento":
        ordem = ["perda_pagamento", "transacoes_recusadas"]
    elif tema == "Estoque":
        ordem = ["meias_horas_estoque_zerado", "relatos_estoque", "valor_vendido"]
    else:  # Fila
        ordem = ["relatos_fila", "meias_horas_caixa_reduzido", "valor_vendido"]
    return cruzado.sort_values(ordem, ascending=False).iloc[0]


def rascunho_recomendacoes(pc: PontoCritico, cruzado: pd.DataFrame, vendas: pd.DataFrame) -> list[str]:
    """Três recomendações (uma por motivo), cada uma com ação + local + horário + número.

    1) ataca o principal motivo no ponto crítico;
    2) e 3) atacam os outros dois motivos onde a base de vendas mostra a evidência mais forte.
    É um rascunho: o squad revisa e ajusta o texto antes de enviar.
    """
    c = cruzado.copy()
    perdas = eventos_de_venda(vendas).groupby(CHAVES)["perda_estimada"].sum().rename("perda_pagamento")
    reduz = caixas_reduzidos(vendas).groupby(CHAVES).size().rename("meias_horas_caixa_reduzido")
    c = c.join(perdas, on=CHAVES).join(reduz, on=CHAVES)
    c[["perda_pagamento", "meias_horas_caixa_reduzido"]] = c[["perda_pagamento", "meias_horas_caixa_reduzido"]].fillna(0)

    outros = [t for t in TAGS_PROBLEMA if t != pc.principal_motivo]
    total_por_tag = c[[f"relatos_{t.lower()}" for t in outros]].sum()
    outros.sort(key=lambda t: -total_por_tag[f"relatos_{t.lower()}"])  # o mais reclamado primeiro

    recs = []
    for tema in [pc.principal_motivo, *outros]:
        q = _quadro_alvo(tema, pc, c, vendas)
        onde = f"{_no(q.setor)} {_entre(q.faixa_horaria)}"
        if tema == "Pagamento":
            perda = f", perda estimada de {_brl(q.perda_pagamento)}" if q.perda_pagamento > 0 else ""
            recs.append(
                f"Garantir maquininhas reserva, internet redundante e um responsável por contingência de pagamento "
                f"{onde} ({int(q.transacoes_recusadas)} transações recusadas nos 2 dias{perda})"
            )
        elif tema == "Estoque":
            recs.append(
                f"Dimensionar o estoque pela curva de vendas e repor antes do pico {onde} "
                f"({int(q.meias_horas_estoque_zerado)} de {int(q.meias_horas)} meias-horas com estoque zerado "
                f"nos 2 dias)"
            )
        else:
            recs.append(
                f"Manter todos os caixas abertos e reforçar a equipe {onde} "
                f"({int(q.meias_horas_caixa_reduzido)} de {int(q.meias_horas)} meias-horas com caixas abaixo do "
                f"padrão; {int(q.relatos_fila)} {'relato' if q.relatos_fila == 1 else 'relatos'} de fila)"
            )
    return recs


def resumo(pc: PontoCritico, recomendacoes: list[str]) -> pd.DataFrame:
    texto = "\n".join(f"{i}) {r}." for i, r in enumerate(recomendacoes, 1))
    return pd.DataFrame(
        [
            {
                "ponto_critico": pc.rotulo,
                "principal_motivo": pc.principal_motivo,
                "qtd_relatos_ponto_critico": pc.qtd_relatos,
                "variacao_vendas": pc.variacao_texto,
                "recomendacoes": texto,
            }
        ]
    )


# --------------------------------------------------------------------------- bônus: concentração por autor
def concentracao_autores(relatos: pd.DataFrame) -> pd.DataFrame:
    """Quantos relatos (e de problema) cada autor escreveu e qual fatia do total isso representa."""
    a = relatos.groupby("autor").agg(relatos=("id_relato", "count"), relatos_problema=("eh_problema", "sum"))
    a["fatia_dos_problemas"] = a["relatos_problema"] / max(int(relatos["eh_problema"].sum()), 1)
    return a.sort_values(["relatos_problema", "relatos"], ascending=False).reset_index()


# --------------------------------------------------------------------------- conferência
def conferir(vendas: pd.DataFrame, linhas_antes: int, cruzado: pd.DataFrame) -> pd.DataFrame:
    bc = cruzado[(cruzado.setor == "Bar Central") & (cruzado.faixa_horaria == "16h - 18h")].valor_vendido.iloc[0]
    obtido = {
        "linhas_antes": linhas_antes,
        "linhas_depois": len(vendas),
        "setores": vendas["setor"].nunique(),
        "faixas": vendas["faixa_horaria"].nunique(),
        "soma_valor": round(vendas["valor_vendido"].sum(), 2),
        "soma_recusadas": int(vendas["transacoes_recusadas"].sum()),
        "bar_central_16_18": round(bc, 2),
        "linhas_cruzamento": len(cruzado),
    }
    tabela = pd.DataFrame({"esperado": CONFERENCIA, "obtido": obtido})
    tabela["ok"] = (tabela["esperado"] - tabela["obtido"]).abs() < 0.01
    return tabela


# --------------------------------------------------------------------------- execução
def rodar(caminho_relatos: Path, saida: Path, caminho_vendas: Path = VENDAS_PADRAO, graficos: bool = True) -> dict:
    saida.mkdir(parents=True, exist_ok=True)

    vendas, linhas_antes = limpar_vendas(caminho_vendas)
    relatos = preparar_relatos(caminho_relatos)
    cruzado = cruzar(vendas, relatos)
    conf = conferir(vendas, linhas_antes, cruzado)
    pc = encontrar_ponto_critico(cruzado, relatos)
    recs = rascunho_recomendacoes(pc, cruzado, vendas)
    res = resumo(pc, recs)
    eventos = eventos_de_venda(vendas)

    vendas.to_csv(saida / "vendas_limpa.csv", index=False)
    relatos.drop(columns=["data_hora_dt"]).to_csv(saida / "relatos_preparados.csv", index=False)
    cruzado.to_csv(saida / "cruzamento_completo.csv", index=False)
    colunas_aba_cruzamento(cruzado).to_csv(saida / "cruzamento.csv", index=False)
    res.to_csv(saida / "resumo.csv", index=False)
    eventos.to_csv(saida / "eventos_pagamento.csv", index=False)
    concentracao_autores(relatos).to_csv(saida / "bonus_autores.csv", index=False)
    conf.to_csv(saida / "conferencia.csv")

    with pd.ExcelWriter(saida / "planilha_squad_preenchida.xlsx") as xl:
        vendas.assign(valor_numero=vendas["valor_vendido"]).to_excel(xl, sheet_name="Vendas", index=False)
        relatos.drop(columns=["data_hora_dt"]).to_excel(xl, sheet_name="Relatos", index=False)
        colunas_aba_cruzamento(cruzado).to_excel(xl, sheet_name="Cruzamento", index=False)
        res.to_excel(xl, sheet_name="Resumo", index=False)
        conf.to_excel(xl, sheet_name="Conferencia")

    if graficos:
        from graficos import gerar_todos  # import tardio: matplotlib só quando precisa

        gerar_todos(vendas, relatos, cruzado, pc, saida)

    return {
        "vendas": vendas,
        "relatos": relatos,
        "cruzado": cruzado,
        "conferencia": conf,
        "ponto_critico": pc,
        "resumo": res,
        "eventos": eventos,
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--relatos", type=Path, default=RAIZ / "data" / "relatos_teste.csv")
    p.add_argument("--vendas", type=Path, default=VENDAS_PADRAO)
    p.add_argument("--saida", type=Path, default=RAIZ / "outputs" / "teste")
    p.add_argument("--sem-graficos", action="store_true")
    a = p.parse_args()

    out = rodar(a.relatos, a.saida, a.vendas, graficos=not a.sem_graficos)
    pd.set_option("display.width", 200, "display.max_columns", 20)

    print("\n=== Conferência (aba LEIA-ME) ===")
    print(out["conferencia"].to_string())
    print("\n=== Cruzamento ===")
    print(colunas_aba_cruzamento(out["cruzado"]).to_string(index=False))
    pc = out["ponto_critico"]
    print("\n=== Roteiro do ponto crítico ===")
    print("\n".join(" - " + t for t in pc.trilha))
    print("\n=== Resumo (linha 2) ===")
    for col, val in out["resumo"].iloc[0].items():
        print(f"{col}: {val}")
    print(f"\nArquivos em: {a.saida}")


if __name__ == "__main__":
    main()

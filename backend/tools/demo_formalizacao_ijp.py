"""Cria três formalizações de demonstração, cada uma parada num ponto diferente do fluxo IJP.

Serve para testar a Central Comercial manualmente sem digitar tudo: uma venda de pronta entrega esperando
conferência, uma venda de planejados vinda do Focco travada na revisão técnica (a regra que impede o
contrato assinado de virar pedido de fábrica) e uma venda de revestimento com erro de fechamento de caixa.

Uso (fora do container, com o sistema no ar em http://localhost:8080):
    cd backend
    .venv/Scripts/python tools/demo_formalizacao_ijp.py --senha "SUA_SENHA"
    .venv/Scripts/python tools/demo_formalizacao_ijp.py --email outro@erp.local --senha "..." \
        --url http://localhost:8080

Precisa de um usuário com permissão em CML_* (o administrador tem). Antes, rode
`tools/seed_comercial_ijp.py` no container para ter marcas, loja, políticas e um dossiê.
"""
import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta

HOJE = date.today()


class Api:
    def __init__(self, url: str):
        self.base = url.rstrip("/") + "/api"
        self.token = ""

    def chamar(self, metodo: str, caminho: str, corpo=None, forma: dict | None = None):
        dados, cabecalhos = None, {}
        if self.token:
            cabecalhos["Authorization"] = f"Bearer {self.token}"
        if forma is not None:
            dados = urllib.parse.urlencode(forma).encode()
            cabecalhos["Content-Type"] = "application/x-www-form-urlencoded"
        elif corpo is not None:
            dados = json.dumps(corpo).encode()
            cabecalhos["Content-Type"] = "application/json"
        pedido = urllib.request.Request(self.base + caminho, data=dados, headers=cabecalhos, method=metodo)
        try:
            with urllib.request.urlopen(pedido, timeout=60) as r:
                texto = r.read().decode()
                return r.status, (json.loads(texto) if texto else None)
        except urllib.error.HTTPError as e:
            texto = e.read().decode()
            try:
                return e.code, json.loads(texto)
            except json.JSONDecodeError:
                return e.code, texto[:300]
        except urllib.error.URLError as e:
            raise SystemExit(f"Não consegui falar com {self.base}: {e.reason}. O sistema está no ar?")

    def exigir(self, metodo: str, caminho: str, corpo=None, esperado=(200, 201)):
        status, resposta = self.chamar(metodo, caminho, corpo)
        if status not in esperado:
            raise SystemExit(f"{metodo} {caminho} devolveu {status}: {str(resposta)[:300]}")
        return resposta


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8080")
    parser.add_argument("--email", default="admin@erp.local")
    parser.add_argument("--senha", required=True)
    args = parser.parse_args()

    api = Api(args.url)
    status, login = api.chamar("POST", "/auth/login", forma={"username": args.email,
                                                             "password": args.senha})
    if status != 200:
        raise SystemExit(f"Login falhou ({status}): {str(login)[:200]}")
    api.token = login["access_token"]

    marcas = {m["codigo"]: m for m in api.exigir("GET", "/comercial/marcas")}
    faltando = {"ARTEFACTO", "BONTEMPO", "PORTOBELLO"} - set(marcas)
    if faltando:
        raise SystemExit(f"Faltam marcas ({', '.join(sorted(faltando))}). Rode primeiro: "
                         "docker compose exec backend python tools/seed_comercial_ijp.py")
    dossies = api.exigir("GET", "/comercial/dossies")
    if not dossies:
        raise SystemExit("Nenhum dossiê. Rode tools/seed_comercial_ijp.py ou crie um em Comercial IJP.")
    dossie = api.exigir("GET", f"/comercial/dossies/{dossies[0]['id']}")
    ambientes = {a["nome"]: a["id"] for a in dossie["ambientes"]}
    cliente_id = dossie["dossie"]["cliente_id"]
    produto = api.exigir("GET", "/cadastros/produtos")[0]
    condicao = api.exigir("GET", "/cadastros/condicoes-pagamento")[0]
    parceiro = api.exigir("GET", "/cadastros/parceiros")[0]
    sala = ambientes.get("Sala de estar") or next(iter(ambientes.values()), None)
    cozinha = ambientes.get("Cozinha") or sala

    # A) Artefacto: pronta entrega + peça de mostruário, parada em conferência
    a = api.exigir("POST", "/comercial/formalizacoes", {
        "dossie_id": dossie["dossie"]["id"], "marca_id": marcas["ARTEFACTO"]["id"],
        "cliente_id": cliente_id, "condicao_pagamento_id": condicao["id"],
        "data_necessidade": str(HOJE + timedelta(days=20)),
        "endereco_entrega": "Endereço de entrega do projeto",
        "itens": [
            {"produto_id": produto["id"], "descricao": "Sofá 3 lugares linho", "quantidade": 1,
             "preco_tabela": 18900, "preco_negociado": 17500, "custo_unitario": 9800,
             "origem_atendimento": "ESTOQUE", "ambiente_id": sala},
            {"descricao": "Poltrona de exposição (mostruário)", "quantidade": 1, "preco_tabela": 6400,
             "preco_negociado": 4800, "custo_unitario": 3100, "origem_atendimento": "MOSTRUARIO",
             "condicao_peca": "Exposição 4 meses, sem avaria",
             "autorizacao_mostruario": "Gerente da loja", "ambiente_id": sala}]})
    a_id = a["formalizacao"]["id"]
    api.exigir("POST", f"/comercial/formalizacoes/{a_id}/enviar")

    # B) Bontempo: importada do Focco e travada na revisão técnica, com divergência que exige aditivo
    payload = {
        "externalQuoteId": f"FOCCO-Q-{HOJE:%Y%m%d}-1", "versao": "1", "externalProjectId": "PRJ-556",
        "externalAccountId": "ACC-9", "clienteDocumento": parceiro["cpf_cnpj"],
        "clienteNome": parceiro["nome"], "marca": "BONTEMPO", "vendedorExterno": "Projetista Bontempo",
        "valorTotal": 86500, "projeto": "Cozinha e dormitório planejados", "parcelas": 10,
        "valorEntrada": 25950,
        "ambientes": [{"externalId": "AMB-COZ", "nome": "Cozinha", "areaM2": 18},
                      {"externalId": "AMB-DOR", "nome": "Dormitório", "areaM2": 14}],
        "itens": [
            {"externalLineId": "L1", "sku": produto["codigo"], "descricao": "Cozinha planejada completa",
             "quantidade": 1, "precoTabela": 62000, "precoNegociado": 58500, "custo": 33000,
             "ambienteExternalId": "AMB-COZ", "origemAtendimento": "FABRICA"},
            {"externalLineId": "L2", "descricao": "Dormitório planejado", "quantidade": 1,
             "precoTabela": 29000, "precoNegociado": 28000, "custo": 15500,
             "ambienteExternalId": "AMB-DOR", "origemAtendimento": "FABRICA"}],
        "documentos": [
            {"tipo": "CONTRATO", "identificador": "CT-FOCCO-5001", "valor": 86500,
             "situacao": "ASSINADO", "data": str(HOJE)},
            {"tipo": "TITULO", "identificador": "TIT-FOCCO-ENTRADA", "valor": 25950}]}
    orcamento = api.exigir("POST", "/comercial/orcamentos-externos", {"origem": "FOCCO",
                                                                      "payload": payload})
    b = api.exigir("POST", f"/comercial/orcamentos-externos/{orcamento['id']}/rascunho",
                   {"condicao_pagamento_id": condicao["id"]})
    b_id = b["formalizacao"]["id"]
    api.exigir("POST", f"/comercial/formalizacoes/{b_id}/medicoes",
               {"situacao": "APROVADA", "responsavel": "Projetista Bontempo",
                "data_execucao": str(HOJE)})
    api.exigir("POST", f"/comercial/formalizacoes/{b_id}/enviar")
    api.exigir("POST", f"/comercial/formalizacoes/{b_id}/conferir", {"documentacao_ok": True})
    api.exigir("POST", f"/comercial/formalizacoes/{b_id}/aprovar-comercial",
               {"parecer": "Desconto dentro da política da marca"})
    api.exigir("POST", f"/comercial/formalizacoes/{b_id}/aprovar-financeira",
               {"entrada_confirmada": True, "parecer": "Entrada de 25.950 conferida"})
    api.exigir("POST", f"/comercial/formalizacoes/{b_id}/contrato",
               {"numero": "CT-FOCCO-5001", "sistema_dono": "FOCCO",
                "assinantes": "Cliente e gerente da loja"})
    api.exigir("POST", f"/comercial/formalizacoes/{b_id}/assinar", {})
    revisoes = api.exigir("GET", f"/comercial/formalizacoes/{b_id}/revisoes")
    api.exigir("POST", f"/comercial/revisoes/{revisoes[0]['id']}/concluir",
               {"situacao": "DIVERGENTE", "divergencias": "Medida da bancada difere do projeto em 12 cm",
                "valor_divergencia": 2400, "exige_aditivo": True})

    # C) Portobello: quantidade que não fecha caixa, para ver a validação do revestimento
    c = api.exigir("POST", "/comercial/formalizacoes", {
        "dossie_id": dossie["dossie"]["id"], "marca_id": marcas["PORTOBELLO"]["id"],
        "cliente_id": cliente_id, "condicao_pagamento_id": condicao["id"],
        "itens": [{"produto_id": produto["id"], "descricao": "Porcelanato 90x90 acetinado",
                   "quantidade": 47, "unidade": "M2", "quantidade_por_embalagem": 12,
                   "preco_tabela": 189, "preco_negociado": 175, "custo_unitario": 118,
                   "origem_atendimento": "ENCOMENDA", "ambiente_id": cozinha}]})
    c_id = c["formalizacao"]["id"]
    validacao = api.exigir("GET", f"/comercial/formalizacoes/{c_id}/validar")

    painel = api.exigir("GET", "/comercial/painel")
    print(f"Dossiê {dossie['dossie']['codigo']} — {dossie['dossie']['projeto']}")
    print(f"  A) Artefacto  nº {a['formalizacao']['numero']} · EM_CONFERENCIA · "
          f"R$ {a['formalizacao']['valor_liquido']:,.2f} — confira e aprove")
    print(f"  B) Bontempo   nº {b['formalizacao']['numero']} · REVISAO_TECNICA com divergência · "
          f"R$ {b['formalizacao']['valor_liquido']:,.2f} — gere o aditivo e libere a fábrica")
    print(f"  C) Portobello nº {c['formalizacao']['numero']} · RASCUNHO bloqueado · "
          f"R$ {c['formalizacao']['valor_liquido']:,.2f} — {validacao['bloqueios'][0] if validacao['bloqueios'] else 'sem bloqueio'}")
    print(f"  Pendências abertas: {painel['pendencias_abertas']} em "
          f"{', '.join(painel['pendencias_por_setor']) or '—'}")
    print(f"  Carteira aberta: R$ {painel['carteira_aberta']:,.2f}")
    print("\nAbra http://localhost:8080 → Comercial IJP → Carteira e pendências.")


if __name__ == "__main__":
    sys.exit(main())

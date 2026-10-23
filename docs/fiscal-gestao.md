# Fiscal — gestão, obrigações e documentos recebidos

Arquivos em `backend/app/modules/fiscal`: `gestao.py`, `retencoes.py`, `sped.py`, `reinf.py` e `dfe.py`.
Cobre as telas do Atlas ERP-0132, 0134, 0139, 0140, 0144, 0147, 0149, 0150 e 0152, e parte da 0151.

| Tela | Menu | API | Permissão |
|---|---|---|---|
| Painel fiscal | Fiscal → Painel fiscal | `GET /api/fiscal/painel` | `FIS_LIVROS` |
| Simulador tributário | Fiscal → Simulador tributário | `POST /api/fiscal/simulador` | `FIS_REGRAS` (consultar) |
| Auditoria fiscal | Fiscal → Auditoria fiscal | `GET /api/fiscal/auditoria` | `FIS_LIVROS` |
| Retenções na fonte | Fiscal → Retenções na fonte | `/api/fiscal/regras-retencao`, `/api/fiscal/retencoes/*` | `FIS_RETENCOES` |
| SPED e EFD-Reinf | Fiscal → SPED e EFD-Reinf | `/api/fiscal/sped/*`, `/api/fiscal/reinf` | `FIS_SPED` |
| Documentos recebidos | Fiscal → Documentos recebidos (DF-e) | `/api/fiscal/recebidos/*` | `FIS_RECEBIDOS` |

## Simulador e auditoria

- **Simulador:** usa a mesma escolha de regra e o mesmo motor da nota. Aceita um parceiro cadastrado ou um
  destinatário hipotético (UF, indicador de contribuinte e consumidor final). Não grava nada.
- **Auditoria, nas regras:**
  - CFOP interno e interestadual coerentes com a operação;
  - ST sem MVA nem alíquota;
  - CST com redução de base zerada;
  - regras sobrepostas, com os mesmos filtros e a mesma prioridade.
- **Auditoria, nos documentos do período:**
  - NF-e de documento concluído que não foi autorizada;
  - NCM inválido;
  - CFOP incompatível com a UF;
  - CST tributado sem ICMS;
  - DIFAL ausente;
  - entrada duplicada;
  - cancelamento depois de 24 horas.
- **Auditoria, no certificado:** aviso quando vence em até 30 dias.

## Retenções na fonte

- **Regra por tributo:** IRRF, PCC, PIS, COFINS, CSLL, INSS e ISS, com alíquota, mínimo, código de receita,
  código Reinf, natureza da despesa, órgão credor e dia de vencimento.
  - Os valores são parâmetros da empresa: confira com a legislação vigente.
- **Ao aplicar a retenção em um título a pagar:**
  - a parte retida é baixada sem caixa (tipo `RETENCAO`);
  - nasce uma guia `RET` a pagar ao órgão, vencendo no dia configurado do mês seguinte, no dia útil
    anterior ou no seguinte, conforme a regra;
  - abaixo do mínimo, a retenção fica registrada como dispensada.
- **Restrições:** não se aplica duas vezes. O estorno só é possível antes de a guia ser paga.
- **Resumo por competência:** base da DCTFWeb e da EFD-Reinf.

## SPED e EFD-Reinf

- **EFD ICMS/IPI:**
  - Bloco 0: 0000, 0005, 0100, 0150, 0190 e 0200.
  - Bloco C: C100, C170 (entradas de terceiros) e C190.
  - Bloco E: E110, E116 e E500/E520 para contribuinte de IPI.
  - Blocos B, D, G, H e K com indicador "sem dados".
  - Blocos 1 e 9 com a contagem conferida.
- **EFD-Contribuições:** 0110, 0140, C010/C100/C170, M200/M600 a partir da apuração, e bloco 9.
- **Conferir sem baixar:** `?conferir=true` confere a estrutura do arquivo. O arquivo precisa ser validado
  no PVA antes da transmissão. A versão do leiaute é parâmetro (`cod_ver`).
- **EFD-Reinf, a partir das retenções da competência:**
  - R-2010: INSS de serviços tomados.
  - R-4020: IR e CSRF de pagamentos a pessoa jurídica.
  - Download em ZIP.
  - Lacuna: assinatura SHA-256 e transmissão pela API da Reinf, que dependem do certificado e da
    procuração.

## Documentos recebidos (DF-e) e manifestação

- **Entrada dos documentos:** distribuição DF-e do Ambiente Nacional (por último NSU), XML enviado ou chave
  digitada (com o DV conferido).
- **Distribuição:** grava resumos (`resNFe`), notas completas (`procNFe`) e cancelamentos (`resEvento`).
  - No modo `FISCAL_SEFAZ_MODO=SIMULADO`, a consulta responde "nenhum documento".
  - No modo REAL, a consulta usa o certificado da filial.
- **Manifestação:** ciência, confirmação, desconhecimento e operação não realizada (esta com justificativa
  de 15 a 255 caracteres).
  - O evento é assinado e enviado para o Ambiente Nacional (`cOrgao` 91).
  - Uma manifestação conclusiva não se repete, e a ciência não vem depois dela.
  - Prazo de 180 dias para a conclusiva.
  - NF-e cancelada pelo emitente não pode ser confirmada.

"""Entregas por módulo (claude-2 — 07/12/2026): o que cada setor recebe e entrega, com as particularidades de cada um.

Núcleo comum (igual em todos): pedido → (gestor imediato, quando o tipo exige) → triagem → (aprovação do gestor do
setor, quando o tipo exige) → quadro (na fila → em andamento ⇄ aguardando quem pediu → em validação) → aceite de quem
pediu (com nota) → concluído. O que muda por setor fica aqui: os tipos de pedido, os prazos (SLA de resposta e de
solução), os campos que o pedido precisa trazer e o checklist que o setor cumpre antes de entregar.

O setor de Dados e Sistemas (módulo TI) tem o fluxo próprio e mais completo em app/modules/ti_projetos.

Cada módulo usa quatro recursos de permissão, com o prefixo do módulo (assim o "módulo desligado na filial" vale
sozinho): {P}_ENTREGAS (todo colaborador abre e acompanha), {P}_ENT_ATENDER (triagem e quadro), {P}_ENT_APROVAR
(gestor do setor) e {P}_ENT_CONFIG (tipos, prazos, campos e checklists).
"""

# módulo: (prefixo dos recursos, nome do setor, sistema dos perfis)
SETORES = {
    "COMERCIAL": ("CML", "Comercial e vendas", "COMERCIAL"),
    "SERVICOS": ("SRV", "Serviços e contratos", "COMERCIAL"),
    "COMPRAS": ("CMP", "Compras", "COMPRAS"),
    "ESTOQUE": ("EST", "Estoque e logística", "ESTOQUE"),
    "PRODUCAO": ("PRD", "Produção e qualidade", "PRODUCAO"),
    "PROJETOS": ("PRJ", "Projetos e obras", "PROJETOS"),
    "EXPANSAO": ("EXP", "Marketing, showroom e inovação", "EXPANSAO"),
    "FINANCEIRO": ("FIN", "Financeiro", "FINANCEIRO"),
    "CONTABIL": ("CTB", "Contabilidade e controladoria", "CONTABIL"),
    "FISCAL": ("FIS", "Fiscal", "FISCAL"),
    "RH": ("RH", "Pessoas (RH e departamento pessoal)", "RH"),
    "BI": ("BI", "Análise e BI", "GLOBAIS"),
}


def recursos(modulo: str) -> dict[str, str]:
    p = SETORES[modulo][0]
    return {"pedidos": f"{p}_ENTREGAS", "atender": f"{p}_ENT_ATENDER", "aprovar": f"{p}_ENT_APROVAR",
            "config": f"{p}_ENT_CONFIG"}


def C(chave, rotulo, tipo="texto", obrigatorio=True, opcoes=None):
    """Campo do pedido. tipo: texto | texto_longo | numero | valor | data | opcao."""
    return {"chave": chave, "rotulo": rotulo, "tipo": tipo, "obrigatorio": obrigatorio, "opcoes": opcoes or []}


# tipo: (código, nome, ajuda, exige gestor imediato, exige aprovação do gestor do setor, SLA resposta h, SLA solução h,
#        campos, checklist)
TIPOS = {
    "COMERCIAL": [
        ("CONDICAO_ESPECIAL", "Condição comercial especial", "Desconto, prazo ou brinde fora da política", True, True, 4, 24,
         [C("cliente", "Cliente"), C("valor", "Valor do orçamento", "valor"), C("desconto", "Desconto pedido (%)", "numero"),
          C("justificativa", "Por que o cliente precisa disso", "texto_longo")],
         ["Margem conferida após o desconto", "Histórico do cliente consultado", "Condição registrada no orçamento"]),
        ("MATERIAL_VENDAS", "Material de vendas", "Apresentação, catálogo ou proposta especial", False, False, 8, 72,
         [C("cliente", "Cliente ou ocasião", obrigatorio=False), C("data_uso", "Para quando", "data")],
         ["Conteúdo revisado", "Identidade visual aplicada", "Enviado a quem pediu"]),
        ("CADASTRO_CLIENTE", "Cadastro ou ajuste de cliente", "Cliente novo, limite de crédito, condição de pagamento",
         False, False, 4, 24, [C("cliente", "Cliente (nome ou CNPJ/CPF)"), C("o_que", "O que cadastrar ou mudar", "texto_longo")],
         ["Documento conferido", "Cadastro atualizado no ERP"]),
        ("ACOMPANHAR_PEDIDO", "Acompanhamento de pedido do cliente", "Status, prazo ou problema num pedido de venda",
         False, False, 2, 24, [C("pedido", "Número do pedido"), C("cliente", "Cliente")], ["Situação consultada", "Cliente informado"]),
    ],
    "SERVICOS": [
        ("VISITA_TECNICA", "Visita técnica ou montagem", "Agendar montador ou técnico no cliente", False, False, 4, 48,
         [C("cliente", "Cliente"), C("endereco", "Endereço", "texto_longo"), C("data_desejada", "Data desejada", "data")],
         ["Equipe definida", "Cliente confirmou a data", "Ordem de serviço aberta"]),
        ("PARECER_JURIDICO", "Parecer jurídico", "Dúvida legal, cláusula, notificação recebida", False, True, 8, 120,
         [C("assunto", "Assunto"), C("prazo_legal", "Há prazo legal? Qual", "data", False)],
         ["Documentos analisados", "Parecer escrito e assinado"]),
        ("CONTRATO_ADITIVO", "Contrato ou aditivo", "Minuta, revisão ou aditivo de contrato", True, True, 8, 120,
         [C("parte", "Com quem é o contrato"), C("valor", "Valor", "valor", False), C("objeto", "Objeto", "texto_longo")],
         ["Minuta revisada pelo jurídico", "Alçada de assinatura conferida", "Contrato arquivado"]),
        ("GARANTIA", "Garantia ou assistência", "Reclamação de produto entregue ao cliente", False, False, 2, 72,
         [C("cliente", "Cliente"), C("pedido", "Pedido ou nota", obrigatorio=False), C("defeito", "O que aconteceu", "texto_longo")],
         ["Fotos e evidências recebidas", "Cobertura da garantia avaliada", "Solução combinada com o cliente"]),
    ],
    "COMPRAS": [
        ("REQUISICAO_COMPRA", "Requisição de compra", "Comprar material, serviço ou equipamento", True, True, 4, 72,
         [C("item", "O que comprar", "texto_longo"), C("quantidade", "Quantidade", "numero"),
          C("valor_estimado", "Valor estimado", "valor", False), C("centro_custo", "Centro de custo", obrigatorio=False),
          C("data_necessaria", "Precisa até", "data")],
         ["Três cotações ou justificativa de fornecedor único", "Alçada de aprovação respeitada", "Pedido de compra emitido",
          "Prazo de entrega informado a quem pediu"]),
        ("COTACAO", "Cotação de preço", "Só saber preço e prazo, sem comprar ainda", False, False, 8, 72,
         [C("item", "O que cotar", "texto_longo"), C("quantidade", "Quantidade", "numero", False)],
         ["Fornecedores consultados", "Mapa de cotação enviado"]),
        ("CADASTRO_FORNECEDOR", "Cadastro de fornecedor", "Fornecedor novo ou atualização de dados", False, False, 8, 72,
         [C("fornecedor", "Fornecedor (nome e CNPJ)"), C("motivo", "Por que precisamos dele", "texto_longo")],
         ["Documentos e certidões conferidos", "Dados bancários validados", "Cadastro no ERP"]),
        ("ACOMPANHAR_ENTREGA", "Acompanhar compra em andamento", "Atraso ou dúvida de pedido de compra", False, False, 4, 48,
         [C("pedido", "Número do pedido de compra")], ["Fornecedor contatado", "Nova previsão informada"]),
    ],
    "ESTOQUE": [
        ("TRANSFERENCIA", "Transferência entre lojas ou depósitos", "Mover mercadoria de um local para outro", False, False,
         4, 48, [C("produto", "Produto(s)", "texto_longo"), C("origem", "De onde"), C("destino", "Para onde")],
         ["Saldo conferido na origem", "Nota ou romaneio emitido", "Recebimento confirmado no destino"]),
        ("ENTREGA_ESPECIAL", "Entrega ou coleta especial", "Entrega fora da rota, urgente ou com cuidado especial",
         False, True, 2, 24, [C("cliente", "Cliente ou local"), C("data", "Data", "data"), C("endereco", "Endereço", "texto_longo")],
         ["Veículo e equipe reservados", "Cliente avisado", "Comprovante de entrega"]),
        ("AJUSTE_INVENTARIO", "Ajuste ou contagem de estoque", "Divergência de saldo, contagem de um item", True, True, 8, 72,
         [C("produto", "Produto(s)", "texto_longo"), C("divergencia", "O que está diferente", "texto_longo")],
         ["Contagem física feita", "Causa registrada", "Ajuste lançado com aprovação"]),
        ("SEPARACAO", "Separação ou reserva de mercadoria", "Separar para venda, mostruário ou evento", False, False, 2, 24,
         [C("produto", "Produto(s)", "texto_longo"), C("para", "Para quê")], ["Itens separados", "Reserva registrada"]),
    ],
    "PRODUCAO": [
        ("ORDEM_ESPECIAL", "Produção sob medida", "Peça ou ambiente fora do padrão", True, True, 8, 240,
         [C("pedido", "Pedido de venda", obrigatorio=False), C("especificacao", "Especificação", "texto_longo"),
          C("data_necessaria", "Precisa até", "data")],
         ["Projeto técnico conferido", "Material disponível", "Ordem de produção aberta", "Inspeção de qualidade feita"]),
        ("NAO_CONFORMIDADE", "Não conformidade", "Defeito de produção ou de fornecedor", False, False, 2, 72,
         [C("produto", "Produto ou lote"), C("defeito", "Descrição do defeito", "texto_longo")],
         ["Causa raiz analisada", "Ação corretiva definida", "Eficácia verificada"]),
        ("MANUTENCAO", "Manutenção de equipamento", "Máquina parada ou com problema", False, False, 1, 24,
         [C("equipamento", "Equipamento"), C("problema", "O que está acontecendo", "texto_longo"),
          C("parado", "Está parado?", "opcao", opcoes=["Sim", "Não"])],
         ["Diagnóstico feito", "Peças providenciadas", "Equipamento testado"]),
    ],
    "PROJETOS": [
        ("PROJETO_AMBIENTE", "Projeto de ambiente", "Projeto para orçamento ou venda", False, False, 8, 120,
         [C("cliente", "Cliente"), C("ambientes", "Ambientes", "texto_longo"), C("medidas", "Tem medidas? Onde estão",
                                                                                obrigatorio=False)],
         ["Medição conferida", "Projeto revisado", "Enviado para aprovação do cliente"]),
        ("VISITA_OBRA", "Visita ou medição de obra", "Medir, vistoriar ou acompanhar obra", False, False, 4, 72,
         [C("cliente", "Cliente"), C("endereco", "Endereço", "texto_longo"), C("data_desejada", "Data desejada", "data")],
         ["Visita agendada", "Relatório da visita anexado"]),
        ("AJUSTE_PROJETO", "Ajuste de projeto", "Mudança em projeto já feito", False, True, 4, 72,
         [C("projeto", "Projeto ou contrato"), C("ajuste", "O que muda", "texto_longo")],
         ["Impacto em prazo e custo avaliado", "Cliente aprovou a mudança", "Nova versão do projeto"]),
    ],
    "EXPANSAO": [
        ("PECA_MARKETING", "Peça de marketing", "Post, banner, catálogo, convite", False, False, 8, 72,
         [C("formato", "Formato", "opcao", opcoes=["Post", "Story", "Banner", "Impresso", "Vídeo", "Outro"]),
          C("canal", "Onde vai ser usada"), C("data_uso", "Data de uso", "data"), C("texto", "Texto ou ideia", "texto_longo")],
         ["Briefing entendido", "Peça aprovada por quem pediu", "Identidade visual conferida", "Arquivo final entregue"]),
        ("EVENTO_SHOWROOM", "Evento ou ação no showroom", "Evento, visita guiada, vitrine", True, True, 8, 240,
         [C("data", "Data", "data"), C("publico", "Público esperado", "numero", False), C("verba", "Verba estimada", "valor", False)],
         ["Orçamento aprovado", "Fornecedores contratados", "Convites enviados", "Relatório pós-evento"]),
        ("CAMPANHA", "Campanha", "Campanha de vendas ou de marca", True, True, 24, 480,
         [C("objetivo", "Objetivo", "texto_longo"), C("periodo", "Período"), C("verba", "Verba", "valor", False)],
         ["Plano aprovado", "Peças produzidas", "Resultados medidos"]),
        ("MELHORIA_PROCESSO", "Ideia ou melhoria de processo", "Sugestão para fazer melhor", False, False, 24, 480,
         [C("ideia", "Ideia", "texto_longo"), C("ganho", "Ganho esperado", "texto_longo", False)],
         ["Ideia avaliada", "Responsável definido"]),
    ],
    "FINANCEIRO": [
        ("PAGAMENTO", "Pagamento", "Pagar fornecedor, guia ou despesa", True, True, 4, 48,
         [C("favorecido", "Quem recebe"), C("valor", "Valor", "valor"), C("vencimento", "Vencimento", "data"),
          C("documento", "Nota, boleto ou documento", obrigatorio=False)],
         ["Documento fiscal conferido", "Alçada de aprovação respeitada", "Título lançado", "Pagamento agendado",
          "Comprovante anexado"]),
        ("REEMBOLSO", "Reembolso de despesa", "Devolver despesa paga pelo colaborador", True, False, 8, 120,
         [C("valor", "Valor", "valor"), C("data_despesa", "Data da despesa", "data"), C("motivo", "Motivo", "texto_longo")],
         ["Comprovantes conferidos", "Política de despesas respeitada", "Reembolso pago"]),
        ("ADIANTAMENTO", "Adiantamento", "Adiantar valor para viagem ou compra", True, True, 4, 48,
         [C("valor", "Valor", "valor"), C("finalidade", "Para quê", "texto_longo"), C("data", "Precisa até", "data")],
         ["Aprovação conferida", "Valor transferido", "Prazo de prestação de contas definido"]),
        ("NEGOCIACAO_COBRANCA", "Negociação ou cobrança de cliente", "Parcelar, prorrogar ou cobrar", False, True, 4, 72,
         [C("cliente", "Cliente"), C("valor", "Valor em aberto", "valor"), C("proposta", "Proposta", "texto_longo")],
         ["Histórico de pagamento consultado", "Acordo registrado", "Boletos novos emitidos"]),
        ("CONSULTA_FINANCEIRA", "Consulta ou ajuste financeiro", "Saldo, baixa, conciliação, segunda via", False, False, 4, 48,
         [C("assunto", "Assunto", "texto_longo")], ["Consulta feita", "Resposta enviada"]),
    ],
    "CONTABIL": [
        ("LANCAMENTO", "Lançamento ou ajuste contábil", "Reclassificar, provisionar, corrigir lançamento", False, True, 8, 120,
         [C("periodo", "Competência"), C("ajuste", "O que ajustar e por quê", "texto_longo"), C("valor", "Valor", "valor", False)],
         ["Documento de suporte anexado", "Lançamento conferido", "Período ainda aberto ou reaberto com aprovação"]),
        ("RELATORIO_GERENCIAL", "Relatório gerencial", "DRE, centro de custo, análise", False, False, 8, 120,
         [C("relatorio", "O que precisa", "texto_longo"), C("periodo", "Período")], ["Dados conferidos", "Relatório entregue"]),
        ("PATRIMONIO", "Patrimônio", "Baixa, transferência ou cadastro de bem", True, True, 8, 120,
         [C("bem", "Bem (plaqueta ou descrição)"), C("movimento", "Baixa, transferência ou cadastro",
                                                    "opcao", opcoes=["Baixa", "Transferência", "Cadastro"])],
         ["Bem localizado", "Movimento registrado no patrimônio"]),
    ],
    "FISCAL": [
        ("NOTA_FISCAL", "Emissão ou correção de nota", "Nota de remessa, devolução, carta de correção", False, False, 2, 24,
         [C("operacao", "Operação"), C("pedido", "Pedido ou nota de origem", obrigatorio=False),
          C("detalhe", "Detalhes", "texto_longo")],
         ["CFOP e tributação conferidos", "Nota autorizada", "XML/DANFE enviado"]),
        ("CANCELAMENTO_NF", "Cancelamento de nota", "Cancelar nota emitida (prazo legal curto)", False, True, 1, 8,
         [C("nota", "Número da nota"), C("motivo", "Motivo", "texto_longo")],
         ["Prazo legal de cancelamento conferido", "Cancelamento autorizado pela SEFAZ", "Financeiro avisado"]),
        ("CADASTRO_FISCAL", "Cadastro fiscal de produto", "NCM, CEST, origem, tributação", False, False, 8, 72,
         [C("produto", "Produto(s)", "texto_longo")], ["NCM validado", "Regra tributária aplicada"]),
        ("CONSULTA_TRIBUTARIA", "Consulta tributária", "Dúvida de imposto numa operação", False, False, 8, 72,
         [C("duvida", "Dúvida", "texto_longo")], ["Legislação consultada", "Resposta documentada"]),
    ],
    "RH": [
        ("FERIAS", "Férias", "Programar ou alterar férias", True, False, 8, 120,
         [C("inicio", "Início", "data"), C("dias", "Dias", "numero"), C("abono", "Vender 10 dias?", "opcao", opcoes=["Não", "Sim"])],
         ["Período aquisitivo conferido", "Aviso de férias emitido", "Pagamento programado"]),
        ("DOCUMENTO", "Declaração ou documento", "Declaração, holerite, informe de rendimentos", False, False, 8, 48,
         [C("documento", "Qual documento"), C("finalidade", "Para quê", obrigatorio=False)],
         ["Documento emitido", "Entregue ao colaborador"]),
        ("AJUSTE_PONTO", "Ajuste de ponto", "Batida esquecida ou errada", True, False, 8, 72,
         [C("data", "Dia", "data"), C("horarios", "Horários corretos"), C("motivo", "Motivo", "texto_longo")],
         ["Justificativa conferida", "Ponto ajustado"]),
        ("VAGA", "Abertura de vaga", "Contratar ou substituir alguém", True, True, 24, 720,
         [C("cargo", "Cargo"), C("motivo", "Aumento de quadro ou substituição", "opcao",
                                 opcoes=["Aumento de quadro", "Substituição"]), C("perfil", "Perfil da pessoa", "texto_longo")],
         ["Orçamento de pessoal aprovado", "Vaga divulgada", "Candidato aprovado", "Admissão concluída"]),
        ("TREINAMENTO", "Treinamento", "Curso, capacitação ou integração", True, True, 24, 240,
         [C("tema", "Tema"), C("participantes", "Quem participa", "texto_longo"), C("custo", "Custo estimado", "valor", False)],
         ["Fornecedor ou instrutor definido", "Turma agendada", "Presença registrada"]),
    ],
    "BI": [
        ("RELATORIO_PAINEL", "Relatório ou painel", "Painel, indicador ou relatório novo", False, False, 8, 120,
         [C("pergunta", "Qual pergunta o relatório responde", "texto_longo"), C("frequencia", "Com que frequência",
                                                                             obrigatorio=False)],
         ["Fonte dos dados validada", "Números conferidos com o setor", "Publicado para quem pediu"]),
        ("EXTRACAO", "Extração de dados", "Planilha com dados do ERP", False, False, 4, 48,
         [C("dados", "Quais dados", "texto_longo"), C("periodo", "Período")],
         ["Permissão para os dados conferida (LGPD)", "Extração entregue"]),
        ("AJUSTE_INDICADOR", "Ajuste de indicador", "Número que parece errado num painel", False, False, 4, 72,
         [C("indicador", "Indicador"), C("problema", "O que parece errado", "texto_longo")],
         ["Cálculo revisado", "Correção publicada"]),
    ],
}

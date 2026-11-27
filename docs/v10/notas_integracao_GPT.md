# Notas de versão — integração V10

Integração dos 11 pacotes na `claude-2`, sem publicação nem alteração da `main`.

## Mudanças de comportamento

- Pedido de férias exige substituto; sem `substituto_id`, retorna 422. Sobreposição na equipe avisa o gestor na etapa de aprovação.
- Aceite de OS recusa kit do técnico com saldo pendente de devolução/conciliação.
- Replanejar uma atividade desloca as sucessoras dependentes.
- Orçamento usa o preço de tabela do servidor e revalida a alçada ao aceitar e converter.
- Título em disputa não recebe juros e multa enquanto estiver nessa condição.
- Documento com envelope em assinatura não pode ser publicado novamente.
- Ciência de política exige visualizar o documento antes.
- Os modelos de pendência avulsa e incidente de integração têm nomes específicos no registro interno, evitando colisões com Formalização e LGPD; nomes de tabela e APIs foram preservados.
- Caixa de pendências reúne os provedores de D e E, mantém a versão do documento e trata falha isolada de provedor; preferências de avisos e canais têm uma única definição.
- ECO cria uma única versão de ficha nos efeitos B/C2/C3; a existência de alterações estruturadas determina ativação ou permanência em rascunho.
- Atividade com requisito SST em produção ou na agenda de engenharia exige funcionário identificado e aptidão vigente, ou exceção concedida pelo SST.
- Informe de rendimentos publicado pelo DP fica disponível somente ao próprio colaborador; calibração inclui potencial e impedimento declarado.

## Limites da entrega

E2 foi conferido: 11 itens parciais com backend e três não implementados, detalhados em `execucao_pacote_E2.md`. Não se deve tratar os 11 branches integrados como 11 pacotes funcionalmente fechados.

Voz, OCR, MFA, REP, canais reais de comunicação e serviços de rotas dependem de contratação. Os testes usam dados simulados e não homologam obrigações fiscais, cálculos em dados reais ou integrações bancárias. A interface inteira não foi traduzida; a preferência se aplica aos textos de Meu perfil. O fluxo offline de Serviços ainda requer verificação no aparelho.

Resultados e commit de entrega: `integracao_GPT.md` e histórico Git.

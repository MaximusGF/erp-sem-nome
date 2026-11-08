# Guias rápidos por perfil

Uma página por cargo: o que olhar todo dia, as tarefas mais comuns e as regras que mais aparecem. O detalhe de
cada tela está no [manual do usuário](manual-usuario.md).

No ambiente de homologação existem usuários de teste para cada perfil (senha `Teste@2026`), listados no
[guia de implantação e homologação](guia-implantacao-homologacao.md#usuarios-de-teste).

---

## Comprador

**Todo dia:** Compras → Painel de compras; Requisição e cotação → Triagem; Pedido e recebimento → Acompanhamento
de OCs (atrasadas em destaque).

1. Triagem: atenda pelo estoque o que houver; consolide requisições da mesma categoria.
2. Crie a RFQ com pelo menos o mínimo de fornecedores da categoria e envie.
3. No mapa comparativo, registre a avaliação técnica de cada proposta antes de escolher.
4. Adjudique com justificativa; emita a OC; acompanhe a confirmação do fornecedor.
5. Problema na entrega: abra a não conformidade de fornecimento e decida mercadoria e correção.

**Regras que mais aparecem:** proposta não conforme não vence; fornecedor bloqueado só com exceção aprovada; OC
confirmada não aumenta preço nem quantidade.

## Aprovador (gestor de área)

**Todo dia:** Meu espaço → Central de tarefas.

1. Abra a tarefa, leia o documento e decida: aprovar, devolver (diga o que falta) ou rejeitar.
2. Antes das férias, cadastre a delegação (Meu espaço → Delegações) com limite dentro da sua alçada.

**Regras:** você não aprova o que você mesmo pediu; tarefas vencidas sobem para o nível seguinte (o prazo conta
dias úteis).

## Financeiro

**Todo dia:** Financeiro → Painel financeiro; Caixa e bancos → Conciliação; Fluxo de caixa.

1. Baixe recebimentos e pagamentos; concilie o extrato (uma linha do banco não liquida dois títulos).
2. Monte o lote de pagamentos, envie para aprovação; após aprovado, gere e transmita a remessa.
3. Importe o retorno; trate rejeições (reprocessar com novo favorecido) e resultados desconhecidos (consultar).
4. Crédito: aumentos de limite e exceções em Cadastros → Crédito — limites e exceções.

**Regras:** título com pagamento bloqueado não baixa; lote alterado depois de aprovado não gera remessa; quem
montou o lote não o autoriza.

## Fiscal

**Todo dia:** Fiscal → Monitor de NF-e; Painel de rejeições; Documentos recebidos.

1. Transmita as NF-e geradas; trate rejeições corrigindo a causa e regerando.
2. Escriture os documentos recebidos; feche a apuração do mês.
3. Registre a entrega das obrigações com o recibo.
4. Mudança de regra de tributação: crie a regra com escopo e vigência, cadastre casos de teste, execute e publique.

**Regras:** NF-e autorizada não é editada (só carta de correção ou cancelamento no prazo); entrega sem recibo não
conta; regra publicada não é editada.

## Contador / controller

**Mensal:** Contábil → Fechamento assistido (checklist), Conciliação, Balancete, DRE.

1. Concilie as contas com auxiliar (clientes, fornecedores, estoque) ou justifique as diferenças.
2. Rode o fechamento; pendências de outras áreas podem ser aceitas com motivo, conciliação não.
3. Reabertura só com motivo; o refechamento registra os lançamentos feitos no intervalo.

## Estoquista / logística

**Todo dia:** Estoque → Saldos; Armazém (WMS) → Entradas, Separação, Expedição; Logística → Ordens de transporte.

1. Entrada: confira às cegas e armazene (o sistema sugere o endereço).
2. Separação e expedição são passos diferentes; separar não é expedir.
3. Inventário: conte, reconte as divergências e peça o ajuste (aprovado por outra pessoa).
4. Devoluções de venda aparecem na Inspeção de retorno até a qualidade decidir.

**Regras:** quarentena não é disponível; endereço bloqueado não movimenta.

## Vendedor / consultor

**Todo dia:** Comercial → Funil e carteira; Agenda; Dossiês.

1. Registre o lead, converta em oportunidade, marque a visita com horário.
2. Monte o dossiê do cliente com os ambientes; faça a formalização com os itens.
3. Precisa de prazo? Use a Promessa ATP/CTP antes de prometer data ao cliente.
4. Produto configurável (persiana, módulo)? Use o Configurador multimarcas.

**Regras:** desconto acima da alçada vai para aprovação; formalização aprovada muda só por aditivo; probabilidade
da oportunidade não vira pedido.

## Engenharia Bontempo

**Todo dia:** Projetos e obras → Engenharia Bontempo.

1. Briefing do ambiente → medição (quando o ambiente estiver apto) → desenvolvimento técnico.
2. Revisão técnica presa ao arquivo; qualquer alteração depois da liberação exige nova verificação.
3. Liberação para produção e aceite técnico.

## Qualidade

**Todo dia:** Produção e qualidade → Não conformidades, Inspeções, Inspeção de retorno.

1. Abra a NC, defina contenção (bloqueia só os lotes afetados), investigue a causa com evidência.
2. Aprove o plano CAPA; verifique a eficácia depois da última ação (outra pessoa).
3. Inspeção de retorno: libere ou rejeite com laudo.

## RH

**Todo dia:** Pessoas → Colaboradores, Ponto, Folha; Competências e PDI.

1. Admissão, ponto e folha mensal; eventos do eSocial.
2. Competências e PDI pactuados com o colaborador; cursos não mudam proficiência sem avaliação.
3. Ciclo de desempenho: autoavaliação e avaliação são privadas até a devolutiva.

## Administrador do sistema

**Rotina:** Administração do sistema → Usuários e acessos, Segurança, Administração técnica.

1. Crie usuários e dê acesso por empresa, sistema e perfil (nenhum perfil concede tudo).
2. Revise acessos periodicamente; desative quem saiu (as sessões caem na hora).
3. Acompanhe backups, rotinas agendadas e o monitor de integrações e fluxos F01–F18.
4. Mudança de organograma: crie a proposta, simule, peça pareceres, revalide os acessos e efetive.

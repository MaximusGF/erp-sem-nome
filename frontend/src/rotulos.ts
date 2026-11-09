// Texto legível para códigos de situação vindos da API (ex.: EM_COTACAO → "Em cotação", NFE_AUTORIZADA → "NF-e autorizada").
// Só apresentação: filtros, classes CSS e chamadas continuam usando o código. Texto que não é código volta como veio.

// Palavras que no código ficam sem acento.
const ACENTOS: Record<string, string> = {
  elegiveis: 'elegíveis', excluidos: 'excluídos', medicao: 'medição',
  acao: 'ação', acoes: 'ações', analise: 'análise', apuracao: 'apuração', aprovacao: 'aprovação', ate: 'até', ausencia: 'ausência',
  autorizacao: 'autorização', avaliacao: 'avaliação', cobranca: 'cobrança', comunicacao: 'comunicação', conciliacao: 'conciliação',
  concluido: 'concluído', concluida: 'concluída', conferencia: 'conferência', contestacao: 'contestação', contingencia: 'contingência',
  correcao: 'correção', cotacao: 'cotação', credito: 'crédito', critica: 'crítica', critico: 'crítico', debito: 'débito',
  devolucao: 'devolução', disponivel: 'disponível', distribuicao: 'distribuição', divergencia: 'divergência', documentacao: 'documentação',
  elaboracao: 'elaboração', emergencia: 'emergência', emissao: 'emissão', execucao: 'execução', expedicao: 'expedição',
  homologacao: 'homologação', implantacao: 'implantação', inicio: 'início', indisponivel: 'indisponível', inspecao: 'inspeção',
  integracao: 'integração', invalida: 'inválida', invalido: 'inválido', inutilizacao: 'inutilização', liberacao: 'liberação',
  manutencao: 'manutenção', media: 'média', nao: 'não', negociacao: 'negociação', notificacao: 'notificação', numero: 'número',
  ocorrencia: 'ocorrência', operacao: 'operação', orcamento: 'orçamento', orcado: 'orçado', pendencia: 'pendência', periodo: 'período',
  possivel: 'possível', previa: 'prévia', producao: 'produção', programacao: 'programação', publicacao: 'publicação',
  recepcao: 'recepção', rejeicao: 'rejeição', renegociacao: 'renegociação', requisicao: 'requisição', rescisao: 'rescisão',
  retencao: 'retenção', revisao: 'revisão', saida: 'saída', separacao: 'separação', servico: 'serviço', servicos: 'serviços',
  situacao: 'situação', solicitacao: 'solicitação', suspensao: 'suspensão', tecnica: 'técnica', tecnico: 'técnico',
  transferencia: 'transferência', transito: 'trânsito', transmissao: 'transmissão', urgencia: 'urgência', validacao: 'validação',
  valida: 'válida', valido: 'válido', vigencia: 'vigência',
}

// Siglas que continuam em maiúsculas (ou na grafia oficial).
const SIGLAS: Record<string, string> = {
  api: 'API', bi: 'BI', cnpj: 'CNPJ', cpf: 'CPF', crm: 'CRM', cte: 'CT-e', ecd: 'ECD', ecf: 'ECF', efd: 'EFD', erp: 'ERP',
  esocial: 'eSocial', http: 'HTTP', icms: 'ICMS', ipi: 'IPI', kpi: 'KPI', lgpd: 'LGPD', mdfe: 'MDF-e', mfa: 'MFA', nf: 'NF',
  nfe: 'NF-e', nfse: 'NFS-e', oc: 'OC', ok: 'OK', op: 'OP', os: 'OS', pdf: 'PDF', pix: 'Pix', rh: 'RH', rfq: 'RFQ', sefaz: 'Sefaz',
  sla: 'SLA', sped: 'SPED', sso: 'SSO', ti: 'TI', url: 'URL', xml: 'XML',
}

const CODIGO = /^[A-Z][A-Z0-9]*(_[A-Z0-9]+)*$/

export function rotuloCodigo(valor: unknown): string {
  if (valor == null) return ''
  const s = String(valor)
  if (!CODIGO.test(s) && !/^[a-z][a-z0-9]*(_[a-z0-9]+)+$/.test(s)) return s
  const palavras = s.toLowerCase().split('_').map(p => SIGLAS[p] ?? ACENTOS[p] ?? p)
  const [primeira, ...resto] = palavras
  return [primeira === primeira.toLowerCase() ? primeira.charAt(0).toUpperCase() + primeira.slice(1) : primeira, ...resto].join(' ')
}

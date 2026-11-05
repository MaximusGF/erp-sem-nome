// Contratos e jurídico (Atlas ERP-0302 a ERP-0311) e contencioso (processos judiciais e procurações)
import { useEffect, useState } from 'react'
import { api, brl, dataBR, hoje } from '../api'
import FichaDominio, { Aba, Acao, Campo, Coluna, Kpi, Situacao, fmt, useRefs } from '../components/FichaDominio'
import { confirmar, pedirTexto } from '../components/Dialogo'

const B = '/contratos'
const REFS = {
  parceiros: '/cadastros/parceiros', usuarios: '/usuarios', naturezas: '/cadastros/naturezas',
  centros: '/contabil/centros-custo', contratos: `${B}/contratos`, modelos: `${B}/clausulas-modelo?ativo=true`,
  contas: '/contabil/contas?analiticas=true', processos: `${B}/processos`,
}
const TIPOS = ['PRESTACAO_SERVICO', 'FORNECIMENTO', 'VENDA', 'LOCACAO', 'PARCERIA', 'CONFIDENCIALIDADE', 'OBRA', 'LICENCIAMENTO', 'OUTRO']
const ESTADOS = ['MINUTA', 'EM_REVISAO', 'EM_APROVACAO', 'APROVADO', 'EM_ASSINATURA', 'VIGENTE', 'ENCERRADO', 'RESCINDIDO', 'CANCELADO']
const AREAS = ['JURIDICO', 'FINANCEIRO', 'COMERCIAL', 'DIRETORIA', 'COMPLIANCE']
const contratoRef: Campo = { k: 'contrato_id', r: 'Contrato', t: 'ref', ref: 'contratos', span: 2 }
const filtroContrato: Campo = { k: 'contrato_id', r: 'Contrato', t: 'ref', ref: 'contratos' }
const motivo: Campo[] = [{ k: 'motivo', r: 'Motivo', t: 'area' }]
const parecer: Campo[] = [{ k: 'parecer', r: 'Parecer', t: 'area' }]
const Tabela = ({ cab, linhas }: { cab: string[]; linhas: React.ReactNode[][] }) =>
  <div className="tabela"><table><thead><tr>{cab.map(c => <th key={c}>{c}</th>)}</tr></thead>
    <tbody>{linhas.map((l, i) => <tr key={i}>{l.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody></table>
    {linhas.length === 0 && <div className="vazio">Nada registrado.</div>}</div>
const colContrato: Coluna = { r: 'Contrato', v: x => x.contrato }

// ---- Central de contratos (ERP-0302) -------------------------------------------------------------------

export function CentralContratos() {
  const refs = useRefs(REFS)
  const [dias, setDias] = useState(90)
  const [d, setD] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api(`${B}/painel?dias=${dias}`).then(setD).catch(e => setErro(e.message)) }, [dias])
  return (
    <FichaDominio titulo="Central de contratos" base={`${B}/contratos`} refs={refs} semDetalhe
      filtros={[{ k: 'estado', r: 'Situação', t: 'lista', op: ESTADOS }, { k: 'tipo', r: 'Tipo', t: 'lista', op: TIPOS },
        { k: 'natureza', r: 'Natureza', t: 'lista', op: ['RECEITA', 'DESPESA', 'SEM_VALOR'] }, { k: 'q', r: 'Busca' }]}
      colunas={[{ r: 'Número', v: x => x.numero_interno }, { r: 'Contraparte', v: x => x.contraparte }, { r: 'Gestor', v: x => x.gestor },
        { r: 'Fim', v: x => (x.prazo_indeterminado ? 'Indeterminado' : fmt.data(x.vigencia_fim)) },
        { r: 'Valor atual', v: x => brl(x.valor_atual), num: true }, { r: 'Saldo', v: x => brl(x.saldo), num: true },
        { r: 'Situação', v: x => <Situacao s={x.estado} /> }]}
      topo={<>
        {erro && <div className="erro">{erro}</div>}
        <div className="filtros"><label>Período (dias)<input type="number" value={dias} onChange={e => setDias(Number(e.target.value) || 90)} /></label></div>
        {d && <>
          <div className="cards">
            <Kpi rotulo="Contratos ativos" valor={d.ativos} />
            <Kpi rotulo="Próximos vencimentos" valor={d.proximos_vencimentos} alerta={d.proximos_vencimentos > 0} />
            <Kpi rotulo="Reajustes previstos" valor={d.reajustes_previstos} />
            <Kpi rotulo="Pendências de assinatura" valor={d.pendencias_assinatura} alerta={d.pendencias_assinatura > 0} />
            <Kpi rotulo="Valor comprometido (despesa)" valor={brl(d.valor_comprometido)} />
            <Kpi rotulo="A receber (receita)" valor={brl(d.valor_a_receber)} />
          </div>
          {d.vencendo.length > 0 && <><h3>Vencendo no período</h3><Tabela cab={['Contrato', 'Fim', 'Renovação automática']}
            linhas={d.vencendo.map((v: any) => [v.numero_interno, dataBR(v.fim), v.renovacao_automatica ? 'Sim' : 'Não'])} /></>}
          {d.formalizacoes.length > 0 && <><h3>Contratos das formalizações comerciais</h3><Tabela cab={['Número', 'Formalização', 'Valor', 'Assinado em', 'Dono do documento', 'Situação']}
            linhas={d.formalizacoes.map((f: any) => [f.numero, f.formalizacao_id, brl(f.valor), dataBR(f.assinado_em), f.dono, f.estado])} /></>}
          <h3>Contratos</h3>
        </>}
      </>} />
  )
}

// ---- Cadastro e minuta (ERP-0303) ------------------------------------------------------------------------

const ABAS_CONTRATO: Aba[] = [
  { t: 'Contexto corporativo', campos: [
    { k: 'contraparte_id', r: 'Contraparte', t: 'ref', ref: 'parceiros', span: 2 }, { k: 'tipo_contrato', r: 'Tipo contrato', t: 'lista', op: TIPOS },
    { k: 'natureza', r: 'Natureza', t: 'lista', op: ['RECEITA', 'DESPESA', 'SEM_VALOR'] }, { k: 'gestor_id', r: 'Gestor contrato', t: 'ref', ref: 'usuarios' },
    { k: 'vigencia_inicio', r: 'Vigência início', t: 'data' }, { k: 'vigencia_fim', r: 'Vigência fim', t: 'data' },
    { k: 'prazo_indeterminado', r: 'Prazo indeterminado', t: 'check' }, { k: 'valor_contrato', r: 'Valor contrato', t: 'moeda' },
    { k: 'moeda', r: 'Moeda' }] },
  { t: 'Identificação e operação', campos: [
    { k: 'numero_interno', r: 'Número interno (vazio = automático)' }, { k: 'versao_minuta', r: 'Versão minuta' },
    { k: 'responsavel_juridico_id', r: 'Responsável jurídico', t: 'ref', ref: 'usuarios', span: 2 },
    { k: 'contratante', r: 'Contratante', span: 2 }, { k: 'contratado', r: 'Contratado', span: 2 },
    { k: 'objeto', r: 'Objeto', t: 'area' }, { k: 'lei_aplicavel', r: 'Lei aplicável', span: 2 }, { k: 'foro', r: 'Foro', span: 2 },
    { k: 'formalizacao_id', r: 'Formalização comercial (id)', t: 'num' }] },
  { t: 'Valores e cálculos', campos: [
    { k: 'periodicidade_faturamento', r: 'Faturamento', t: 'lista', op: ['MENSAL', 'BIMESTRAL', 'TRIMESTRAL', 'SEMESTRAL', 'ANUAL', 'UNICA', 'MEDICAO'] },
    { k: 'dia_vencimento', r: 'Dia de vencimento', t: 'num' }, { k: 'natureza_financeira_id', r: 'Natureza financeira', t: 'ref', ref: 'naturezas' },
    { k: 'centro_custo_id', r: 'Centro de custo', t: 'ref', ref: 'centros' },
    { k: 'indice_reajuste', r: 'Índice de reajuste', t: 'lista', op: ['IPCA', 'IGPM', 'INPC', 'FIXO'] },
    { k: 'percentual_fixo_reajuste', r: '% fixo de reajuste', t: 'num' }, { k: 'periodicidade_reajuste_meses', r: 'Periodicidade reajuste (meses)', t: 'num' },
    { k: 'data_base_reajuste', r: 'Data-base', t: 'data' }, { k: 'renovacao_automatica', r: 'Renovação automática', t: 'check' },
    { k: 'prazo_aviso_dias', r: 'Prazo de aviso (dias)', t: 'num' }, { k: 'multa_rescisoria_percentual', r: 'Multa rescisória (%)', t: 'num' },
    { k: 'areas_aprovadoras', r: `Áreas aprovadoras (${AREAS.join(', ')})`, span: 2 }] },
  { t: 'Arquivos e evidências', campos: [{ k: 'anexo_minuta', r: 'Anexo minuta (arquivo ou link)', span: 4 }] },
  { t: 'Partes', grade: { k: 'partes', r: 'Partes', novo: { parceiro_id: null, papel: 'CONTRATANTE', representante: '', documento: '' }, campos: [
    { k: 'parceiro_id', r: 'Parceiro', t: 'ref', ref: 'parceiros' }, { k: 'papel', r: 'Papel', t: 'lista', op: ['CONTRATANTE', 'CONTRATADO', 'INTERVENIENTE', 'FIADOR', 'TESTEMUNHA'] },
    { k: 'representante', r: 'Representante' }, { k: 'documento', r: 'CPF do representante' }] } },
  { t: 'Cláusulas', grade: { k: 'clausulas', r: 'Cláusulas', novo: { modelo_id: null, titulo: '', texto: '' }, campos: [
    { k: 'modelo_id', r: 'Da biblioteca', t: 'ref', ref: 'modelos' }, { k: 'titulo', r: 'Título' }, { k: 'texto', r: 'Texto', t: 'area' }] } },
]
const novoContrato = () => ({ tipo_contrato: 'PRESTACAO_SERVICO', natureza: 'RECEITA', vigencia_inicio: hoje(), moeda: 'BRL', versao_minuta: '1',
  periodicidade_faturamento: 'MENSAL', dia_vencimento: 10, periodicidade_reajuste_meses: 12, prazo_aviso_dias: 30, multa_rescisoria_percentual: 0,
  areas_aprovadoras: 'JURIDICO,FINANCEIRO', valor_contrato: 0, partes: [], clausulas: [] })

function DetalheContrato({ c, recarregar, setErro }: { c: any; recarregar: () => void; setErro: (m: string) => void }) {
  const faturar = async (p: any) => (await confirmar(`Faturar a parcela ${p.numero} (${brl(p.valor)})? O título vai para o Financeiro.`)) &&
    api(`${B}/contratos/${c.id}/parcelas/${p.id}/faturar`, { body: {} }).then(recarregar).catch(e => setErro(e.message))
  return <>
    <p><strong>{c.numero_interno}</strong> · versão {c.versao} · {c.objeto} · valor atual {brl(c.valor_atual)} · faturado {brl(c.faturado)} · saldo {brl(c.saldo)}</p>
    <h3>Cronograma de faturamento</h3>
    <Tabela cab={['Parcela', 'Competência', 'Vencimento', 'Valor', 'Situação', '']} linhas={c.parcelas.map((p: any) => [p.numero, p.competencia, dataBR(p.vencimento), brl(p.valor),
      <Situacao s={p.estado} />, p.estado === 'PREVISTA' && c.estado === 'VIGENTE' ? <button className="pequeno" onClick={async () => await faturar(p)}>Faturar</button> : (p.titulo_id ? `título ${p.titulo_id}` : '')])} />
    <h3>Aprovações</h3>
    <Tabela cab={['Versão', 'Área', 'Decisão', 'Usuário', 'Data', 'Parecer']} linhas={c.aprovacoes.map((a: any) => [a.versao, a.area, <Situacao s={a.decisao} />, a.usuario ?? '—', dataBR(a.data), a.parecer ?? ''])} />
    <h3>Signatários</h3>
    <Tabela cab={['Ordem', 'Nome', 'E-mail', 'Documento', 'Assinou', 'Evidência']} linhas={c.signatarios.map((s: any) => [s.ordem, s.nome, s.email, s.documento ?? '', s.assinou ? dataBR(s.assinado_em) : 'Não', s.evidencia ?? ''])} />
    <h3>Versões congeladas</h3>
    <Tabela cab={['Versão', 'Origem', 'SHA-256', 'Data']} linhas={c.versoes.map((v: any) => [v.versao, v.origem, <code>{v.sha256}</code>, dataBR(v.data)])} />
    <h3>Linha do tempo</h3>
    <Tabela cab={['Data', 'Ação', 'Estado', 'Usuário', 'Descrição']} linhas={c.eventos.map((e: any) => [dataBR(e.data), e.acao, e.estado_posterior ?? '', e.usuario ?? '', e.descricao])} />
  </>
}

const colunasContrato: Coluna[] = [{ r: 'Número', v: x => x.numero_interno }, { r: 'Tipo', v: x => x.tipo_contrato },
  { r: 'Contraparte', v: x => x.contraparte }, { r: 'Vigência', v: x => `${dataBR(x.vigencia_inicio)} a ${x.vigencia_fim ? dataBR(x.vigencia_fim) : 'indeterminado'}` },
  { r: 'Valor atual', v: x => brl(x.valor_atual), num: true }, { r: 'Versão', v: x => x.versao }, { r: 'Situação', v: x => <Situacao s={x.estado} /> }]

export function CadastroContratos() {
  const refs = useRefs(REFS)
  const acoes: Acao[] = [
    { r: 'Enviar ao jurídico', url: x => `${B}/contratos/${x.id}/enviar-revisao`, quando: x => x.estado === 'MINUTA', confirma: 'Enviar a minuta para revisão jurídica?' },
    { r: 'Gerar cronograma', url: x => `${B}/contratos/${x.id}/cronograma`, quando: x => ['APROVADO', 'EM_ASSINATURA', 'VIGENTE'].includes(x.estado) && x.periodicidade_faturamento !== 'MEDICAO',
      confirma: 'Regerar as parcelas previstas com o saldo não faturado?' },
    { r: 'Encerrar', url: x => `${B}/contratos/${x.id}/encerrar`, quando: x => x.estado === 'VIGENTE', confirma: 'Encerrar o contrato no fim da vigência?' },
    { r: 'Cancelar', url: x => `${B}/contratos/${x.id}/cancelar`, quando: x => ['MINUTA', 'EM_REVISAO', 'EM_APROVACAO', 'APROVADO', 'EM_ASSINATURA'].includes(x.estado), campos: motivo, perigo: true },
  ]
  return <FichaDominio titulo="Cadastro e minuta de contratos" base={`${B}/contratos`} refs={refs} abas={ABAS_CONTRATO} novo={novoContrato}
    editavel={x => x.estado === 'MINUTA'} acoes={acoes} colunas={colunasContrato}
    filtros={[{ k: 'estado', r: 'Situação', t: 'lista', op: ESTADOS }, { k: 'q', r: 'Busca' }]}
    detalhe={(c, recarregar, setErro) => <DetalheContrato c={c} recarregar={recarregar} setErro={setErro} />} />
}

// ---- Aprovação e assinatura (ERP-0305) -----------------------------------------------------------------

export function AprovacaoAssinatura() {
  const refs = useRefs(REFS)
  const acoes: Acao[] = [
    { r: 'Parecer jurídico', url: x => `${B}/contratos/${x.id}/parecer-juridico`, quando: x => x.estado === 'EM_REVISAO',
      campos: [{ k: 'favoravel', r: 'Favorável', t: 'check' }, ...parecer], inicial: () => ({ favoravel: true }) },
    { r: 'Decidir área', url: x => `${B}/contratos/${x.id}/aprovacoes`, quando: x => x.estado === 'EM_APROVACAO',
      campos: [{ k: 'area', r: 'Área', t: 'lista', op: AREAS }, { k: 'aprovar', r: 'Aprovar', t: 'check' }, ...parecer], inicial: () => ({ area: 'FINANCEIRO', aprovar: true }) },
    { r: 'Enviar para assinatura', url: x => `${B}/contratos/${x.id}/enviar-assinatura`, quando: x => x.estado === 'APROVADO',
      campos: [{ k: 'fornecedor_assinatura', r: 'Fornecedor de assinatura', t: 'lista', op: ['MANUAL', 'ENVELOPE_ERP', 'EXTERNO'] },
        { k: 'ordem_assinatura', r: 'Ordem de assinatura', t: 'lista', op: ['SEQUENCIAL', 'PARALELO'] },
        { k: 'envelope_id', r: 'Envelope do módulo Documentos (id)', t: 'num' }, { k: 'hash_documento', r: 'SHA-256 da versão final', span: 4 }],
      grade: { k: 'signatarios', r: 'Signatários', novo: { ordem: 1, nome: '', email: '', documento: '', papel: 'PARTE' }, campos: [
        { k: 'ordem', r: 'Ordem', t: 'num' }, { k: 'nome', r: 'Nome' }, { k: 'email', r: 'E-mail' }, { k: 'documento', r: 'Documento' },
        { k: 'papel', r: 'Papel', t: 'lista', op: ['PARTE', 'TESTEMUNHA', 'REPRESENTANTE'] }] },
      inicial: () => ({ fornecedor_assinatura: 'MANUAL', ordem_assinatura: 'SEQUENCIAL', signatarios: [] }) },
    { r: 'Registrar assinatura', url: x => `${B}/contratos/${x.id}/assinaturas`, quando: x => x.estado === 'EM_ASSINATURA' && x.fornecedor_assinatura !== 'ENVELOPE_ERP',
      campos: [{ k: 'signatario_id', r: 'Signatário (id no detalhe)', t: 'num' }, { k: 'hash_conferido', r: 'SHA-256 conferido', span: 3 },
        { k: 'evidencia', r: 'Evidência (IP, protocolo do provedor)', span: 4 }] },
    { r: 'Sincronizar envelope', url: x => `${B}/contratos/${x.id}/sincronizar-envelope`, quando: x => x.estado === 'EM_ASSINATURA' && x.fornecedor_assinatura === 'ENVELOPE_ERP' },
  ]
  return <FichaDominio titulo="Aprovação e assinatura" base={`${B}/contratos`} refs={refs} acoes={acoes}
    colunas={[...colunasContrato, { r: 'Fornecedor assinatura', v: x => x.fornecedor_assinatura }, { r: 'Assinado em', v: x => fmt.data(x.data_assinatura) }]}
    filtros={[{ k: 'estado', r: 'Situação', t: 'lista', op: ['EM_REVISAO', 'EM_APROVACAO', 'APROVADO', 'EM_ASSINATURA', 'VIGENTE'] }]}
    detalhe={c => <>
      <p>Áreas aprovadoras: {c.areas_aprovadoras} · versão final {c.versao_final ?? '—'} · SHA-256 <code>{c.hash_documento ?? '—'}</code></p>
      <h3>Áreas</h3><Tabela cab={['Versão', 'Área', 'Decisão', 'Usuário', 'Parecer']} linhas={c.aprovacoes.map((a: any) => [a.versao, a.area, <Situacao s={a.decisao} />, a.usuario ?? '—', a.parecer ?? ''])} />
      <h3>Signatários</h3><Tabela cab={['Id', 'Ordem', 'Nome', 'E-mail', 'Assinou', 'Evidência']} linhas={c.signatarios.map((s: any) => [s.id, s.ordem, s.nome, s.email, s.assinou ? 'Sim' : 'Não', s.evidencia ?? ''])} />
    </>} />
}

// ---- Cláusulas e obrigações (ERP-0304) ----------------------------------------------------------------

export function ClausulasObrigacoes() {
  const refs = useRefs(REFS)
  const [aba, setAba] = useState<'obrigacoes' | 'biblioteca'>('obrigacoes')
  return <>
    <div className="abas"><button className={aba === 'obrigacoes' ? 'ativa' : ''} onClick={() => setAba('obrigacoes')}>Obrigações</button>
      <button className={aba === 'biblioteca' ? 'ativa' : ''} onClick={() => setAba('biblioteca')}>Biblioteca de cláusulas</button></div>
    {aba === 'obrigacoes' ? <FichaDominio titulo="Cláusulas e obrigações" base={`${B}/obrigacoes`} refs={refs}
      novo={() => ({ parte: 'CONTRATADO', recorrencia: 'UNICA', multa_por_descumprimento: 0, prazo: hoje(), entregas: [] })}
      editavel={x => x.estado === 'PENDENTE'}
      abas={[{ t: 'Identificação e operação', campos: [contratoRef, { k: 'clausula', r: 'Cláusula' },
        { k: 'parte', r: 'Parte obrigada', t: 'lista', op: ['CONTRATANTE', 'CONTRATADO'] }, { k: 'obrigacao', r: 'Obrigação', t: 'area' },
        { k: 'responsavel_id', r: 'Responsável cumprimento', t: 'ref', ref: 'usuarios' }, { k: 'prazo', r: 'Prazo', t: 'data' },
        { k: 'recorrencia', r: 'Recorrência', t: 'lista', op: ['UNICA', 'MENSAL', 'TRIMESTRAL', 'ANUAL'] }, { k: 'evidencia_prevista', r: 'Evidência prevista', span: 2 }] },
        { t: 'Valores e cálculos', campos: [{ k: 'multa_por_descumprimento', r: 'Multa por descumprimento', t: 'moeda' }] },
        { t: 'Entregas', grade: { k: 'entregas', r: 'Entregas', novo: { entregavel: '', prazo: hoje(), condicao_aceite: '' }, campos: [
          { k: 'entregavel', r: 'Entregável' }, { k: 'prazo', r: 'Prazo', t: 'data' }, { k: 'condicao_aceite', r: 'Condição de aceite' }] } }]}
      acoes={[{ r: 'Cumprir', url: x => `${B}/obrigacoes/${x.id}/cumprir`, quando: x => x.estado === 'PENDENTE',
        campos: [{ k: 'evidencia', r: 'Evidência', span: 3 }, { k: 'data', r: 'Data', t: 'data' }], inicial: () => ({ data: hoje() }) },
        { r: 'Descumprida', url: x => `${B}/obrigacoes/${x.id}/descumprir`, quando: x => x.estado === 'PENDENTE', perigo: true,
          campos: [...motivo, { k: 'aplicar_multa', r: 'Aplicar a multa (gera título)', t: 'check' }] }]}
      filtros={[filtroContrato, { k: 'estado', r: 'Situação', t: 'lista', op: ['PENDENTE', 'CUMPRIDA', 'DESCUMPRIDA', 'DISPENSADA'] },
        { k: 'vencendo_dias', r: 'Vencendo em (dias)', t: 'num' }]}
      colunas={[colContrato, { r: 'Cláusula', v: x => x.clausula }, { r: 'Obrigação', v: x => x.obrigacao }, { r: 'Parte', v: x => x.parte },
        { r: 'Responsável', v: x => x.responsavel }, { r: 'Prazo', v: x => <span className={x.vencida ? 'erro' : ''}>{dataBR(x.prazo)}</span> },
        { r: 'Multa', v: x => brl(x.multa_por_descumprimento), num: true }, { r: 'Situação', v: x => <Situacao s={x.estado} /> }]}
      detalhe={(o, recarregar, setErro) => <>
        <p>{o.obrigacao} · evidência prevista: {o.evidencia_prevista ?? '—'} · evidência: {o.evidencia ?? '—'}</p>
        <Tabela cab={['Entregável', 'Prazo', 'Condição de aceite', 'Aceite']} linhas={o.entregas.map((e: any) => [e.entregavel, dataBR(e.prazo), e.condicao_aceite,
          e.aceita ? dataBR(e.aceita_em) : <button className="pequeno" onClick={() => api(`${B}/obrigacoes/${o.id}/entregas/${e.id}/aceitar`, { body: {} }).then(recarregar).catch(x => setErro(x.message))}>Aceitar</button>])} />
      </>} />
      : <FichaDominio titulo="Biblioteca de cláusulas" base={`${B}/clausulas-modelo`} refs={refs} semDetalhe
        novo={() => ({ categoria: 'GERAL', obrigatoria: false, ativo: true })}
        abas={[{ t: 'Identificação e operação', campos: [{ k: 'codigo', r: 'Código' }, { k: 'titulo', r: 'Título', span: 2 },
          { k: 'categoria', r: 'Categoria', t: 'lista', op: ['GERAL', 'PAGAMENTO', 'RESCISAO', 'LGPD', 'FORO', 'CONFIDENCIALIDADE', 'GARANTIA'] },
          { k: 'tipos_contrato', r: `Tipos de contrato (CSV; vazio = todos)`, span: 2 }, { k: 'obrigatoria', r: 'Obrigatória nos tipos', t: 'check' },
          { k: 'ativo', r: 'Ativa', t: 'check' }, { k: 'texto', r: 'Texto', t: 'area' }] }]}
        colunas={[{ r: 'Código', v: x => x.codigo }, { r: 'Título', v: x => x.titulo }, { r: 'Categoria', v: x => x.categoria },
          { r: 'Obrigatória', v: x => (x.obrigatoria ? 'Sim' : 'Não') }, { r: 'Ativa', v: x => (x.ativo ? 'Sim' : 'Não') }]} />}
  </>
}

// ---- Aditivos (ERP-0306) ---------------------------------------------------------------------------------

export function Aditivos() {
  const refs = useRefs(REFS)
  return <FichaDominio titulo="Aditivos" base={`${B}/aditivos`} refs={refs} novo={() => ({ tipo_aditivo: 'PRAZO', autorizacao_excepcional: false })}
    editavel={x => x.estado === 'RASCUNHO'}
    abas={[{ t: 'Identificação e operação', campos: [{ ...contratoRef, k: 'contrato_id', r: 'Contrato de origem' },
      { k: 'tipo_aditivo', r: 'Tipo aditivo', t: 'lista', op: ['PRAZO', 'VALOR', 'ESCOPO', 'CLAUSULA', 'MISTO'] }, { k: 'novo_prazo', r: 'Novo prazo', t: 'data' },
      { k: 'alteracao_clausula', r: 'Alteração de cláusula / escopo', t: 'area' }, { k: 'justificativa', r: 'Justificativa', t: 'area' },
      { k: 'autorizacao_excepcional', r: 'Autorização excepcional (acima de 25%)', t: 'check' }] },
      { t: 'Valores e cálculos', campos: [{ k: 'novo_valor', r: 'Novo valor do contrato', t: 'moeda' }] }]}
    acoes={[{ r: 'Aprovar', url: x => `${B}/aditivos/${x.id}/aprovar`, quando: x => x.estado === 'RASCUNHO', campos: parecer },
      { r: 'Cancelar', url: x => `${B}/aditivos/${x.id}/cancelar`, quando: x => x.estado === 'RASCUNHO', campos: motivo, perigo: true }]}
    filtros={[filtroContrato, { k: 'estado', r: 'Situação', t: 'lista', op: ['RASCUNHO', 'APROVADO', 'CANCELADO'] }]}
    colunas={[colContrato, { r: 'Nº', v: x => x.numero }, { r: 'Tipo', v: x => x.tipo_aditivo }, { r: 'Novo prazo', v: x => fmt.data(x.novo_prazo) },
      { r: 'Novo valor', v: x => fmt.moeda(x.novo_valor), num: true }, { r: 'Versão resultante', v: x => x.versao_resultante ?? '—' }, { r: 'Situação', v: x => <Situacao s={x.estado} /> }]}
    detalhe={a => <><p>{a.justificativa}</p><h3>Alterações</h3>
      <Tabela cab={['Campo', 'Anterior', 'Novo', 'Vigência']} linhas={a.alteracoes.map((x: any) => [x.campo, x.anterior ?? '—', x.novo, dataBR(x.data_vigencia)])} /></>} />
}

// ---- Reajuste e indexadores (ERP-0307) ---------------------------------------------------------------------

export function Reajustes() {
  const refs = useRefs(REFS)
  return <FichaDominio titulo="Reajuste e indexadores" base={`${B}/reajustes`} refs={refs} novo={() => ({ data_referencia: hoje() })}
    editavel={x => x.estado === 'CALCULADO'}
    abas={[{ t: 'Identificação e operação', campos: [contratoRef, { k: 'data_referencia', r: 'Data de referência', t: 'data' },
      { k: 'autorizacao', r: 'Autorização', span: 4 }] }]}
    acoes={[{ r: 'Aplicar', url: x => `${B}/reajustes/${x.id}/aplicar`, quando: x => x.estado === 'CALCULADO',
      campos: [{ k: 'autorizacao', r: 'Autorização', span: 4 }], inicial: x => ({ autorizacao: x.autorizacao ?? '' }) },
      { r: 'Cancelar', url: x => `${B}/reajustes/${x.id}/cancelar`, quando: x => x.estado === 'CALCULADO', perigo: true, confirma: 'Cancelar o cálculo?' }]}
    filtros={[filtroContrato, { k: 'estado', r: 'Situação', t: 'lista', op: ['CALCULADO', 'APLICADO', 'CANCELADO'] }]}
    colunas={[colContrato, { r: 'Índice', v: x => x.indice }, { r: 'Data-base', v: x => dataBR(x.data_base) }, { r: 'Periodicidade', v: x => `${x.periodicidade} meses` },
      { r: 'Período', v: x => `${x.competencia_inicio} a ${x.competencia_fim}` }, { r: 'Índice realizado', v: x => fmt.pct(x.indice_realizado), num: true },
      { r: 'Valor anterior', v: x => brl(x.valor_anterior), num: true }, { r: 'Valor novo', v: x => brl(x.valor_novo), num: true }, { r: 'Situação', v: x => <Situacao s={x.estado} /> }]}
    detalhe={r => <><h3>Itens reajustados</h3>
      <Tabela cab={['Item', 'Valor base', 'Índice', 'Novo valor']} linhas={r.itens.map((i: any) => [i.item, brl(i.valor_base), fmt.pct(i.indice), brl(i.novo_valor)])} /></>} />
}

// ---- Medições contratuais (ERP-0308) ------------------------------------------------------------------------

export function MedicoesContratuais() {
  const refs = useRefs(REFS)
  const comp = hoje().slice(0, 7)
  return <FichaDominio titulo="Medições contratuais" base={`${B}/medicoes`} refs={refs}
    novo={() => ({ competencia: comp, desconto_penalidade: 0, retencao: 0, itens: [] })} editavel={x => x.estado === 'RASCUNHO'}
    abas={[{ t: 'Identificação e operação', campos: [contratoRef, { k: 'entregavel', r: 'Entregável', span: 2 }] },
      { t: 'Valores e cálculos', campos: [{ k: 'desconto_penalidade', r: 'Desconto / penalidade', t: 'moeda' }] },
      { t: 'Fiscal e tributário', campos: [{ k: 'retencao', r: 'Retenções (ISS/INSS/caução)', t: 'moeda' }, { k: 'nota_fiscal', r: 'Nota fiscal' }] },
      { t: 'Contábil e rateios', campos: [{ k: 'competencia', r: 'Competência (AAAA-MM)' }, { k: 'vencimento', r: 'Vencimento do título', t: 'data' }] },
      { t: 'Itens medidos', grade: { k: 'itens', r: 'Itens medidos', novo: { servico: '', quantidade: 1, preco: 0 }, campos: [
        { k: 'servico', r: 'Serviço' }, { k: 'quantidade', r: 'Quantidade', t: 'num' }, { k: 'preco', r: 'Preço', t: 'moeda' }] } }]}
    acoes={[{ r: 'Aceite do gestor', url: x => `${B}/medicoes/${x.id}/aprovar`, quando: x => x.estado === 'RASCUNHO', confirma: 'Registrar o aceite da medição?' },
      { r: 'Faturar', url: x => `${B}/medicoes/${x.id}/faturar`, quando: x => x.estado === 'APROVADA', confirma: 'Gerar o título no Financeiro?' },
      { r: 'Cancelar', url: x => `${B}/medicoes/${x.id}/cancelar`, quando: x => ['RASCUNHO', 'APROVADA'].includes(x.estado), perigo: true, confirma: 'Cancelar a medição?' }]}
    filtros={[filtroContrato, { k: 'estado', r: 'Situação', t: 'lista', op: ['RASCUNHO', 'APROVADA', 'FATURADA', 'CANCELADA'] }]}
    colunas={[colContrato, { r: 'Nº', v: x => x.numero }, { r: 'Competência', v: x => x.competencia }, { r: 'Entregável', v: x => x.entregavel },
      { r: 'Medido', v: x => brl(x.valor_medido), num: true }, { r: 'Líquido', v: x => brl(x.valor_liquido), num: true }, { r: 'Situação', v: x => <Situacao s={x.estado} /> }]}
    detalhe={m => <Tabela cab={['Serviço', 'Quantidade', 'Preço', 'Valor']} linhas={m.itens.map((i: any) => [i.servico, i.quantidade, brl(i.preco), brl(i.valor)])} />} />
}

// ---- Renovações e vencimentos (ERP-0309) -------------------------------------------------------------------

export function RenovacoesVencimentos() {
  const refs = useRefs(REFS)
  const [alertas, setAlertas] = useState<any[]>([])
  const [msg, setMsg] = useState('')
  const carregarAlertas = () => api<any[]>(`${B}/alertas`).then(setAlertas).catch(e => setMsg(e.message))
  useEffect(() => { carregarAlertas() }, [])
  const verificar = () => api(`${B}/verificar-vencimentos`, { body: {} }).then((r: any) => {
    setMsg(`${r.renovacoes_abertas} renovação(ões) aberta(s), ${r.renovados_automaticamente} renovado(s) automaticamente, ${r.alertas_gerados} alerta(s).`); carregarAlertas()
  }).catch(e => setMsg(e.message))
  const tratar = (a: any, acao: string) => api(`${B}/alertas/${a.id}/${acao}`, { body: {} }).then(carregarAlertas).catch(e => setMsg(e.message))
  return <FichaDominio titulo="Renovações e vencimentos" base={`${B}/renovacoes`} refs={refs} novo={() => ({})} editavel={x => x.estado === 'ABERTA'}
    abas={[{ t: 'Identificação e operação', campos: [contratoRef, { k: 'negociacao', r: 'Negociação', t: 'area' }] }]}
    acoes={[{ r: 'Decidir', url: x => `${B}/renovacoes/${x.id}/decidir`, quando: x => x.estado === 'ABERTA',
      campos: [{ k: 'decisao', r: 'Decisão renovação', t: 'lista', op: ['RENOVAR', 'NAO_RENOVAR', 'RENEGOCIAR'] }, { k: 'nova_vigencia', r: 'Nova vigência', t: 'data' },
        { k: 'negociacao', r: 'Negociação', t: 'area' }], inicial: x => ({ decisao: 'RENOVAR', negociacao: x.negociacao ?? '' }) }]}
    filtros={[{ k: 'estado', r: 'Situação', t: 'lista', op: ['ABERTA', 'APLICADA', 'ENCERRADA'] }]}
    colunas={[colContrato, { r: 'Fim atual', v: x => dataBR(x.fim_atual) }, { r: 'Prazo de aviso', v: x => dataBR(x.prazo_aviso) },
      { r: 'Automática', v: x => (x.renovacao_automatica ? 'Sim' : 'Não') }, { r: 'Decisão', v: x => x.decisao }, { r: 'Nova vigência', v: x => fmt.data(x.nova_vigencia) },
      { r: 'Situação', v: x => <Situacao s={x.estado} /> }]}
    topo={<>
      <div className="botoes" style={{ justifyContent: 'flex-start' }}><button onClick={verificar}>Verificar vencimentos agora</button></div>
      {msg && <div className="aviso">{msg}</div>}
      <h3>Alertas abertos</h3>
      <Tabela cab={['Prazo', 'Tipo', 'Contrato', 'Destinatário', 'Descrição', 'Estado', '']} linhas={alertas.map(a => [dataBR(a.prazo), a.tipo, a.contrato ?? '—', a.destinatario ?? '—', a.descricao, a.estado,
        <>{a.estado === 'ABERTO' && <button className="pequeno" onClick={() => tratar(a, 'ciente')}>Ciente</button>}<button className="pequeno" onClick={() => tratar(a, 'resolver')}>Resolver</button></>])} />
      <h3>Renovações</h3>
    </>}
    detalhe={r => <><p>{r.negociacao ?? 'Sem registro de negociação.'}</p>
      <Tabela cab={['Prazo', 'Tipo', 'Estado', 'Descrição']} linhas={r.alertas.map((a: any) => [dataBR(a.prazo), a.tipo, a.estado, a.descricao])} /></>} />
}

// ---- Garantias e seguros (ERP-0310) ---------------------------------------------------------------------------

export function GarantiasSeguros() {
  const refs = useRefs(REFS)
  return <FichaDominio titulo="Garantias e seguros" base={`${B}/garantias`} refs={refs} editavel={x => x.estado === 'ATIVA'}
    novo={() => ({ tipo_garantia: 'SEGURO_GARANTIA', sentido: 'RECEBIDA', data_inicio: hoje(), coberturas: [] })}
    abas={[{ t: 'Identificação e operação', campos: [contratoRef,
      { k: 'tipo_garantia', r: 'Tipo garantia', t: 'lista', op: ['CAUCAO', 'SEGURO_GARANTIA', 'FIANCA_BANCARIA', 'TITULO_PUBLICO', 'SEGURO_RC', 'SEGURO_RISCO'] },
      { k: 'sentido', r: 'Sentido', t: 'lista', op: ['RECEBIDA', 'PRESTADA'] }, { k: 'numero_apolice', r: 'Apólice / carta' },
      { k: 'data_inicio', r: 'Data início', t: 'data' }, { k: 'vencimento', r: 'Vencimento', t: 'data' }, { k: 'arquivo_garantia', r: 'Arquivo garantia', span: 2 }] },
      { t: 'Valores e cálculos', campos: [{ k: 'valor_garantia', r: 'Valor garantia', t: 'moeda' }] },
      { t: 'Fiscal e tributário', campos: [{ k: 'emissor', r: 'Emissor (seguradora / banco)', span: 2 }] },
      { t: 'Coberturas', grade: { k: 'coberturas', r: 'Coberturas', novo: { risco: '', limite: 0, vigencia: hoje() }, campos: [
        { k: 'risco', r: 'Risco' }, { k: 'limite', r: 'Limite', t: 'moeda' }, { k: 'vigencia', r: 'Vigência', t: 'data' }] } }]}
    acoes={[{ r: 'Liberar / substituir', url: x => `${B}/garantias/${x.id}/liberar`, quando: x => x.estado === 'ATIVA', campos: motivo },
      { r: 'Executar', url: x => `${B}/garantias/${x.id}/executar`, quando: x => x.estado === 'ATIVA' && x.sentido === 'RECEBIDA', perigo: true,
        campos: [{ k: 'valor', r: 'Valor executado', t: 'moeda' }, ...motivo] }]}
    filtros={[filtroContrato, { k: 'estado', r: 'Situação', t: 'lista', op: ['ATIVA', 'LIBERADA', 'EXECUTADA', 'SUBSTITUIDA'] }]}
    colunas={[colContrato, { r: 'Tipo', v: x => x.tipo_garantia }, { r: 'Emissor', v: x => x.emissor }, { r: 'Vencimento', v: x => dataBR(x.vencimento) },
      { r: 'Valor', v: x => brl(x.valor_garantia), num: true }, { r: '% do contrato', v: x => fmt.pct(x.percentual_contrato), num: true },
      { r: 'Validade', v: x => <Situacao s={x.situacao_validade} /> }]}
    detalhe={g => <Tabela cab={['Risco', 'Limite', 'Vigência']} linhas={g.coberturas.map((c: any) => [c.risco, brl(c.limite), dataBR(c.vigencia)])} />} />
}

// ---- Rescisão contratual (ERP-0311) ----------------------------------------------------------------------------

export function RescisaoContratual() {
  const refs = useRefs(REFS)
  return <FichaDominio titulo="Rescisão contratual" base={`${B}/rescisoes`} refs={refs} editavel={x => x.estado === 'RASCUNHO'}
    novo={() => ({ data_efetiva: hoje(), motivo_rescisao: 'AMIGAVEL', iniciativa: 'EMPRESA' })}
    abas={[{ t: 'Identificação e operação', campos: [contratoRef, { k: 'data_efetiva', r: 'Data efetiva', t: 'data' },
      { k: 'iniciativa', r: 'Iniciativa', t: 'lista', op: ['EMPRESA', 'CONTRAPARTE', 'COMUM'] }, { k: 'descricao', r: 'Descrição', t: 'area' }] },
      { t: 'Arquivos e evidências', campos: [{ k: 'documento_rescisao', r: 'Documento rescisão (termo/notificação)', span: 4 }] },
      { t: 'Processo e aprovação', campos: [{ k: 'motivo_rescisao', r: 'Motivo rescisão', t: 'lista', op: ['AMIGAVEL', 'INADIMPLEMENTO_CONTRAPARTE', 'INADIMPLEMENTO_PROPRIO', 'UNILATERAL', 'FORCA_MAIOR'] }] }]}
    acoes={[{ r: 'Aprovação jurídica', url: x => `${B}/rescisoes/${x.id}/aprovar`, quando: x => x.estado === 'RASCUNHO', campos: parecer },
      { r: 'Efetivar', url: x => `${B}/rescisoes/${x.id}/efetivar`, quando: x => x.estado === 'APROVADA', perigo: true, confirma: 'Efetivar a rescisão? Parcelas previstas serão canceladas e a multa vira título.' },
      { r: 'Cancelar', url: x => `${B}/rescisoes/${x.id}/cancelar`, quando: x => ['RASCUNHO', 'APROVADA'].includes(x.estado), confirma: 'Cancelar a rescisão?' }]}
    filtros={[{ k: 'estado', r: 'Situação', t: 'lista', op: ['RASCUNHO', 'APROVADA', 'EFETIVADA', 'CANCELADA'] }]}
    colunas={[colContrato, { r: 'Data efetiva', v: x => dataBR(x.data_efetiva) }, { r: 'Motivo', v: x => x.motivo_rescisao },
      { r: 'Base da multa', v: x => brl(x.base_multa), num: true }, { r: 'Multas', v: x => brl(x.multas), num: true }, { r: 'Devedor', v: x => x.devedor_multa ?? '—' },
      { r: 'Pendências financeiras', v: x => brl(x.pendencias_financeiras), num: true }, { r: 'Situação', v: x => <Situacao s={x.estado} /> }]}
    detalhe={r => <><p>Multa: {fmt.pct(r.percentual_multa)} sobre {brl(r.base_multa)} = {brl(r.multas)} · devoluções: {r.devolucoes ?? '—'} · aprovação jurídica: {r.aprovacao_juridica ?? '—'}</p>
      <h3>Pendências</h3><Tabela cab={['Obrigação', 'Valor', 'Responsável', 'Prazo']} linhas={r.pendencias.map((p: any) => [p.obrigacao, brl(p.valor), p.responsavel, dataBR(p.prazo)])} /></>} />
}

// ---- Processos judiciais -----------------------------------------------------------------------------------------

export function ProcessosJudiciais() {
  const refs = useRefs(REFS)
  const acoes: Acao[] = [
    { r: 'Andamento', url: x => `${B}/processos/${x.id}/andamentos`, quando: x => x.estado !== 'ENCERRADO',
      campos: [{ k: 'tipo', r: 'Tipo', t: 'lista', op: ['ANDAMENTO', 'SENTENCA', 'RECURSO', 'ACORDO'] }, { k: 'data', r: 'Data', t: 'data' }, { k: 'descricao', r: 'Descrição', t: 'area' }],
      inicial: () => ({ tipo: 'ANDAMENTO', data: hoje() }) },
    { r: 'Instância', url: x => `${B}/processos/${x.id}/instancia`, quando: x => x.estado === 'ATIVO',
      campos: [{ k: 'instancia', r: 'Instância', t: 'lista', op: ['PRIMEIRA', 'SEGUNDA', 'SUPERIOR', 'STF'] }, { k: 'fase', r: 'Fase', t: 'lista', op: ['CONHECIMENTO', 'RECURSAL', 'EXECUCAO', 'ACORDO'] },
        { k: 'descricao', r: 'Descrição', t: 'area' }] },
    { r: 'Prazo', url: x => `${B}/processos/${x.id}/prazos`, quando: x => x.estado === 'ATIVO',
      campos: [{ k: 'descricao', r: 'Descrição', span: 2 }, { k: 'data_intimacao', r: 'Intimação', t: 'data' }, { k: 'dias', r: 'Dias', t: 'num' },
        { k: 'contagem', r: 'Contagem', t: 'lista', op: ['UTEIS', 'CORRIDOS'] }, { k: 'em_dobro', r: 'Em dobro (art. 229)', t: 'check' },
        { k: 'responsavel_id', r: 'Responsável', t: 'ref', ref: 'usuarios' }], inicial: () => ({ data_intimacao: hoje(), dias: 15, contagem: 'UTEIS' }) },
    { r: 'Audiência', url: x => `${B}/processos/${x.id}/audiencias`, quando: x => x.estado === 'ATIVO',
      campos: [{ k: 'data_hora', r: 'Data e hora', t: 'datahora' }, { k: 'tipo', r: 'Tipo', t: 'lista', op: ['CONCILIACAO', 'INSTRUCAO', 'JULGAMENTO', 'UNA', 'MEDIACAO'] },
        { k: 'local', r: 'Local / link', span: 2 }, { k: 'responsavel', r: 'Responsável' }, { k: 'preposto', r: 'Preposto' }], inicial: () => ({ tipo: 'CONCILIACAO' }) },
    { r: 'Reavaliar risco', url: x => `${B}/processos/${x.id}/reavaliar`, quando: x => x.estado !== 'ENCERRADO',
      campos: [{ k: 'probabilidade', r: 'Probabilidade de perda', t: 'lista', op: ['PROVAVEL', 'POSSIVEL', 'REMOTA'] }, { k: 'valor_estimado', r: 'Estimativa de perda', t: 'moeda' },
        { k: 'data', r: 'Data', t: 'data' }, { k: 'justificativa', r: 'Justificativa', t: 'area' }],
      inicial: x => ({ probabilidade: x.probabilidade_perda, valor_estimado: x.valor_estimado_perda, data: hoje() }) },
    { r: 'Encerrar', url: x => `${B}/processos/${x.id}/encerrar`, quando: x => x.estado !== 'ENCERRADO', perigo: true,
      campos: [{ k: 'resultado', r: 'Resultado', t: 'lista', op: ['PROCEDENTE', 'IMPROCEDENTE', 'PARCIAL', 'ACORDO', 'EXTINTO'] }, { k: 'data', r: 'Data', t: 'data' },
        { k: 'descricao', r: 'Descrição', t: 'area' }], inicial: () => ({ data: hoje() }) },
  ]
  const detalhe = (p: any, recarregar: () => void, setErro: (m: string) => void) => {
    const cumprir = async (pr: any) => { const protocolo = await pedirTexto('Protocolo da petição'); if (protocolo) api(`${B}/processos/${p.id}/prazos/${pr.id}/cumprir`, { body: { protocolo, data: hoje() } }).then(recarregar).catch(e => setErro(e.message)) }
    const audiencia = async (a: any, estado: string) => {
      const texto = (await pedirTexto(estado === 'REDESIGNADA' ? 'Nova data e hora (AAAA-MM-DDTHH:MM)' : 'Resultado / motivo')) ?? ''
      if (!texto) return
      api(`${B}/processos/${p.id}/audiencias/${a.id}`, { method: 'PUT', body: estado === 'REDESIGNADA' ? { estado, nova_data_hora: texto } : { estado, resultado: texto } }).then(recarregar).catch(e => setErro(e.message))
    }
    return <>
      <p>{p.objeto} · {p.tribunal ?? ''} {p.vara_comarca ?? ''} · advogado {p.advogado ?? '—'} · provisão {brl(p.valor_provisionado)} ({p.probabilidade_perda})</p>
      <h3>Partes</h3><Tabela cab={['Polo', 'Nome', 'Documento', 'Advogado']} linhas={p.partes.map((x: any) => [x.polo, x.nome, x.documento ?? '', x.advogado ?? ''])} />
      <h3>Prazos processuais</h3><Tabela cab={['Descrição', 'Intimação', 'Dias', 'Início', 'Vencimento', 'Situação', '']} linhas={p.prazos.map((x: any) => [x.descricao, dataBR(x.data_intimacao),
        `${x.dias} ${x.contagem.toLowerCase()}${x.em_dobro ? ' (dobro)' : ''}`, dataBR(x.inicio_contagem), dataBR(x.vencimento), <Situacao s={x.estado} />,
        x.estado === 'ABERTO' ? <button className="pequeno" onClick={() => cumprir(x)}>Cumprir</button> : x.protocolo])} />
      <h3>Audiências</h3><Tabela cab={['Data', 'Tipo', 'Local', 'Preposto', 'Situação', 'Resultado', '']} linhas={p.audiencias.map((a: any) => [`${dataBR(a.data_hora)} ${String(a.data_hora).slice(11, 16)}`,
        a.tipo, a.local ?? '', a.preposto ?? '', <Situacao s={a.estado} />, a.resultado ?? '', a.estado === 'AGENDADA' ? <>
          <button className="pequeno" onClick={() => audiencia(a, 'REALIZADA')}>Realizada</button>
          <button className="pequeno" onClick={() => audiencia(a, 'REDESIGNADA')}>Redesignar</button>
          <button className="pequeno perigo" onClick={() => audiencia(a, 'CANCELADA')}>Cancelar</button></> : null])} />
      <h3>Provisão (CPC 25)</h3><Tabela cab={['Data', 'Probabilidade', 'Estimativa', 'Anterior', 'Nova provisão', 'Lançamento', 'Justificativa']} linhas={p.provisoes.map((x: any) => [dataBR(x.data),
        x.probabilidade, brl(x.valor_estimado), brl(x.valor_anterior), brl(x.valor_novo), x.lancamento_id ?? '—', x.justificativa])} />
      <h3>Andamentos</h3><Tabela cab={['Data', 'Tipo', 'Instância', 'Descrição']} linhas={p.andamentos.map((x: any) => [dataBR(x.data), x.tipo, x.instancia, x.descricao])} />
    </>
  }
  return <FichaDominio titulo="Processos judiciais" base={`${B}/processos`} refs={refs} acoes={acoes} detalhe={detalhe}
    editavel={x => x.estado !== 'ENCERRADO'} novo={() => ({ tipo: 'CIVEL', polo: 'PASSIVO', data_distribuicao: hoje(), valor_causa: 0, partes: [] })}
    abas={[{ t: 'Identificação e operação', campos: [{ k: 'numero_cnj', r: 'Número CNJ (NNNNNNN-DD.AAAA.J.TR.OOOO)', span: 2 },
      { k: 'tipo', r: 'Tipo', t: 'lista', op: ['CIVEL', 'TRABALHISTA', 'TRIBUTARIO', 'CONSUMIDOR', 'ADMINISTRATIVO', 'AMBIENTAL'] },
      { k: 'polo', r: 'Polo da empresa', t: 'lista', op: ['ATIVO', 'PASSIVO'] }, { k: 'objeto', r: 'Objeto', t: 'area' }, { k: 'tribunal', r: 'Tribunal' },
      { k: 'vara_comarca', r: 'Vara / comarca', span: 2 }, { k: 'data_distribuicao', r: 'Distribuição', t: 'data' }, { k: 'contrato_id', r: 'Contrato relacionado', t: 'ref', ref: 'contratos' },
      { k: 'advogado', r: 'Advogado' }, { k: 'escritorio', r: 'Escritório' }, { k: 'responsavel_id', r: 'Responsável interno', t: 'ref', ref: 'usuarios' }] },
      { t: 'Valores e contabilização', campos: [{ k: 'valor_causa', r: 'Valor da causa', t: 'moeda' }, { k: 'conta_despesa_id', r: 'Conta de despesa', t: 'ref', ref: 'contas' },
        { k: 'conta_provisao_id', r: 'Conta de provisão (passivo)', t: 'ref', ref: 'contas' }] },
      { t: 'Partes', grade: { k: 'partes', r: 'Partes', novo: { polo: 'AUTOR', nome: '', documento: '', advogado: '' }, campos: [
        { k: 'polo', r: 'Polo', t: 'lista', op: ['AUTOR', 'REU', 'TERCEIRO'] }, { k: 'nome', r: 'Nome' }, { k: 'documento', r: 'CPF/CNPJ' }, { k: 'advogado', r: 'Advogado' }] } }]}
    filtros={[{ k: 'estado', r: 'Situação', t: 'lista', op: ['ATIVO', 'SUSPENSO', 'ENCERRADO'] }, { k: 'probabilidade', r: 'Risco', t: 'lista', op: ['PROVAVEL', 'POSSIVEL', 'REMOTA'] }, { k: 'q', r: 'Busca' }]}
    colunas={[{ r: 'Número CNJ', v: x => x.numero_cnj }, { r: 'Tipo', v: x => x.tipo }, { r: 'Polo', v: x => x.polo }, { r: 'Instância', v: x => x.instancia },
      { r: 'Valor da causa', v: x => brl(x.valor_causa), num: true }, { r: 'Risco', v: x => x.probabilidade_perda }, { r: 'Provisão', v: x => brl(x.valor_provisionado), num: true },
      { r: 'Próximo prazo', v: x => fmt.data(x.proximo_prazo) }, { r: 'Situação', v: x => <Situacao s={x.estado} /> }]} />
}

// ---- Procurações --------------------------------------------------------------------------------------------------

export function Procuracoes() {
  const refs = useRefs(REFS)
  return <FichaDominio titulo="Procurações" base={`${B}/procuracoes`} refs={refs} semDetalhe editavel={x => x.estado !== 'REVOGADA'}
    novo={() => ({ tipo: 'AD_NEGOTIA', data_emissao: hoje(), substabelecimento: false })}
    abas={[{ t: 'Identificação e operação', campos: [{ k: 'tipo', r: 'Tipo', t: 'lista', op: ['AD_JUDICIA', 'AD_NEGOTIA', 'ESPECIFICA'] },
      { k: 'outorgante', r: 'Outorgante', span: 3 }, { k: 'outorgado_nome', r: 'Outorgado', span: 2 }, { k: 'outorgado_documento', r: 'CPF do outorgado' },
      { k: 'substabelecimento', r: 'Permite substabelecer', t: 'check' }, { k: 'poderes', r: 'Poderes', t: 'area' }, { k: 'data_emissao', r: 'Emissão', t: 'data' },
      { k: 'validade', r: 'Validade', t: 'data' }, { k: 'cartorio', r: 'Cartório', span: 2 }, { k: 'processo_id', r: 'Processo', t: 'ref', ref: 'processos' },
      { k: 'contrato_id', r: 'Contrato', t: 'ref', ref: 'contratos' }, { k: 'arquivo', r: 'Arquivo', span: 2 }] }]}
    acoes={[{ r: 'Revogar', url: x => `${B}/procuracoes/${x.id}/revogar`, quando: x => x.estado !== 'REVOGADA', campos: motivo, perigo: true }]}
    filtros={[{ k: 'estado', r: 'Situação', t: 'lista', op: ['VIGENTE', 'REVOGADA'] }]}
    colunas={[{ r: 'Tipo', v: x => x.tipo }, { r: 'Outorgante', v: x => x.outorgante }, { r: 'Outorgado', v: x => x.outorgado_nome },
      { r: 'Emissão', v: x => dataBR(x.data_emissao) }, { r: 'Validade', v: x => fmt.data(x.validade) }, { r: 'Situação', v: x => <Situacao s={x.situacao} /> }]} />
}

// claude-1 — lane B: administração técnica (ERP-0369 a ERP-0383), ITSM e extensões.
import { useEffect, useState } from 'react'
import { api, baixar, dataBR, num } from '../api'
import Modal from '../components/Modal'
import { Abas, Campo, Def, Status, TabelaSimples, TelaCrud, dataHora, rotulo, useLista } from './seguranca_identidades'
import { confirmar, pedirTexto } from '../components/Dialogo'

const AMB: Campo = { k: 'ambiente', r: 'Ambiente', t: 'select', op: ['PRODUCAO', 'HOMOLOGACAO', 'DESENVOLVIMENTO'] }
const CTX = (extra: Campo[] = []) => ({ titulo: '00 · Contexto', campos: [AMB, ...extra] })
const hoje = () => new Date().toISOString().slice(0, 10)
const mb = (b?: number | null) => (b == null ? '' : `${num(b / 1024 / 1024, 2)} MB`)

// ---- Painel de saúde dos serviços (ERP-0369), ambiente e manutenção --------------------------------------------

function PainelServicos() {
  const [p, setP] = useState<any>(null)
  const [erro, setErro] = useState('')
  const carregar = () => api('/administracao/saude').then(setP).catch(e => setErro(e.message))
  useEffect(() => { carregar() }, [])
  const registrar = async () => { try { await api('/administracao/saude/verificacoes', { method: 'POST' }); carregar() } catch (e: any) { setErro(e.message) } }
  if (!p) return erro ? <div className="erro">{erro}</div> : null
  return <>
    <div className="filtros"><span>Ambiente <b>{p.ambiente}</b> · versão <b>{p.versao_aplicacao}</b> · {dataHora(p.data_execucao)} · <Status s={p.status_operacional} />
      {p.manutencao && <span className="status CANCELADO">Em manutenção</span>}</span><button onClick={carregar}>Atualizar</button><button onClick={registrar}>Registrar verificação</button></div>
    <div className="cards">{[['Taxa de erro (24h)', `${num(p.taxa_erro, 2)}%`], ['Latência p95', `${p.latencia_p95} ms`], ['Fila pendente', p.fila_pendente],
      ['Última implantação', p.ultima_implantacao ? `${p.ultima_implantacao_release} em ${dataBR(p.ultima_implantacao)}` : '—']].map(([r, v]) =>
      <div key={r as string} className="card kpi"><div className="rotulo">{r}</div><div className="valor">{v}</div></div>)}</div>
    <h3>Serviços</h3>
    <TabelaSimples linhas={p.servicos} colunas={[['servico', 'Serviço'], ['disponibilidade', 'Disponibilidade', r => <Status s={r.disponibilidade === 'OK' ? 'OK' : r.disponibilidade === 'FORA' ? 'FORA' : r.disponibilidade} />],
      ['latencia_p95', 'Latência p95 (ms)'], ['taxa_erro', 'Taxa de erro (%)'], ['fila_pendente', 'Fila pendente'], ['detalhe', 'Detalhe']]} />
    <h3>Alertas</h3>
    <TabelaSimples linhas={p.alertas} vazio="Nenhum alerta." colunas={[['severidade', 'Severidade', r => <Status s={r.severidade === 'CRITICA' ? 'CRITICA' : r.severidade} />], ['servico', 'Serviço'],
      ['descricao', 'Descrição'], ['valor', 'Valor'], ['limite', 'Limite']]} />
    <h3>08 · Instâncias</h3>
    <TabelaSimples linhas={p.instancias} colunas={[['no', 'Nó'], ['pid', 'PID'], ['versao', 'Versão'], ['saude', 'Saúde', r => <Status s={r.saude} />], ['no_ar_desde', 'No ar desde', r => dataHora(r.no_ar_desde)]]} />
  </>
}

const DEF_LIMITES: Def = {
  titulo: 'Limites de alerta', base: '/administracao/saude/limites', semConsulta: true,
  colunas: [['servico', 'Serviço'], ['metrica', 'Métrica'], ['limite', 'Limite'], ['severidade', 'Severidade'], ['padrao', 'Padrão do sistema'], ['ativo', 'Ativo']],
  novo: () => ({ servico: 'api', metrica: 'latencia_p95', limite: 2000, severidade: 'ALTA', ativo: true }),
  editavel: r => !r.padrao,
  secoes: [{ titulo: 'Limite', campos: [{ k: 'servico', r: 'Serviço', t: 'select', op: ['api', 'filas', 'agendador', 'backup', 'banco'], req: true },
    { k: 'metrica', r: 'Métrica', t: 'select', op: ['taxa_erro', 'latencia_p95', 'fila_pendente', 'rotina_falha', 'backup_atraso_horas', 'tamanho_banco_mb'], req: true },
    { k: 'limite', r: 'Limite', t: 'number', req: true }, { k: 'severidade', r: 'Severidade', t: 'select', op: ['MEDIA', 'ALTA', 'CRITICA'] },
    { k: 'responsavel_tecnico', r: 'Responsável técnico', span: 2 }, { k: 'ativo', r: 'Ativo', t: 'check' }]}],
}

function Verificacoes() {
  const { lista, erro } = useLista('/administracao/saude/verificacoes')
  return <>{erro && <div className="erro">{erro}</div>}<TabelaSimples linhas={lista} colunas={[['data_execucao', 'Data', r => dataHora(r.data_execucao)],
    ['status_operacional', 'Situação', r => <Status s={r.status_operacional} />], ['alertas', 'Alertas']]} /></>
}

function Ambiente() {
  const [a, setA] = useState<any>(null)
  useEffect(() => { api('/administracao/ambiente').then(setA).catch(() => setA(null)) }, [])
  if (!a) return null
  const linhas = Object.entries(a).filter(([k]) => k !== 'pacotes').map(([k, v]) => ({ k: rotulo(k), v: Array.isArray(v) ? v.join(', ') : String(v ?? '') }))
  return <><TabelaSimples linhas={linhas} colunas={[['k', 'Item'], ['v', 'Valor']]} /><h3>Pacotes</h3>
    <TabelaSimples linhas={Object.entries(a.pacotes).map(([k, v]) => ({ k, v }))} colunas={[['k', 'Pacote'], ['v', 'Versão']]} /></>
}

function Manutencao() {
  const [m, setM] = useState<any>(null)
  const [erro, setErro] = useState('')
  const [msg, setMsg] = useState('')
  useEffect(() => { api('/administracao/manutencao').then(setM).catch(e => setErro(e.message)) }, [])
  const salvar = async (ativo: boolean) => {
    setErro(''); setMsg('')
    if (ativo && !(await confirmar('Ligar o modo de manutenção? Somente administradores continuarão operando.'))) return
    try { const r = await api('/administracao/manutencao', { method: 'PUT', body: { ...m, ativo, fim_previsto: m.fim_previsto || null } }); setM(r); setMsg(ativo ? 'Modo de manutenção ligado.' : 'Sistema liberado.') } catch (e: any) { setErro(e.message) }
  }
  if (!m) return erro ? <div className="erro">{erro}</div> : null
  return <div className="card form" style={{ maxWidth: 680 }}>
    {erro && <div className="erro span4">{erro}</div>}{msg && <div className="ok span4">{msg}</div>}
    <p className="span4">Situação: <Status s={m.ativo ? 'CRITICO' : 'OK'} /> {m.ativo ? `desde ${dataHora(m.inicio)}` : 'sistema liberado'}</p>
    <label className="span4">Mensagem aos usuários<input value={m.mensagem ?? ''} onChange={e => setM({ ...m, mensagem: e.target.value })} /></label>
    <label className="span2">Motivo<input value={m.motivo ?? ''} onChange={e => setM({ ...m, motivo: e.target.value })} /></label>
    <label className="span2">Fim previsto<input type="datetime-local" value={m.fim_previsto ? String(m.fim_previsto).slice(0, 16) : ''} onChange={e => setM({ ...m, fim_previsto: e.target.value })} /></label>
    <div className="span4 botoes">{m.ativo ? <button className="primario" onClick={() => salvar(false)}>Desligar manutenção</button> : <button className="perigo" onClick={() => salvar(true)}>Ligar manutenção</button>}</div>
  </div>
}

export function SaudeServicos() {
  return <><div className="topo"><h1>Painel de saúde dos serviços</h1></div>
    <Abas abas={[['Serviços', <PainelServicos />], ['Limites de alerta', <TelaCrud def={DEF_LIMITES} />], ['Verificações', <Verificacoes />], ['Ambiente', <Ambiente />], ['Modo de manutenção', <Manutencao />]]} /></>
}

// ---- Configurações globais (ERP-0370) e parâmetros por empresa/filial (ERP-0371) ---------------------------------

function VersoesConfig({ c, recarregar, setErro }: { c: any; recarregar: () => void; setErro: (m: string) => void }) {
  const restaurar = async (v: any) => {
    const motivo = await pedirTexto(`Restaurar a versão ${v.numero} (${v.valor_novo ?? 'vazio'})? Motivo:`)
    if (!motivo) return
    try { await api(`/administracao/configuracoes/${c.id}/restaurar`, { body: { versao_id: v.id, motivo } }); recarregar() } catch (e: any) { setErro(e.message) }
  }
  return <><h3>08 · Versões</h3><TabelaSimples linhas={c.versoes ?? []} colunas={[['numero', 'Versão'], ['escopo_ref', 'Escopo'], ['valor_anterior', 'Valor anterior'], ['valor_novo', 'Valor novo'],
    ['autor', 'Autor'], ['data', 'Data', r => dataHora(r.data)], ['motivo', 'Motivo'], ['x', '', r => r.escopo_ref === 'GLOBAL' && <button type="button" className="pequeno" onClick={() => restaurar(r)}>Restaurar</button>]]} /></>
}

const DEF_CONFIG: Def = {
  titulo: 'Configurações globais', base: '/administracao/configuracoes',
  descricao: 'Chaves técnicas lidas pelos módulos (administracao.service.ler_configuracao). Cada mudança de valor gera versão com autor e motivo; a alçada define quem altera.',
  colunas: [['chave', 'Chave'], ['modulo', 'Módulo'], ['tipo', 'Tipo'], ['escopo', 'Escopo'], ['valor_atual', 'Valor atual'], ['valor_padrao', 'Padrão'], ['versao', 'Versão'], ['sobrescritas', 'Valores por empresa/filial']],
  novo: () => ({ chave: '', descricao: '', modulo: 'GERAL', tipo: 'TEXTO', escopo: 'GLOBAL', alcada_alteracao: 'ADMIN', permite_sobrescrever: true, ambiente: 'PRODUCAO' }),
  secoes: [CTX([{ k: 'responsavel_id', r: 'Responsável técnico', t: 'usuario', span: 2 }]),
    { titulo: '01 · Identificação e operação', campos: [{ k: 'chave', r: 'Chave de configuração', req: true, span: 2 }, { k: 'modulo', r: 'Módulo' },
      { k: 'tipo', r: 'Tipo', t: 'select', op: ['TEXTO', 'INTEIRO', 'DECIMAL', 'BOOLEANO', 'LISTA', 'JSON'] }, { k: 'descricao', r: 'Descrição', req: true, span: 4 },
      { k: 'opcoes', r: 'Opções (LISTA)', span: 2 }, { k: 'escopo', r: 'Escopo', t: 'select', op: ['GLOBAL', 'COLIGADA', 'FILIAL'] }, { k: 'vigencia_inicio', r: 'Vigência', t: 'date' },
      { k: 'alcada_alteracao', r: 'Alçada de alteração', t: 'select', op: [['ADMIN', 'Administrador'], ['RESPONSAVEL', 'Responsável técnico']] },
      { k: 'permite_sobrescrever', r: 'Empresa/filial podem sobrescrever', t: 'check', span: 2 }]},
    { titulo: '02 · Valores', campos: [{ k: 'valor_atual', r: 'Valor atual', so: 'novo', span: 2 }, { k: 'valor_atual', r: 'Valor atual (use “Alterar valor”)', ro: true, so: 'edicao', span: 2 },
      { k: 'valor_padrao', r: 'Valor padrão', span: 2 }]}],
  preparar: f => { const { versoes, sobrescritas, responsavel, criado_em, atualizado_em, versao, ...resto } = f; return resto },
  extra: (c, recarregar, setErro) => <VersoesConfig c={c} recarregar={recarregar} setErro={setErro} />,
  acoes: [{ rotulo: 'Alterar valor', caminho: r => `/administracao/configuracoes/${r.id}/valor`, body: async r => ({ valor: await pedirTexto(`Novo valor de ${r.chave}`, r.valor_atual ?? '') }), motivo: 'Motivo da alteração' }],
}
export const ConfiguracoesGlobais = () => <TelaCrud def={DEF_CONFIG} />

export function ParametrosFilial() {
  const [filial, setFilial] = useState('')
  const [dados, setDados] = useState<any>(null)
  const [erro, setErro] = useState('')
  const [sel, setSel] = useState<any>(null)
  const [valores, setValores] = useState<any[]>([])
  const [novo, setNovo] = useState<any>({ valor: '', vigencia_inicio: hoje(), motivo: '', por_filial: true })
  const filiais = useLista('/filiais').lista
  const carregar = () => api(`/administracao/parametros-filial${filial ? `?filial_id=${filial}` : ''}`).then(setDados).catch(e => setErro(e.message))
  useEffect(() => { carregar() }, [filial]) // eslint-disable-line react-hooks/exhaustive-deps
  const abrir = async (p: any) => { setErro(''); setSel(p); setValores(await api(`/administracao/configuracoes/${p.id}/valores`)) }
  const incluir = async () => {
    setErro('')
    try {
      await api(`/administracao/configuracoes/${sel.id}/valores`, { body: { valor: novo.valor, vigencia_inicio: novo.vigencia_inicio, vigencia_fim: novo.vigencia_fim || null, motivo: novo.motivo,
        filial_id: novo.por_filial && filial ? Number(filial) : null } })
      await abrir(sel); carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const encerrar = async (v: any) => { const m = await pedirTexto('Motivo do encerramento'); if (!m) return; try { await api(`/administracao/configuracao-valores/${v.id}/encerrar`, { body: { motivo: m } }); await abrir(sel); carregar() } catch (e: any) { setErro(e.message) } }
  return <>
    <div className="topo"><h1>Empresas e parâmetros por filial</h1></div>
    <p className="muted">Valor efetivo de cada configuração: filial &gt; empresa &gt; grupo &gt; padrão. Parâmetros dos módulos (financeiro, contábil…) ficam na <a href="/config/parametros">Central de parâmetros</a>.</p>
    <div className="filtros"><label>Filial<select value={filial} onChange={e => setFilial(e.target.value)}><option value="">Só a empresa</option>
      {filiais.map(f => <option key={f.id} value={f.id}>{f.codigo} - {f.nome_fantasia ?? f.razao_social}</option>)}</select></label></div>
    {erro && !sel && <div className="erro">{erro}</div>}
    {dados && <TabelaSimples linhas={dados.parametros} colunas={[['codigo', 'Parâmetro'], ['descricao', 'Descrição'], ['escopo', 'Escopo'], ['valor', 'Valor efetivo'],
      ['origem', 'Origem', r => <Status s={r.herdado_do_grupo ? 'ABERTO' : 'ATIVO'} />], ['origem2', 'De', r => rotulo(r.origem)], ['valor_grupo', 'Valor do grupo'],
      ['permite_sobrescrever', 'Permite sobrescrever'], ['x', '', r => r.permite_sobrescrever && <button className="pequeno" onClick={() => abrir(r)}>Valores</button>]]} />}
    {sel && <Modal largo titulo={`Valores de ${sel.codigo}`} onFechar={() => setSel(null)}>
      {erro && <div className="erro">{erro}</div>}
      <TabelaSimples linhas={valores} colunas={[['filial', 'Filial', r => r.filial ?? 'Empresa'], ['valor', 'Valor'], ['vigencia_inicio', 'De', r => dataBR(r.vigencia_inicio)],
        ['vigencia_fim', 'Até', r => dataBR(r.vigencia_fim)], ['motivo', 'Motivo'], ['ativo', 'Ativo'], ['x', '', r => r.ativo && <button className="pequeno perigo" onClick={() => encerrar(r)}>Encerrar</button>]]} />
      <div className="form"><label className="span1">Valor<input value={novo.valor} onChange={e => setNovo({ ...novo, valor: e.target.value })} /></label>
        <label className="span1">Vigência de<input type="date" value={novo.vigencia_inicio} onChange={e => setNovo({ ...novo, vigencia_inicio: e.target.value })} /></label>
        <label className="span1">até<input type="date" value={novo.vigencia_fim ?? ''} onChange={e => setNovo({ ...novo, vigencia_fim: e.target.value })} /></label>
        <label className="span1 check"><input type="checkbox" checked={novo.por_filial} disabled={!filial || sel.escopo !== 'FILIAL'} onChange={e => setNovo({ ...novo, por_filial: e.target.checked })} />Só a filial</label>
        <label className="span4">Motivo<input value={novo.motivo} onChange={e => setNovo({ ...novo, motivo: e.target.value })} /></label></div>
      <div className="botoes"><button onClick={() => setSel(null)}>Fechar</button><button className="primario" onClick={incluir}>Incluir valor</button></div>
    </Modal>}
  </>
}

// ---- Feature flags (ERP-0378) ---------------------------------------------------------------------------------

const DEF_FLAGS: Def = {
  titulo: 'Feature flags', base: '/administracao/feature-flags',
  colunas: [['chave_feature', 'Chave'], ['descricao', 'Descrição'], ['modulos_afetados', 'Módulos'], ['valor_habilitada', 'Habilitada'], ['percentual_rollout', 'Rollout %'], ['status', 'Situação']],
  novo: () => ({ chave_feature: '', descricao: '', modulos_afetados: '', valor_habilitada: false, percentual_rollout: 0, ambiente: 'PRODUCAO', alvos: [] }),
  editavel: r => r.status !== 'ENCERRADA',
  secoes: [CTX([{ k: 'responsavel_id', r: 'Responsável técnico', t: 'usuario', span: 2 }]),
    { titulo: '01 · Identificação e operação', campos: [{ k: 'chave_feature', r: 'Chave da feature', req: true, span: 2 }, { k: 'modulos_afetados', r: 'Módulos afetados', span: 2 },
      { k: 'descricao', r: 'Descrição', req: true, span: 4 }, { k: 'data_vigencia_inicio', r: 'Vigência de', t: 'date' }, { k: 'data_vigencia_fim', r: 'até', t: 'date' },
      { k: 'percentual_rollout', r: 'Percentual de rollout', t: 'number' }]},
    { titulo: '02 · Valores', campos: [{ k: 'valor_habilitada', r: 'Habilitada', t: 'check' }]}],
  grades: [{ k: 'alvos', titulo: '08 · Alvos', nova: () => ({ grupo: '*', coligada_id: null, habilitado: true }),
    colunas: [{ k: 'grupo', r: 'Grupo (perfil, ADMIN ou *)' }, { k: 'coligada_id', r: 'Empresa (id)', t: 'number' }, { k: 'habilitado', r: 'Habilitado', t: 'check' }] }],
  preparar: f => ({ ...f, alvos: (f.alvos ?? []).map((a: any) => ({ grupo: a.grupo, coligada_id: a.coligada_id || null, habilitado: !!a.habilitado })) }),
  acoes: [{ rotulo: 'Ativar', caminho: r => `/administracao/feature-flags/${r.id}/ativar`, quando: r => r.status === 'RASCUNHO' },
    { rotulo: 'Encerrar', caminho: r => `/administracao/feature-flags/${r.id}/encerrar`, quando: r => r.status === 'ATIVA', motivo: 'Motivo do encerramento', perigo: true }],
}

function AvaliacaoFlags() {
  const [a, setA] = useState<Record<string, any>>({})
  useEffect(() => { api('/administracao/feature-flags/avaliacao').then(setA).catch(() => setA({})) }, [])
  return <TabelaSimples linhas={Object.entries(a).map(([k, v]) => ({ k, ...v }))} vazio="Nenhuma feature." colunas={[['k', 'Feature'], ['habilitada', 'Habilitada para mim'], ['motivo', 'Motivo']]} />
}
export const FeatureFlags = () => <Abas abas={[['Features', <TelaCrud def={DEF_FLAGS} />], ['Avaliação para o meu usuário', <AvaliacaoFlags />]]} />

// ---- Filas (ERP-0372), tarefas (ERP-0373) e histórico de execução (ERP-0374) --------------------------------------

function MensagensFila({ f, recarregar, setErro }: { f: any; recarregar: () => void; setErro: (m: string) => void }) {
  const reprocessar = async (m: any) => { try { await api(`/administracao/filas/${f.id}/mensagens/${m.id}/reprocessar`, { method: 'POST' }); recarregar() } catch (e: any) { setErro(e.message) } }
  return <><h3>08 · Mensagens</h3><p className="muted">{f.mensagens_aguardando} aguardando · {f.mensagens_em_erro} em erro · mais antiga {dataHora(f.mais_antiga_aguardando)}</p>
    <TabelaSimples linhas={f.mensagens ?? []} colunas={[['id', 'ID'], ['tipo', 'Tipo'], ['idempotencia', 'Idempotência'], ['estado', 'Estado', r => <Status s={r.estado} />],
      ['criado_em', 'Criada', r => dataHora(r.criado_em)], ['x', '', r => f.origem === 'OUTBOX' && ['FALHA', 'DESCARTADO'].includes(r.estado) && <button type="button" className="pequeno" onClick={() => reprocessar(r)}>Reprocessar</button>]]} /></>
}

const DEF_FILAS: Def = {
  titulo: 'Filas de processamento', base: '/administracao/filas',
  descricao: 'Monitor somente leitura das filas dos módulos (outbox de eventos, webhooks recebidos, operações da API pública e e-mails de notificação).',
  colunas: [['nome_fila', 'Fila'], ['origem', 'Origem'], ['prioridade', 'Prioridade'], ['consumidores_ativos', 'Consumidores'], ['mensagens_aguardando', 'Aguardando'],
    ['mensagens_em_erro', 'Em erro'], ['dlq_configurada', 'DLQ'], ['alerta', 'Alerta', r => r.alerta ? <span className="status CANCELADO">Acima do limite</span> : '']],
  novo: () => ({ nome_fila: '', origem: 'OUTBOX', prioridade: 5, consumidor: 'entregar_outbox', dlq_configurada: true, max_tentativas: 5, retencao: 90, alerta_limite: 100, ambiente: 'PRODUCAO', ativo: true }),
  secoes: [CTX(), { titulo: '01 · Identificação e operação', campos: [{ k: 'nome_fila', r: 'Nome da fila', req: true }, { k: 'origem', r: 'Origem', t: 'select', op: ['OUTBOX', 'WEBHOOK_RECEBIDO', 'OPERACAO_API', 'NOTIFICACAO'] },
    { k: 'prioridade', r: 'Prioridade', t: 'number' }, { k: 'consumidor', r: 'Consumidor (rotina)' }, { k: 'dlq_configurada', r: 'DLQ configurada', t: 'check' },
    { k: 'max_tentativas', r: 'Máx. tentativas', t: 'number' }, { k: 'alerta_limite', r: 'Alerta a partir de', t: 'number' }, { k: 'ativo', r: 'Ativa', t: 'check' }]},
    { titulo: '04 · Retenção', campos: [{ k: 'retencao', r: 'Retenção (dias)', t: 'number' }]}],
  preparar: f => { const { mensagens, mensagens_aguardando, mensagens_em_erro, total, mais_antiga_aguardando, consumidores_ativos, alerta, criado_em, atualizado_em, id, ...resto } = f; return resto },
  extra: (f, recarregar, setErro) => <MensagensFila f={f} recarregar={recarregar} setErro={setErro} />,
}
export const FilasProcessamento = () => <TelaCrud def={DEF_FILAS} />

export function TarefasAgendadas() {
  const { lista, carregar, erro } = useLista('/administracao/tarefas')
  const [ed, setEd] = useState<any>(null)
  const [msg, setMsg] = useState('')
  const abrir = async (t: any) => { setMsg(''); setEd(await api(`/administracao/tarefas/${t.nome_job}`)) }
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault(); setMsg('')
    try {
      const { cron, timezone, servico_executor, parametros, tempo_maximo, retry_policy, habilitado, responsavel_id } = ed
      await api(`/administracao/tarefas/${ed.nome_job}`, { method: 'PUT', body: { cron, timezone, servico_executor, parametros: parametros || null, tempo_maximo: Number(tempo_maximo), retry_policy, habilitado, responsavel_id } })
      await abrir(ed); carregar()
    } catch (e: any) { setMsg(e.message) }
  }
  const executar = async () => { setMsg(''); try { const r = await api(`/administracao/tarefas/${ed.nome_job}/executar`, { method: 'POST' }); setMsg(`${r.sucesso ? 'Sucesso' : 'Erro'}: ${r.resultado}`); await abrir(ed); carregar() } catch (e: any) { setMsg(e.message) } }
  return <>
    <div className="topo"><h1>Tarefas agendadas</h1></div>
    <p className="muted">Rotinas do agendador interno. O cron define a próxima execução prevista e a habilitação vale para a execução manual; o laço do agendador roda as rotinas a cada intervalo.</p>
    {erro && <div className="erro">{erro}</div>}
    <TabelaSimples linhas={lista} colunas={[['nome_job', 'Tarefa', r => <a className="clicavel" onClick={() => abrir(r)}>{r.nome_job}</a>], ['descricao', 'Descrição'], ['cron', 'Cron'],
      ['proxima_execucao_prevista', 'Próxima prevista', r => dataHora(r.proxima_execucao_prevista)], ['ultima_execucao', 'Última', r => dataHora(r.ultima_execucao)],
      ['ultimo_sucesso', 'Resultado', r => r.ultimo_sucesso == null ? '' : <Status s={r.ultimo_sucesso ? 'SUCESSO' : 'ERRO'} />], ['habilitado', 'Habilitada']]} />
    {ed && <Modal largo titulo={`Tarefa ${ed.nome_job}`} onFechar={() => setEd(null)}>
      {msg && <div className="aviso">{msg}</div>}<p className="muted">{ed.descricao}</p>
      <form onSubmit={salvar}><h3>01 · Identificação e operação</h3><div className="form">
        <label className="span1">Cron<input required value={ed.cron} onChange={e => setEd({ ...ed, cron: e.target.value })} /></label>
        <label className="span1">Fuso horário<input value={ed.timezone} onChange={e => setEd({ ...ed, timezone: e.target.value })} /></label>
        <label className="span1">Serviço executor<input value={ed.servico_executor} onChange={e => setEd({ ...ed, servico_executor: e.target.value })} /></label>
        <label className="span1">Tempo máximo (s)<input type="number" value={ed.tempo_maximo} onChange={e => setEd({ ...ed, tempo_maximo: e.target.value })} /></label>
        <label className="span1">Retentativas<select value={ed.retry_policy} onChange={e => setEd({ ...ed, retry_policy: e.target.value })}><option value="NENHUMA">Nenhuma</option><option value="1X">1 vez</option><option value="3X">3 vezes</option></select></label>
        <label className="span1 check"><input type="checkbox" checked={ed.habilitado} onChange={e => setEd({ ...ed, habilitado: e.target.checked })} />Habilitada</label>
        <label className="span2">Próxima prevista<input disabled value={dataHora(ed.proxima_execucao_prevista)} /></label>
        <label className="span4">Parâmetros (JSON)<textarea value={ed.parametros ?? ''} onChange={e => setEd({ ...ed, parametros: e.target.value })} /></label></div>
        <h3>08 · Execuções</h3>
        <TabelaSimples linhas={ed.execucoes ?? []} colunas={[['inicio', 'Início', r => dataHora(r.inicio)], ['fim', 'Fim', r => dataHora(r.fim)], ['estado', 'Estado', r => <Status s={r.estado} />], ['origem', 'Origem'], ['saida', 'Saída']]} />
        <div className="botoes"><button type="button" onClick={executar}>Executar agora</button><button type="button" onClick={() => setEd(null)}>Fechar</button><button className="primario">Salvar</button></div></form>
    </Modal>}
  </>
}

export function HistoricoExecucao() {
  const [f, setF] = useState({ rotina: '', sucesso: '', origem: '' })
  const qs = Object.entries(f).filter(([, v]) => v).map(([k, v]) => `${k}=${v}`).join('&')
  const { lista, carregar, erro } = useLista(`/administracao/execucoes${qs ? `?${qs}` : ''}`)
  const [det, setDet] = useState<any>(null)
  const [msg, setMsg] = useState('')
  const abrir = async (id: number) => { setMsg(''); setDet(await api(`/administracao/execucoes/${id}`)) }
  const tratar = async (status: string) => {
    const obs = await pedirTexto('Observação da tratativa'); if (!obs) return
    try { setDet(await api(`/administracao/execucoes/${det.run_id}/tratativas`, { body: { status, observacao: obs } })) } catch (e: any) { setMsg(e.message) }
  }
  const reexecutar = async () => { try { const r = await api(`/administracao/execucoes/${det.run_id}/reexecutar`, { method: 'POST' }); setMsg(`Nova execução #${r.id}: ${r.resultado}`); carregar() } catch (e: any) { setMsg(e.message) } }
  return <>
    <div className="topo"><h1>Histórico de execução</h1><button onClick={() => baixar(`/administracao/execucoes?formato=csv${qs ? `&${qs}` : ''}`, { nome: 'execucoes.csv' })}>Exportar CSV</button></div>
    <div className="filtros"><label>Rotina<input value={f.rotina} onChange={e => setF({ ...f, rotina: e.target.value })} /></label>
      <label>Resultado<select value={f.sucesso} onChange={e => setF({ ...f, sucesso: e.target.value })}><option value="">Todos</option><option value="true">Sucesso</option><option value="false">Erro</option></select></label>
      <label>Origem<select value={f.origem} onChange={e => setF({ ...f, origem: e.target.value })}><option value="">Todas</option><option>AGENDA</option><option>MANUAL</option></select></label></div>
    {erro && <div className="erro">{erro}</div>}
    <TabelaSimples linhas={lista} colunas={[['run_id', 'Run', r => <a className="clicavel" onClick={() => abrir(r.run_id)}>#{r.run_id}</a>], ['job', 'Job'], ['inicio', 'Início', r => dataHora(r.inicio)],
      ['duracao_s', 'Duração (s)'], ['resultado', 'Resultado', r => <Status s={r.resultado} />], ['itens_processados', 'Processados'], ['itens_rejeitados', 'Rejeitados'], ['origem', 'Origem'], ['saida', 'Saída']]} />
    {det && <Modal largo titulo={`Execução #${det.run_id} — ${det.job}`} onFechar={() => setDet(null)}>
      {msg && <div className="aviso">{msg}</div>}
      <div className="form"><label className="span1">Correlation ID<input disabled value={det.correlation_id} /></label><label className="span1">Início<input disabled value={dataHora(det.inicio)} /></label>
        <label className="span1">Fim<input disabled value={dataHora(det.fim)} /></label><label className="span1">Resultado<input disabled value={det.resultado} /></label>
        <label className="span4">Saída (sanitizada)<textarea disabled value={det.saida ?? ''} /></label></div>
      <h3>08 · Erros</h3><TabelaSimples linhas={det.erros} vazio="Sem erros." colunas={[['codigo', 'Código'], ['mensagem_sanitizada', 'Mensagem sanitizada'], ['item', 'Item']]} />
      <h3>Tratativas</h3><TabelaSimples linhas={det.tratativas} colunas={[['status', 'Situação', r => <Status s={r.status} />], ['observacao', 'Observação'], ['responsavel', 'Responsável'], ['criado_em', 'Em', r => dataHora(r.criado_em)]]} />
      <div className="botoes">{det.resultado === 'ERRO' && <><button onClick={() => tratar('EM_ANALISE')}>Em análise</button><button onClick={() => tratar('RESOLVIDO')}>Resolvido</button></>}
        <button onClick={reexecutar}>Reexecutar</button><button onClick={() => setDet(null)}>Fechar</button></div>
    </Modal>}
  </>
}

// ---- Monitor do banco de dados (ERP-0375) ---------------------------------------------------------------------

function ResumoBanco() {
  const [b, setB] = useState<any>(null)
  const [msg, setMsg] = useState('')
  const metricas = useLista('/administracao/banco/metricas')
  useEffect(() => { api('/administracao/banco').then(setB).catch(e => setMsg(e.message)) }, [])
  const coletar = async () => { setMsg(''); try { await api('/administracao/banco/coletar', { method: 'POST' }); metricas.carregar() } catch (e: any) { setMsg(e.message) } }
  return <>{msg && <div className="erro">{msg}</div>}
    {b && <div className="cards">{[['Instância', b.instancia], ['Somente leitura', b.health_read_only ? 'Sim' : 'Não'], ['Conexões ativas', b.conexoes_ativas], ['Tamanho', mb(b.tamanho_bytes)],
      ['Consulta p95', `${b.tempo_consulta_p95} ms`], ['Lentidão', b.lentidao_detectada ? 'Detectada' : 'Não'], ['Backup mais recente', b.backup_mais_recente ? dataHora(b.backup_mais_recente) : 'Nenhum'], ['Tabelas', b.tabelas]]
      .map(([r, v]) => <div key={r as string} className="card kpi"><div className="rotulo">{r}</div><div className="valor">{v}</div></div>)}</div>}
    <div className="botoes"><button onClick={coletar}>Coletar métricas agora</button></div>
    <h3>08 · Métricas</h3><TabelaSimples linhas={metricas.lista} colunas={[['metrica', 'Métrica'], ['valor', 'Valor', r => `${num(r.valor, 2)} ${r.unidade}`], ['data', 'Data', r => dataHora(r.data)]]} /></>
}

function Dicionario() {
  const [filtro, setFiltro] = useState('')
  const [tabs, setTabs] = useState<any[]>([])
  const [aberta, setAberta] = useState<string>('')
  useEffect(() => { const t = setTimeout(() => api(`/administracao/banco/dicionario${filtro ? `?filtro=${filtro}` : ''}`).then(setTabs), 300); return () => clearTimeout(t) }, [filtro])
  return <><div className="filtros"><label>Tabela<input value={filtro} onChange={e => setFiltro(e.target.value)} /></label><span className="muted">{tabs.length} tabela(s)</span></div>
    {tabs.slice(0, 200).map(t => <div key={t.tabela} className="card"><a className="clicavel" onClick={() => setAberta(aberta === t.tabela ? '' : t.tabela)}><b>{t.tabela}</b> · {t.colunas.length} coluna(s)</a>
      {aberta === t.tabela && <TabelaSimples linhas={t.colunas} colunas={[['coluna', 'Coluna'], ['tipo', 'Tipo'], ['nulo', 'Nulo'], ['chave_primaria', 'PK'], ['chave_estrangeira', 'FK'], ['indice', 'Índice'], ['padrao', 'Padrão']]} />}</div>)}</>
}

export function MonitorBanco() {
  const tabelas = useLista('/administracao/banco/tabelas?limite=50')
  const lentas = useLista('/administracao/banco/lentas?limite_ms=500')
  return <><div className="topo"><h1>Monitor do banco de dados</h1></div>
    <Abas abas={[['Saúde e métricas', <ResumoBanco />], ['Tabelas', <TabelaSimples linhas={tabelas.lista} colunas={[['tabela', 'Tabela'], ['registros', 'Registros']]} />],
      ['Requisições lentas', <TabelaSimples linhas={lentas.lista} vazio="Nenhuma requisição acima de 500 ms." colunas={[['data_hora', 'Data', r => dataHora(r.data_hora)], ['metodo', 'Método'], ['rota', 'Rota'], ['status', 'Status'], ['duracao_ms', 'Duração (ms)'], ['usuario', 'Usuário']]} />],
      ['Dicionário de dados', <Dicionario />]]} /></>
}

// ---- Plano de backup e restauração (ERP-0376) ------------------------------------------------------------------

function ExecucoesBackup({ p, recarregar, setErro }: { p: any; recarregar: () => void; setErro: (m: string) => void }) {
  const restaurar = async (e: any) => { if (!(await confirmar('Testar a restauração em ambiente isolado (cópia temporária)?'))) return; try { await api(`/administracao/backups/${p.id}/restaurar`, { body: { execucao_id: e.id, ambiente_isolado: true } }); recarregar() } catch (er: any) { setErro(er.message) } }
  return <><p>RPO atendido: <Status s={p.rpo_atendido ? 'OK' : 'FALHA'} /> · último teste de restauração {dataHora(p.teste_restore_ultimo) || 'nunca'}</p>
    <h3>Backups</h3><TabelaSimples linhas={p.execucoes ?? []} colunas={[['inicio', 'Início', r => dataHora(r.inicio)], ['status', 'Situação', r => <Status s={r.status} />], ['tamanho', 'Tamanho', r => mb(r.tamanho)],
      ['sha256', 'SHA-256', r => <code>{String(r.sha256 ?? '').slice(0, 12)}</code>], ['mensagem', 'Mensagem'], ['comando', 'Comando'], ['x', '', r => r.status === 'SUCESSO' && <button type="button" className="pequeno" onClick={() => restaurar(r)}>Testar restauração</button>]]} />
    <h3>08 · Restaurações</h3><TabelaSimples linhas={p.restauracoes ?? []} colunas={[['data', 'Data', r => dataHora(r.data)], ['ambiente_isolado', 'Ambiente isolado'], ['resultado', 'Resultado', r => <Status s={r.resultado} />], ['detalhe', 'Detalhe'], ['duracao_segundos', 'Duração (s)']]} /></>
}

const DEF_BACKUP: Def = {
  titulo: 'Plano de backup e restauração', base: '/administracao/backups',
  descricao: 'SQLite: cópia on-line pela API de backup; PostgreSQL: pg_dump -Fc (ou o comando registrado quando o pg_dump não está no contêiner). Arquivo cifrado com a ENCRYPTION_KEY e conferido por SHA-256. O agendador roda os planos vencidos (a partir da hora de início), expurga pela retenção e, periodicamente, restaura o backup num banco temporário, lista os objetos e exclui o banco.',
  colunas: [['nome', 'Plano'], ['ambiente', 'Ambiente'], ['frequencia', 'Frequência'], ['rpo_rto', 'RPO/RTO'], ['retencao', 'Retenção (dias)'], ['rpo_atendido', 'RPO atendido'], ['teste_restore_ultimo', 'Último teste', r => dataHora(r.teste_restore_ultimo)]],
  novo: () => ({ nome: '', ambiente: 'PRODUCAO', frequencia: 'DIARIO', criptografia: true, local_backup: '/backups/erp', retencao: 30, rpo_horas: 24, rto_horas: 4, ativo: true }),
  secoes: [CTX([{ k: 'responsavel_tecnico', r: 'Responsável técnico', span: 2 }]),
    { titulo: '01 · Identificação e operação', campos: [{ k: 'nome', r: 'Nome do plano', req: true, span: 2 }, { k: 'fonte_dados', r: 'Fonte de dados', ro: true, so: 'edicao', span: 2 },
      { k: 'frequencia', r: 'Frequência', t: 'select', op: ['HORARIO', 'DIARIO', 'SEMANAL'] }, { k: 'criptografia', r: 'Criptografia', t: 'check' }, { k: 'ativo', r: 'Ativo', t: 'check' },
      { k: 'local_backup', r: 'Local do backup (caminho absoluto)', req: true, span: 4 }, { k: 'rpo_horas', r: 'RPO (horas)', t: 'number' }, { k: 'rto_horas', r: 'RTO (horas)', t: 'number' },
      { k: 'hora_inicio', r: 'Hora de início (0–23, hora local)', t: 'number' }]},
    { titulo: '04 · Retenção', campos: [{ k: 'retencao', r: 'Retenção (dias)', t: 'number' }]}],
  preparar: f => { const { nome, ambiente, frequencia, criptografia, local_backup, retencao, rpo_horas, rto_horas, responsavel_tecnico, ativo } = f; return { nome, ambiente, frequencia, criptografia, local_backup, retencao, rpo_horas, rto_horas, responsavel_tecnico, ativo, hora_inicio: f.hora_inicio === '' || f.hora_inicio == null ? null : Number(f.hora_inicio) } },
  extra: (p, recarregar, setErro) => <ExecucoesBackup p={p} recarregar={recarregar} setErro={setErro} />,
  acoes: [{ rotulo: 'Executar backup agora', caminho: r => `/administracao/backups/${r.id}/executar`, quando: r => r.ativo, confirmar: 'Executar o backup agora?' }],
}
export const Backups = () => <TelaCrud def={DEF_BACKUP} />

// ---- Gerenciamento de versões (ERP-0377) -------------------------------------------------------------------------

const DEF_VERSOES: Def = {
  titulo: 'Gerenciamento de versões', base: '/administracao/versoes',
  descricao: 'Produção só depois da mesma release implantada em homologação, com plano de rollback e aprovação de outra pessoa.',
  colunas: [['release', 'Release'], ['commit_hash', 'Commit'], ['ambiente_destino', 'Ambiente'], ['data_implantacao', 'Planejada', r => dataHora(r.data_implantacao)],
    ['implantado_em', 'Implantada', r => dataHora(r.implantado_em)], ['responsavel_aprovacao', 'Aprovador'], ['status', 'Situação']],
  novo: () => ({ release: '', commit_hash: '', ambiente_destino: 'HOMOLOGACAO', mudancas: [] }), editavel: r => r.status === 'PLANEJADA',
  secoes: [{ titulo: '01 · Identificação e operação', campos: [{ k: 'release', r: 'Release', req: true }, { k: 'commit_hash', r: 'Commit hash', req: true },
    { k: 'ambiente_destino', r: 'Ambiente destino', t: 'select', op: ['DESENVOLVIMENTO', 'HOMOLOGACAO', 'PRODUCAO'], req: true }, { k: 'data_implantacao', r: 'Data de implantação', t: 'datetime' },
    { k: 'checklist_migracao', r: 'Checklist de migração', t: 'textarea' }, { k: 'plano_rollback', r: 'Plano de rollback', t: 'textarea' }, { k: 'observacao', r: 'Observação', t: 'textarea' }]}],
  grades: [{ k: 'mudancas', titulo: '08 · Mudanças', nova: () => ({ item: '', ticket: '', tipo: 'FUNCAO', status: 'PRONTO' }),
    colunas: [{ k: 'item', r: 'Item' }, { k: 'ticket', r: 'Ticket' }, { k: 'tipo', r: 'Tipo', t: 'select', op: ['FUNCAO', 'CORRECAO', 'MIGRACAO', 'SEGURANCA', 'CONFIG'] }, { k: 'status', r: 'Situação', t: 'select', op: ['PRONTO', 'PENDENTE', 'REMOVIDO'] }] }],
  preparar: f => ({ release: f.release, commit_hash: f.commit_hash, ambiente_destino: f.ambiente_destino, data_implantacao: f.data_implantacao || null, checklist_migracao: f.checklist_migracao || null,
    plano_rollback: f.plano_rollback || null, observacao: f.observacao || null, mudancas: (f.mudancas ?? []).map((m: any) => ({ item: m.item, ticket: m.ticket || null, tipo: m.tipo, status: m.status })) }),
  acoes: [{ rotulo: 'Aprovar', caminho: r => `/administracao/versoes/${r.id}/aprovar`, quando: r => r.status === 'PLANEJADA' },
    { rotulo: 'Implantar', caminho: r => `/administracao/versoes/${r.id}/implantar`, quando: r => r.status === 'APROVADA', confirmar: 'Registrar a implantação agora?' },
    { rotulo: 'Reverter', caminho: r => `/administracao/versoes/${r.id}/reverter`, quando: r => r.status === 'IMPLANTADA', motivo: 'Motivo do rollback', perigo: true },
    { rotulo: 'Cancelar', caminho: r => `/administracao/versoes/${r.id}/cancelar`, quando: r => ['PLANEJADA', 'APROVADA'].includes(r.status), motivo: 'Motivo do cancelamento', perigo: true }],
}
export const Versoes = () => <TelaCrud def={DEF_VERSOES} />

// ---- Parâmetros de integração (ERP-0380) -----------------------------------------------------------------------

const DEF_INTEG: Def = {
  titulo: 'Parâmetros de integração', base: '/administracao/parametros-integracao',
  descricao: 'Endpoint, timeout, retentativas, limite de taxa e referência da credencial no cofre por sistema e ambiente. Ativa só depois de teste de conectividade com sucesso.',
  colunas: [['sistema', 'Sistema'], ['ambiente', 'Ambiente'], ['endpoint', 'Endpoint'], ['timeout', 'Timeout (s)'], ['limite_rate', 'Limite/min'], ['ultimo_teste_resultado', 'Último teste'], ['status', 'Situação']],
  novo: () => ({ sistema: '', endpoint: 'https://', timeout: 30, retry_max: 3, retry_backoff_segundos: 30, limite_rate: 60, ambiente: 'PRODUCAO', roteamentos: [] }),
  secoes: [CTX(), { titulo: '01 · Identificação e operação', campos: [{ k: 'sistema', r: 'Sistema', req: true }, { k: 'sistema_externo_id', r: 'Sistema externo (id)', t: 'number' },
    { k: 'endpoint', r: 'Endpoint', req: true, span: 2 }, { k: 'timeout', r: 'Timeout (s)', t: 'number' }, { k: 'retry_max', r: 'Retentativas', t: 'number' },
    { k: 'retry_backoff_segundos', r: 'Intervalo entre tentativas (s)', t: 'number' }, { k: 'limite_rate', r: 'Limite de requisições/min', t: 'number' },
    { k: 'cofre_credencial', r: 'Cofre da credencial (vault://…)', span: 2 }, { k: 'monitor_alerta', r: 'Monitor/alerta', span: 2 }]}],
  grades: [{ k: 'roteamentos', titulo: '08 · Roteamentos', nova: () => ({ evento: '', destino: '', versao: 'v1' }), colunas: [{ k: 'evento', r: 'Evento' }, { k: 'destino', r: 'Destino' }, { k: 'versao', r: 'Versão' }] }],
  preparar: f => { const { id, status, ultimo_teste, ultimo_teste_resultado, criado_em, atualizado_em, ...resto } = f; return { ...resto, roteamentos: (f.roteamentos ?? []).map((r: any) => ({ evento: r.evento, destino: r.destino, versao: r.versao })) } },
  acoes: [{ rotulo: 'Testar conectividade', caminho: r => `/administracao/parametros-integracao/${r.id}/testar` },
    { rotulo: 'Ativar', caminho: r => `/administracao/parametros-integracao/${r.id}/ativar`, quando: r => r.status !== 'ATIVO' },
    { rotulo: 'Inativar', caminho: r => `/administracao/parametros-integracao/${r.id}/inativar`, quando: r => r.status === 'ATIVO', motivo: 'Motivo', perigo: true }],
}
export const ParametrosIntegracao = () => <TelaCrud def={DEF_INTEG} />

// ---- Monitor de storage de documentos (ERP-0381) ------------------------------------------------------------------

const DEF_STORAGE: Def = {
  titulo: 'Monitor de storage de documentos', base: '/administracao/storage',
  colunas: [['repositorio', 'Repositório'], ['origem', 'Origem'], ['espaco_utilizado', 'Espaço', r => mb(r.espaco_utilizado)], ['uso_percentual', 'Uso %'], ['objetos', 'Objetos'],
    ['acessos', 'Acessos (30d)'], ['falhas_upload', 'Falhas de upload'], ['alerta', 'Alerta', r => r.alerta ? <span className="status CANCELADO">Acima de 80%</span> : '']],
  novo: () => ({ repositorio: '', tipo: 'BANCO', origem: 'DOCUMENTOS', criptografia: 'EM_REPOUSO_BANCO', limite_gb: 10, ambiente: 'PRODUCAO' }),
  secoes: [CTX([{ k: 'responsavel_tecnico', r: 'Responsável técnico', span: 2 }]),
    { titulo: '01 · Identificação e operação', campos: [{ k: 'repositorio', r: 'Repositório', req: true }, { k: 'tipo', r: 'Tipo', t: 'select', op: ['BANCO', 'DISCO', 'OBJETO'] },
      { k: 'origem', r: 'Origem', t: 'select', op: ['DOCUMENTOS', 'BACKUPS'] }, { k: 'criptografia', r: 'Criptografia' }, { k: 'limite_gb', r: 'Limite (GB)', t: 'number' },
      { k: 'ultima_verificacao_resultado', r: 'Última verificação', ro: true, so: 'edicao', span: 3 }]},
    { titulo: '04 · Retenção', campos: [{ k: 'retencao_politica', r: 'Política de retenção', span: 4 }]}],
  preparar: f => { const { repositorio, tipo, origem, criptografia, retencao_politica, limite_gb, responsavel_tecnico, ambiente } = f; return { repositorio, tipo, origem, criptografia, retencao_politica, limite_gb, responsavel_tecnico, ambiente } },
  extra: r => <><h3>08 · Objetos</h3><TabelaSimples linhas={r.objetos_lista ?? []} colunas={[['documento', 'Objeto'], ['versao', 'Versão'], ['hash', 'Hash', x => <code>{String(x.hash ?? '').slice(0, 16)}</code>],
    ['classe_dado', 'Classe'], ['tamanho', 'Tamanho', x => mb(x.tamanho)], ['retencao', 'Retenção', x => dataBR(x.retencao)]]} /></>,
  acoes: [{ rotulo: 'Verificar integridade', caminho: r => `/administracao/storage/${r.id}/verificar` }],
}
export const StorageDocumentos = () => <TelaCrud def={DEF_STORAGE} />

// ---- Gerenciamento de logs (ERP-0382) ----------------------------------------------------------------------------

const DEF_LOGS: Def = {
  titulo: 'Configuração de logs', base: '/administracao/logs/config', semConsulta: true,
  descricao: 'O nível é aplicado ao logger Python do serviço na hora. Em produção: mascaramento de dados pessoais obrigatório, sem DEBUG e retenção mínima de 90 dias.',
  colunas: [['servico', 'Serviço'], ['nivel_log', 'Nível'], ['nivel_efetivo', 'Nível efetivo'], ['mascaramento_pii', 'Mascara PII'], ['destino', 'Destino'], ['retencao', 'Retenção (dias)'], ['aplicado_em', 'Aplicado', r => dataHora(r.aplicado_em)]],
  novo: () => ({ servico: 'app', nivel_log: 'INFO', mascaramento_pii: true, destino: 'STDOUT', retencao: 180, ambiente: 'PRODUCAO', indices: [] }),
  secoes: [CTX(), { titulo: '01 · Identificação e operação', campos: [{ k: 'servico', r: 'Serviço (logger)', req: true }, { k: 'nivel_log', r: 'Nível de log', t: 'select', op: ['DEBUG', 'INFO', 'WARNING', 'ERROR'] },
    { k: 'mascaramento_pii', r: 'Mascaramento de PII', t: 'check' }, { k: 'destino', r: 'Destino', t: 'select', op: ['STDOUT', 'ARQUIVO', 'BANCO', 'SYSLOG'] }, { k: 'responsavel', r: 'Responsável', span: 2 }]},
    { titulo: '04 · Retenção', campos: [{ k: 'retencao', r: 'Retenção (dias)', t: 'number' }]}],
  grades: [{ k: 'indices', titulo: '08 · Índices', nova: () => ({ campo: '', frequencia: 'DIARIO', status: 'ATIVO' }),
    colunas: [{ k: 'campo', r: 'Campo' }, { k: 'frequencia', r: 'Frequência', t: 'select', op: ['HORARIO', 'DIARIO', 'SEMANAL'] }, { k: 'status', r: 'Situação', t: 'select', op: ['ATIVO', 'INATIVO'] }] }],
  preparar: f => ({ servico: f.servico, nivel_log: f.nivel_log, mascaramento_pii: f.mascaramento_pii, destino: f.destino, retencao: f.retencao, responsavel: f.responsavel || null, ambiente: f.ambiente,
    indices: (f.indices ?? []).map((i: any) => ({ campo: i.campo, frequencia: i.frequencia, status: i.status })) }),
}

function BuscaLogs() {
  const [f, setF] = useState<any>({ correlation_id: '', usuario: '', rota: '', metodo: '', status_min: '', duracao_min: '' })
  const qs = Object.entries(f).filter(([, v]) => v).map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`).join('&')
  const { lista, erro } = useLista(`/administracao/logs/busca${qs ? `?${qs}` : ''}`)
  const campo = (k: string, r: string) => <label key={k}>{r}<input value={f[k]} onChange={e => setF({ ...f, [k]: e.target.value })} /></label>
  return <>
    <div className="filtros">{campo('correlation_id', 'Correlation ID (rot-N, trace)')}{campo('usuario', 'Usuário')}{campo('rota', 'Rota')}{campo('metodo', 'Método')}{campo('status_min', 'Status ≥')}{campo('duracao_min', 'Duração ≥ ms')}
      <button onClick={() => baixar(`/administracao/logs/busca?formato=csv${qs ? `&${qs}` : ''}`, { nome: 'logs.csv' })}>Exportar CSV</button></div>
    {erro && <div className="erro">{erro}</div>}
    <TabelaSimples linhas={lista} colunas={[['data_hora', 'Data', r => dataHora(r.data_hora)], ['fonte', 'Fonte'], ['usuario', 'Usuário'], ['metodo', 'Método'], ['rota', 'Rota'],
      ['status', 'Status'], ['duracao_ms', 'Duração (ms)'], ['correlation_id', 'Correlation ID'], ['detalhe', 'Detalhe']]} /></>
}
export const GerenciamentoLogs = () => <><div className="topo"><h1>Gerenciamento de logs</h1></div><Abas abas={[['Consulta', <BuscaLogs />], ['Configuração por serviço', <TelaCrud def={DEF_LOGS} />]]} /></>

// ---- Homologação e dados fictícios (ERP-0383) --------------------------------------------------------------------

function CasosSuite({ s, recarregar, setErro }: { s: any; recarregar: () => void; setErro: (m: string) => void }) {
  const [sint, setSint] = useState<any>(null)
  const registrar = async (c: any, resultado: string) => {
    const realizado = await pedirTexto('Resultado obtido', c.realizado ?? c.esperado); if (!realizado) return
    try { await api(`/administracao/homologacao/${s.id}/casos/${c.id}/resultado`, { body: { realizado, resultado } }); recarregar() } catch (e: any) { setErro(e.message) }
  }
  const gerar = async () => { try { setSint(await api(`/administracao/homologacao/${s.id}/dados-sinteticos`, { body: { semente: 42 } })) } catch (e: any) { setErro(e.message) } }
  return <>
    {s.resumo && <p className="muted">{s.resumo.OK} OK · {s.resumo.FALHA} falha(s) · {s.resumo.PENDENTE} pendente(s) {s.resultados && `· ${s.resultados}`}</p>}
    {s.status === 'EM_EXECUCAO' && <TabelaSimples linhas={s.casos ?? []} colunas={[['codigo', 'Caso'], ['esperado', 'Esperado'], ['realizado', 'Realizado'], ['resultado', 'Resultado', r => <Status s={r.resultado === 'OK' ? 'OK' : r.resultado === 'FALHA' ? 'FALHA' : 'PENDENTE'} />],
      ['x', '', r => <><button type="button" className="pequeno" onClick={() => registrar(r, 'OK')}>OK</button><button type="button" className="pequeno perigo" onClick={() => registrar(r, 'FALHA')}>Falha</button></>]]} />}
    {s.conjunto_dados_sinteticos && <button type="button" onClick={gerar}>Gerar dados sintéticos</button>}
    {sint && <pre style={{ maxHeight: 240, overflow: 'auto' }}>{JSON.stringify(sint.dados, null, 1)}</pre>}
  </>
}

const DEF_HML: Def = {
  titulo: 'Homologação e dados fictícios', base: '/administracao/homologacao',
  colunas: [['suite_testes', 'Suíte'], ['ambiente', 'Ambiente'], ['versao_aplicacao', 'Versão'], ['resumo', 'OK/Falha/Pendente', r => r.resumo && `${r.resumo.OK}/${r.resumo.FALHA}/${r.resumo.PENDENTE}`], ['status', 'Situação']],
  novo: () => ({ suite_testes: '', ambiente: 'HOMOLOGACAO', ambiente_isolado: true, mascara_sensiveis: true, criterios_aceite: '', conjunto_dados_sinteticos: '{"clientes": 10, "fornecedores": 5}', casos: [] }),
  editavel: r => r.status === 'RASCUNHO',
  secoes: [CTX([{ k: 'versao_aplicacao', r: 'Versão da aplicação' }, { k: 'responsavel_id', r: 'Responsável técnico', t: 'usuario', span: 2 }]),
    { titulo: '01 · Identificação e operação', campos: [{ k: 'suite_testes', r: 'Suíte de testes', req: true, span: 2 }, { k: 'ambiente_isolado', r: 'Ambiente isolado', t: 'check' },
      { k: 'mascara_sensiveis', r: 'Mascarar sensíveis', t: 'check' }, { k: 'conjunto_dados_sinteticos', r: 'Conjunto de dados sintéticos (JSON: clientes, fornecedores, funcionarios)', t: 'textarea' },
      { k: 'criterios_aceite', r: 'Critérios de aceite', t: 'textarea', req: true }]},
    { titulo: '07 · Processo e aprovação', campos: [{ k: 'resultados', r: 'Resultados', ro: true, so: 'edicao', span: 4 }]}],
  grades: [{ k: 'casos', titulo: '08 · Casos', nova: () => ({ codigo: '', passos: '', esperado: '' }), colunas: [{ k: 'codigo', r: 'ID' }, { k: 'passos', r: 'Passos' }, { k: 'esperado', r: 'Esperado' }, { k: 'realizado', r: 'Realizado' }] }],
  preparar: f => ({ suite_testes: f.suite_testes, ambiente: f.ambiente, ambiente_isolado: f.ambiente_isolado, conjunto_dados_sinteticos: f.conjunto_dados_sinteticos || null, mascara_sensiveis: f.mascara_sensiveis,
    criterios_aceite: f.criterios_aceite, versao_aplicacao: f.versao_aplicacao || null, responsavel_id: f.responsavel_id || null, casos: (f.casos ?? []).map((c: any) => ({ codigo: c.codigo, passos: c.passos, esperado: c.esperado })) }),
  extra: (s, recarregar, setErro) => <CasosSuite s={s} recarregar={recarregar} setErro={setErro} />,
  acoes: [{ rotulo: 'Iniciar execução', caminho: r => `/administracao/homologacao/${r.id}/iniciar`, quando: r => r.status === 'RASCUNHO' },
    { rotulo: 'Concluir', caminho: r => `/administracao/homologacao/${r.id}/concluir`, quando: r => r.status === 'EM_EXECUCAO' }],
}
export const Homologacao = () => <TelaCrud def={DEF_HML} />

// ---- ITSM: incidentes de TI, problemas, mudanças e itens de configuração -------------------------------------------

const itsm = (base: string, acao: string, extra: any = {}) => ({ rotulo: rotulo(acao), caminho: (r: any) => `/administracao/${base}/${r.id}/acao`, body: () => ({ acao }), campoMotivo: 'texto', ...extra })

const DEF_INC_TI: Def = {
  titulo: 'Incidentes de TI', base: '/administracao/incidentes-ti',
  descricao: 'Prioridade pela matriz impacto × urgência (P1 4 h, P2 8 h, P3 24 h, P4 72 h).',
  colunas: [['numero', 'Nº'], ['titulo', 'Título'], ['prioridade', 'Prioridade'], ['item_configuracao', 'Item'], ['prazo', 'Prazo (SLA)', r => <span className={r.sla_vencido ? 'status CANCELADO' : ''}>{dataHora(r.prazo)}</span>], ['problema', 'Problema'], ['status', 'Situação']],
  filtros: [{ k: 'status', r: 'Situação', op: ['ABERTO', 'EM_ATENDIMENTO', 'RESOLVIDO', 'FECHADO', 'CANCELADO'] }],
  novo: () => ({ titulo: '', descricao: '', impacto: 3, urgencia: 3 }), editavel: r => ['ABERTO', 'EM_ATENDIMENTO'].includes(r.status),
  secoes: [{ titulo: 'Incidente', campos: [{ k: 'titulo', r: 'Título', req: true, span: 3 }, { k: 'item_configuracao_id', r: 'Item de configuração (id)', t: 'number' },
    { k: 'impacto', r: 'Impacto (1 alto–3 baixo)', t: 'number' }, { k: 'urgencia', r: 'Urgência (1–3)', t: 'number' }, { k: 'responsavel_id', r: 'Responsável', t: 'usuario', span: 2 },
    { k: 'descricao', r: 'Descrição', t: 'textarea', req: true }, { k: 'solucao', r: 'Solução', ro: true, so: 'edicao', t: 'textarea' }]}],
  preparar: f => ({ titulo: f.titulo, descricao: f.descricao, item_configuracao_id: f.item_configuracao_id || null, impacto: Number(f.impacto), urgencia: Number(f.urgencia), responsavel_id: f.responsavel_id || null }),
  acoes: [itsm('incidentes-ti', 'atender', { quando: (r: any) => r.status === 'ABERTO' }), itsm('incidentes-ti', 'resolver', { quando: (r: any) => ['ABERTO', 'EM_ATENDIMENTO'].includes(r.status), motivo: 'Solução aplicada' }),
    itsm('incidentes-ti', 'fechar', { quando: (r: any) => r.status === 'RESOLVIDO' }),
    { rotulo: 'Vincular a problema', caminho: (r: any) => `/administracao/incidentes-ti/${r.id}/acao`, quando: (r: any) => !r.problema_id, body: async () => ({ acao: 'vincular_problema', problema_id: Number(await pedirTexto('Id do problema')) }) },
    itsm('incidentes-ti', 'cancelar', { quando: (r: any) => ['ABERTO', 'EM_ATENDIMENTO'].includes(r.status), motivo: 'Motivo do cancelamento', perigo: true })],
}

const DEF_PRB: Def = {
  titulo: 'Problemas', base: '/administracao/problemas', semConsulta: true,
  colunas: [['numero', 'Nº'], ['titulo', 'Título'], ['incidentes', 'Incidentes', r => r.incidentes?.length], ['mudancas', 'Mudanças', r => r.mudancas?.map((m: any) => `${m.numero} (${rotulo(m.status)})`).join(', ')], ['status', 'Situação']],
  novo: () => ({ titulo: '', incidentes: [] }), editavel: r => !['RESOLVIDO', 'CANCELADO'].includes(r.status),
  secoes: [{ titulo: 'Problema', campos: [{ k: 'titulo', r: 'Título', req: true, span: 2 }, { k: 'responsavel_id', r: 'Responsável', t: 'usuario', span: 2 },
    { k: 'causa_raiz', r: 'Causa raiz', t: 'textarea' }, { k: 'solucao_contorno', r: 'Solução de contorno', t: 'textarea' }]}],
  preparar: f => ({ titulo: f.titulo, causa_raiz: f.causa_raiz || null, solucao_contorno: f.solucao_contorno || null, responsavel_id: f.responsavel_id || null, incidentes: [] }),
  acoes: [itsm('problemas', 'analisar', { quando: (r: any) => r.status === 'ABERTO' }), itsm('problemas', 'erro_conhecido', { quando: (r: any) => r.status === 'EM_ANALISE' }),
    itsm('problemas', 'resolver', { quando: (r: any) => ['EM_ANALISE', 'ERRO_CONHECIDO'].includes(r.status) }),
    itsm('problemas', 'cancelar', { quando: (r: any) => !['RESOLVIDO', 'CANCELADO'].includes(r.status), motivo: 'Motivo', perigo: true })],
}

const DEF_MUD: Def = {
  titulo: 'Mudanças', base: '/administracao/mudancas', semConsulta: true,
  descricao: 'Padrão: pré-aprovada (risco baixo). Normal: janela e rollback obrigatórios, aprovação por outra pessoa. Emergencial: rollback obrigatório, pode fugir da janela.',
  colunas: [['numero', 'Nº'], ['titulo', 'Título'], ['tipo', 'Tipo'], ['risco', 'Risco'], ['janela_inicio', 'Janela', r => dataHora(r.janela_inicio)], ['aprovador', 'Aprovador'], ['status', 'Situação']],
  filtros: [{ k: 'status', r: 'Situação', op: ['RASCUNHO', 'EM_APROVACAO', 'APROVADA', 'REPROVADA', 'IMPLANTADA', 'ENCERRADA', 'CANCELADA'] }],
  novo: () => ({ titulo: '', tipo: 'NORMAL', risco: 'MEDIO', plano_implantacao: '' }), editavel: r => ['RASCUNHO', 'REPROVADA'].includes(r.status),
  secoes: [{ titulo: 'Mudança', campos: [{ k: 'titulo', r: 'Título', req: true, span: 2 }, { k: 'tipo', r: 'Tipo', t: 'select', op: ['PADRAO', 'NORMAL', 'EMERGENCIAL'] }, { k: 'risco', r: 'Risco', t: 'select', op: ['BAIXO', 'MEDIO', 'ALTO'] },
    { k: 'problema_id', r: 'Problema (id)', t: 'number' }, { k: 'item_configuracao_id', r: 'Item de configuração (id)', t: 'number' }, { k: 'release_id', r: 'Release (id)', t: 'number' },
    { k: 'aprovador_id', r: 'Aprovador', t: 'usuario' }, { k: 'janela_inicio', r: 'Janela de', t: 'datetime' }, { k: 'janela_fim', r: 'até', t: 'datetime' },
    { k: 'plano_implantacao', r: 'Plano de implantação', t: 'textarea', req: true }, { k: 'plano_rollback', r: 'Plano de rollback', t: 'textarea' }, { k: 'resultado', r: 'Resultado', t: 'textarea', ro: true, so: 'edicao' }]}],
  preparar: f => ({ titulo: f.titulo, tipo: f.tipo, risco: f.risco, problema_id: f.problema_id || null, item_configuracao_id: f.item_configuracao_id || null, release_id: f.release_id || null,
    plano_implantacao: f.plano_implantacao, plano_rollback: f.plano_rollback || null, janela_inicio: f.janela_inicio || null, janela_fim: f.janela_fim || null, aprovador_id: f.aprovador_id || null }),
  acoes: [itsm('mudancas', 'submeter', { quando: (r: any) => r.status === 'RASCUNHO' }), itsm('mudancas', 'aprovar', { quando: (r: any) => r.status === 'EM_APROVACAO', motivo: 'Parecer' }),
    itsm('mudancas', 'reprovar', { quando: (r: any) => r.status === 'EM_APROVACAO', motivo: 'Justificativa', perigo: true }), itsm('mudancas', 'implantar', { quando: (r: any) => r.status === 'APROVADA', motivo: 'Resultado da implantação' }),
    itsm('mudancas', 'encerrar', { quando: (r: any) => r.status === 'IMPLANTADA', motivo: 'Revisão pós-implantação' }),
    itsm('mudancas', 'cancelar', { quando: (r: any) => !['IMPLANTADA', 'ENCERRADA', 'CANCELADA'].includes(r.status), motivo: 'Motivo', perigo: true })],
}

const DEF_IC: Def = {
  titulo: 'Itens de configuração (CMDB)', base: '/administracao/itens-configuracao', semConsulta: true,
  colunas: [['codigo', 'Código'], ['nome', 'Nome'], ['tipo', 'Tipo'], ['ambiente', 'Ambiente'], ['versao', 'Versão'], ['criticidade', 'Criticidade'], ['dependencias', 'Dependências'], ['incidentes_abertos', 'Incidentes abertos'], ['status', 'Situação']],
  novo: () => ({ codigo: '', nome: '', tipo: 'APLICACAO', ambiente: 'PRODUCAO', criticidade: 'MEDIA', status: 'ATIVO' }),
  secoes: [CTX(), { titulo: 'Item', campos: [{ k: 'codigo', r: 'Código', req: true }, { k: 'nome', r: 'Nome', req: true, span: 2 }, { k: 'tipo', r: 'Tipo', t: 'select', op: ['SERVIDOR', 'BANCO', 'APLICACAO', 'INTEGRACAO', 'CERTIFICADO', 'REDE'] },
    { k: 'versao', r: 'Versão' }, { k: 'criticidade', r: 'Criticidade', t: 'select', op: ['BAIXA', 'MEDIA', 'ALTA'] }, { k: 'status', r: 'Situação', t: 'select', op: ['ATIVO', 'MANUTENCAO', 'DESATIVADO'] },
    { k: 'responsavel', r: 'Responsável' }, { k: 'dependencias', r: 'Dependências (códigos separados por vírgula)', span: 4 }]}],
  preparar: f => ({ codigo: f.codigo, nome: f.nome, tipo: f.tipo, ambiente: f.ambiente, versao: f.versao || null, criticidade: f.criticidade, responsavel: f.responsavel || null, dependencias: f.dependencias || null, status: f.status }),
}

export const Itsm = () => <Abas abas={[['Incidentes de TI', <TelaCrud def={DEF_INC_TI} />], ['Problemas', <TelaCrud def={DEF_PRB} />], ['Mudanças', <TelaCrud def={DEF_MUD} />], ['Itens de configuração', <TelaCrud def={DEF_IC} />]]} />

// ---- Extensões e licenças ------------------------------------------------------------------------------------------

const DEF_EXT: Def = {
  titulo: 'Extensões e licenças', base: '/administracao/extensoes', semConsulta: true,
  descricao: 'Ativa só com versão do ERP compatível, licença válida (a chave é guardada como hash) e usuários dentro do limite; a rotina administracao_operacao expira licenças vencidas.',
  colunas: [['codigo', 'Código'], ['nome', 'Nome'], ['tipo', 'Tipo'], ['versao', 'Versão'], ['fornecedor', 'Fornecedor'], ['licenca_validade', 'Licença até', r => dataBR(r.licenca_validade)], ['dias_para_vencer', 'Dias'], ['status', 'Situação']],
  novo: () => ({ codigo: '', nome: '', tipo: 'INTEGRACAO', versao: '1.0.0', versao_minima_erp: '0.1.0', fornecedor: '', licenca_tipo: 'SUBSCRICAO' }),
  secoes: [{ titulo: 'Extensão', campos: [{ k: 'codigo', r: 'Código', req: true }, { k: 'nome', r: 'Nome', req: true, span: 2 }, { k: 'tipo', r: 'Tipo', t: 'select', op: ['MODULO', 'INTEGRACAO', 'RELATORIO', 'SCRIPT'] },
    { k: 'versao', r: 'Versão', req: true }, { k: 'versao_minima_erp', r: 'Versão mínima do ERP' }, { k: 'fornecedor', r: 'Fornecedor', req: true, span: 2 }, { k: 'hash_pacote', r: 'SHA-256 do pacote', span: 4 }]},
    { titulo: 'Licença', campos: [{ k: 'licenca_tipo', r: 'Tipo de licença', t: 'select', op: ['PERPETUA', 'SUBSCRICAO', 'GRATUITA'] }, { k: 'licenca_chave', r: 'Chave (vazio = manter)', t: 'password' },
      { k: 'licenca_validade', r: 'Validade', t: 'date' }, { k: 'usuarios_max', r: 'Usuários (máx.)', t: 'number' }, { k: 'observacao', r: 'Observação', t: 'textarea' }]}],
  preparar: f => ({ codigo: f.codigo, nome: f.nome, tipo: f.tipo, versao: f.versao, versao_minima_erp: f.versao_minima_erp, fornecedor: f.fornecedor, hash_pacote: f.hash_pacote || null,
    licenca_tipo: f.licenca_tipo, licenca_chave: f.licenca_chave || null, licenca_validade: f.licenca_validade || null, usuarios_max: f.usuarios_max || null, observacao: f.observacao || null }),
  acoes: [{ rotulo: 'Ativar', caminho: r => `/administracao/extensoes/${r.id}/ativar`, quando: r => r.status !== 'ATIVA' },
    { rotulo: 'Inativar', caminho: r => `/administracao/extensoes/${r.id}/inativar`, quando: r => r.status === 'ATIVA', motivo: 'Motivo', perigo: true }],
}
export const Extensoes = () => <TelaCrud def={DEF_EXT} />

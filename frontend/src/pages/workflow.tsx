import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR } from '../api'
import Modal from '../components/Modal'
import { rotuloCodigo } from '../rotulos'
import { Situacao } from '../components/FichaDominio'

type Tarefa = {
  tarefa_id: number; instancia_id: number; sequencia: number; etapa: string
  documento_tipo: string; documento_id: number; documento_numero: string | null; descricao: string
  valor: number; solicitante_id: number; estado_tarefa: string; estado_instancia: string
  prazo: string | null; vencida: boolean; delegada: boolean
  reivindicavel?: boolean; reivindicada_por_mim?: boolean // claude-2 — V10 pacote D
}

type Instancia = {
  id: number; processo_id: number; documento_tipo: string; documento_id: number
  documento_numero: string | null; descricao: string; valor: number; estado: string
  solicitante_id: number; sequencia_atual: number; aberta_em: string; encerrada_em: string | null
  motivo: string | null
  tarefas: { id: number; sequencia: number; descricao: string; estado: string; prazo: string | null
    aprovador_id: number | null; perfil_id: number | null; decidido_em: string | null
    decidido_por_id: number | null; por_delegacao_de_id: number | null; comentario: string | null }[]
  eventos: { id: number; data: string; estado_anterior: string | null; acao: string
    estado_posterior: string; usuario_id: number | null; motivo: string | null }[]
}

type Nivel = {
  sequencia: number; descricao: string; perfil_id: number | null; aprovador_id: number | null; chefe_area?: boolean
  valor_minimo: number; valor_limite: number | null; centro_custo_id: number | null
  natureza_id: number | null; sla_horas: number | null; ativo: boolean
}

type Processo = {
  id: number; codigo: string; versao: number; descricao: string; entidade: string
  exige_motivo_rejeicao: boolean; segregacao_solicitante: boolean; sla_horas_padrao: number
  escalonar_no_vencimento: boolean; ativo: boolean; niveis: Nivel[]
}

const ESTADO_CLASSE: Record<string, string> = {
  EM_APROVACAO: 'EM_APROVACAO', APROVADA: 'FATURADO', SEM_ALCADA: 'FATURADO',
  REJEITADA: 'CANCELADO', DEVOLVIDA: 'APROVADO', CANCELADA: 'CANCELADO',
}

const prazoBR = (v: string | null) => (v ? new Date(v).toLocaleString('pt-BR') : '—')

// ---- Central de tarefas ------------------------------------------------------------

export function Tarefas() {
  const [tarefas, setTarefas] = useState<Tarefa[]>([])
  const [painel, setPainel] = useState<any>(null)
  // claude-2 — V10 pacote E: pendências de outros módulos e tarefas avulsas (alerta do BI, formalização, PDI…)
  const [caixa, setCaixa] = useState<{ origem: string; tipo: string; ref: string; titulo: string; link: string | null; prazo: string | null; vencida: boolean; pendencia_id?: number }[]>([])
  const [todas, setTodas] = useState(false)
  const [abrindo, setAbrindo] = useState<number | null>(null)
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')

  const carregar = useCallback(() => {
    api<Tarefa[]>(`/workflow/tarefas?todas=${todas}`).then(setTarefas).catch(e => setErro(e.message))
    api('/workflow/painel').then(setPainel).catch(() => undefined)
    api<{ itens: any[] }>('/workflow/caixa').then(c => setCaixa(c.itens.filter(i => i.tipo !== 'APROVACAO'))).catch(() => undefined)
  }, [todas])

  useEffect(() => { carregar() }, [carregar])

  const acaoTarefa = async (id: number, acao: 'reivindicar' | 'liberar') => { // claude-2 — V10 pacote D (MEU-T02)
    try { setErro(''); await api(`/workflow/tarefas/${id}/${acao}`, { method: 'POST' }); carregar() } catch (e: any) { setErro(e.message); carregar() }
  }
  const escalonar = async () => {
    try {
      setErro(''); setOk('')
      const r = await api<any>('/workflow/escalonar', { method: 'POST' })
      setOk(`${r.processadas} etapa(s) vencida(s) processada(s)`)
      carregar()
    } catch (e: any) { setErro(e.message) }
  }

  return (
    <>
      <div className="topo">
        <h1>Central de tarefas</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={escalonar}>Escalonar vencidas</button>
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      {ok && <div className="ok">{ok}</div>}
      {painel && (
        <div className="cards">
          <div className="card kpi"><div className="rotulo">Minhas pendentes</div><div className="valor">{painel.minhas_pendentes}</div></div>
          <div className="card kpi alerta"><div className="rotulo">Vencidas</div><div className="valor">{painel.vencidas}</div></div>
          <div className="card kpi"><div className="rotulo">Recebidas por delegação</div><div className="valor">{painel.delegadas}</div></div>
          <div className="card kpi"><div className="rotulo">Em aprovação (empresa)</div>
            <div className="valor">{painel.instancias_por_estado?.EM_APROVACAO ?? 0}</div></div>
        </div>
      )}
      <div className="filtros">
        <label className="inline"><input type="checkbox" checked={todas} onChange={e => setTodas(e.target.checked)} />
          Mostrar também as já decididas</label>
      </div>
      <div className="tabela">
        <table>
          <thead><tr><th>Documento</th><th>Descrição</th><th className="num">Valor</th><th>Etapa</th>
            <th>Prazo</th><th>Situação</th><th></th></tr></thead>
          <tbody>
            {tarefas.map(t => (
              <tr key={t.tarefa_id} className={t.vencida ? 'vencido' : undefined}>
                <td>{t.documento_tipo} {t.documento_numero ?? t.documento_id}</td>
                <td>{t.descricao}</td>
                <td className="num">{brl(t.valor)}</td>
                <td>{t.sequencia}. {t.etapa}{t.delegada ? ' (delegada)' : ''}</td>
                <td>{prazoBR(t.prazo)}</td>
                <td><span className={`status ${ESTADO_CLASSE[t.estado_instancia] ?? ''}`}>{rotuloCodigo(t.estado_tarefa)}</span></td>
                <td className="acoes">
                  <button className="pequeno" onClick={() => setAbrindo(t.instancia_id)}>Abrir</button>
                  {t.reivindicavel && <button className="pequeno" onClick={() => acaoTarefa(t.tarefa_id, 'reivindicar')}>Reivindicar</button>}{/* claude-2 — V10 pacote D */}
                  {t.reivindicada_por_mim && <button className="pequeno" onClick={() => acaoTarefa(t.tarefa_id, 'liberar')}>Devolver à fila</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {tarefas.length === 0 && <div className="vazio">Nada aguardando você.</div>}
      </div>
      {caixa.length > 0 && (
        <>
          <h2>Outras pendências</h2>
          <div className="tabela">
            <table>
              <thead><tr><th>Origem</th><th>Pendência</th><th>Prazo</th><th></th></tr></thead>
              <tbody>
                {caixa.map(i => (
                  <tr key={i.ref} className={i.vencida ? 'vencido' : undefined}>
                    <td>{rotuloCodigo(i.origem.toUpperCase())}</td>
                    <td>{i.titulo}</td>
                    <td>{prazoBR(i.prazo)}</td>
                    <td className="acoes">
                      {i.link && <a className="pequeno" href={i.link}>Abrir</a>}
                      {i.pendencia_id && (
                        <button className="pequeno" onClick={async () => {
                          try { await api(`/workflow/pendencias/${i.pendencia_id}/concluir`, { method: 'POST', body: {} }); carregar() }
                          catch (e: any) { setErro(e.message) }
                        }}>Concluir</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      {abrindo && <DetalheInstancia id={abrindo} fechar={() => setAbrindo(null)} aoDecidir={carregar} />}
    </>
  )
}

function DetalheInstancia({ id, fechar, aoDecidir }: { id: number; fechar: () => void; aoDecidir: () => void }) {
  const [inst, setInst] = useState<Instancia | null>(null)
  const [comentario, setComentario] = useState('')
  const [erro, setErro] = useState('')

  const carregar = useCallback(() => {
    api<Instancia>(`/workflow/instancias/${id}`).then(setInst).catch(e => setErro(e.message))
  }, [id])
  useEffect(() => { carregar() }, [carregar])

  const decidir = async (decisao: string) => {
    const pendente = inst?.tarefas.find(t => t.estado === 'PENDENTE')
    if (!pendente) return
    try {
      setErro('')
      await api(`/workflow/tarefas/${pendente.id}/decidir`, { method: 'POST', body: { decisao, comentario: comentario || null } })
      carregar(); aoDecidir()
    } catch (e: any) { setErro(e.message) }
  }

  if (!inst) return <Modal titulo={`Instância ${id}`} onFechar={fechar}><div className="carregando">Carregando…</div></Modal>
  const pendente = inst.tarefas.find(t => t.estado === 'PENDENTE')

  return (
    <Modal titulo={`${inst.documento_tipo} ${inst.documento_numero ?? inst.documento_id} — ${inst.descricao}`}
      onFechar={fechar} largo>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">
        <span className={`status ${ESTADO_CLASSE[inst.estado] ?? ''}`}>{rotuloCodigo(inst.estado)}</span>{' '}
        valor {brl(inst.valor)} · aberta em {new Date(inst.aberta_em).toLocaleString('pt-BR')}
        {inst.motivo && <> · {inst.motivo}</>}
      </p>

      <h2>Etapas</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>#</th><th>Etapa</th><th>Situação</th><th>Prazo</th><th>Decidido em</th>
            <th>Comentário</th></tr></thead>
          <tbody>
            {inst.tarefas.map(t => (
              <tr key={t.id} className={t.estado === 'PENDENTE' ? 'selecionada' : undefined}>
                <td>{t.sequencia}</td><td>{t.descricao}</td><td>{t.estado}</td>
                <td>{prazoBR(t.prazo)}</td><td>{prazoBR(t.decidido_em)}</td>
                <td style={{ whiteSpace: 'normal' }}>{t.comentario ?? '—'}
                  {t.por_delegacao_de_id ? ` (por delegação de ${t.por_delegacao_de_id})` : ''}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2 style={{ marginTop: 16 }}>Histórico</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>Quando</th><th>Ação</th><th>De</th><th>Para</th><th>Quem</th><th>Motivo</th></tr></thead>
          <tbody>
            {inst.eventos.map(e => (
              <tr key={e.id}>
                <td>{new Date(e.data).toLocaleString('pt-BR')}</td><td>{e.acao}</td>
                <td>{e.estado_anterior ?? '—'}</td><td>{e.estado_posterior}</td>
                <td>{e.usuario_id ?? '—'}</td>
                <td style={{ whiteSpace: 'normal' }}>{e.motivo ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {pendente && (
        <>
          <label className="campo" style={{ marginTop: 16 }}>Comentário (obrigatório para rejeitar ou devolver)
            <textarea rows={2} value={comentario} onChange={e => setComentario(e.target.value)} />
          </label>
          <div className="botoes">
            <button onClick={() => decidir('DEVOLVER')}>Devolver</button>
            <button className="perigo" onClick={() => decidir('REJEITAR')}>Rejeitar</button>
            <button className="primario" onClick={() => decidir('APROVAR')}>Aprovar etapa {pendente.sequencia}</button>
          </div>
        </>
      )}
    </Modal>
  )
}

// ---- Processos e alçadas -----------------------------------------------------------

const NIVEL_VAZIO: Nivel = {
  sequencia: 1, descricao: '', perfil_id: null, aprovador_id: null, chefe_area: false, valor_minimo: 0,
  valor_limite: null, centro_custo_id: null, natureza_id: null, sla_horas: null, ativo: true,
}

export function Processos() {
  const [processos, setProcessos] = useState<Processo[]>([])
  const [editando, setEditando] = useState<Processo | null>(null)
  const [simulacao, setSimulacao] = useState<any>(null)
  const [valorSimulado, setValorSimulado] = useState('1000')
  const [erro, setErro] = useState('')

  const carregar = useCallback(() => {
    api<Processo[]>('/workflow/processos').then(setProcessos).catch(e => setErro(e.message))
  }, [])
  useEffect(() => { carregar() }, [carregar])

  const novo = (): Processo => ({
    id: 0, codigo: '', versao: 1, descricao: '', entidade: 'SOLICITACAO', exige_motivo_rejeicao: true,
    segregacao_solicitante: true, sla_horas_padrao: 48, escalonar_no_vencimento: true, ativo: true,
    niveis: [{ ...NIVEL_VAZIO }],
  })

  const salvar = async () => {
    if (!editando) return
    const corpo = { ...editando, niveis: editando.niveis }
    try {
      setErro('')
      if (editando.id) await api(`/workflow/processos/${editando.id}`, { method: 'PUT', body: corpo })
      else await api('/workflow/processos', { body: corpo })
      setEditando(null); carregar()
    } catch (e: any) { setErro(e.message) }
  }

  const simular = async (codigo: string) => {
    try {
      setErro('')
      setSimulacao(await api('/workflow/simular', { body: { codigo_processo: codigo, valor: Number(valorSimulado) } }))
    } catch (e: any) { setErro(e.message) }
  }

  const alterarNivel = (i: number, campo: keyof Nivel, valor: any) => {
    if (!editando) return
    const niveis = editando.niveis.map((n, idx) => (idx === i ? { ...n, [campo]: valor } : n))
    setEditando({ ...editando, niveis })
  }

  return (
    <>
      <div className="topo">
        <h1>Processos e alçadas</h1>
        <button className="primario" onClick={() => setEditando(novo())}>Novo processo</button>
      </div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">
        As alçadas valem para a coligada atual. O valor do documento escolhe os níveis; a sequência é a ordem
        da liberação. Sem nível aplicável, a solicitação é liberada e o motivo fica registrado.
      </p>
      <div className="filtros">
        <label>Simular valor<input value={valorSimulado} onChange={e => setValorSimulado(e.target.value)} /></label>
      </div>
      <div className="tabela">
        <table>
          <thead><tr><th>Código</th><th>Versão</th><th>Descrição</th><th>Entidade</th><th>SLA</th>
            <th className="num">Níveis</th><th>Segregação</th><th>Ativo</th><th></th></tr></thead>
          <tbody>
            {processos.map(p => (
              <tr key={p.id}>
                <td>{p.codigo}</td><td>{p.versao}</td><td>{p.descricao}</td><td>{p.entidade}</td>
                <td>{p.sla_horas_padrao}h</td><td className="num">{p.niveis.length}</td>
                <td>{p.segregacao_solicitante ? 'sim' : 'não'}</td><td>{p.ativo ? 'sim' : 'não'}</td>
                <td className="acoes">
                  <button className="pequeno" onClick={() => simular(p.codigo)}>Simular</button>
                  <button className="pequeno" onClick={() => setEditando(p)}>Editar</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {processos.length === 0 && <div className="vazio">Nenhum processo cadastrado.</div>}
      </div>

      {simulacao && (
        <div className="card" style={{ marginTop: 12 }}>
          <strong>Simulação de {simulacao.processo} para {brl(simulacao.valor)}</strong>
          <p className="muted">{simulacao.resultado}</p>
          <div className="tabela">
            <table>
              <thead><tr><th>#</th><th>Etapa</th><th className="num">A partir de</th><th>SLA</th></tr></thead>
              <tbody>{simulacao.niveis.map((n: any) => (
                <tr key={n.sequencia}><td>{n.sequencia}</td><td>{n.descricao}</td>
                  <td className="num">{brl(n.valor_minimo)}</td><td>{n.sla_horas}h</td></tr>))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {editando && (
        <Modal titulo={editando.id ? `Processo ${editando.codigo}` : 'Novo processo'}
          onFechar={() => setEditando(null)} largo>
          <div className="form">
            <label className="span1">Código
              <input value={editando.codigo} onChange={e => setEditando({ ...editando, codigo: e.target.value.toUpperCase() })} />
            </label>
            <label className="span1">Versão
              <input type="number" min={1} value={editando.versao}
                onChange={e => setEditando({ ...editando, versao: Number(e.target.value) })} />
            </label>
            <label className="span2">Descrição
              <input value={editando.descricao} onChange={e => setEditando({ ...editando, descricao: e.target.value })} />
            </label>
            <label className="span1">Entidade
              <input value={editando.entidade} onChange={e => setEditando({ ...editando, entidade: e.target.value.toUpperCase() })} />
            </label>
            <label className="span1">SLA padrão (horas)
              <input type="number" min={1} value={editando.sla_horas_padrao}
                onChange={e => setEditando({ ...editando, sla_horas_padrao: Number(e.target.value) })} />
            </label>
            <label className="span1 check"><input type="checkbox" checked={editando.segregacao_solicitante}
              onChange={e => setEditando({ ...editando, segregacao_solicitante: e.target.checked })} />
              Solicitante não aprova</label>
            <label className="span1 check"><input type="checkbox" checked={editando.escalonar_no_vencimento}
              onChange={e => setEditando({ ...editando, escalonar_no_vencimento: e.target.checked })} />
              Escalonar no vencimento</label>
          </div>

          <h2 style={{ marginTop: 16 }}>Níveis de alçada</h2>
          <div className="tabela">
            <table>
              <thead><tr><th>#</th><th>Descrição</th><th>Chefe da área</th><th>Aprovador (id)</th><th>Perfil (id)</th>
                <th className="num">A partir de</th><th className="num">SLA (h)</th><th></th></tr></thead>
              <tbody>
                {editando.niveis.map((n, i) => (
                  <tr key={i}>
                    <td><input style={{ width: 50 }} type="number" min={1} value={n.sequencia}
                      onChange={e => alterarNivel(i, 'sequencia', Number(e.target.value))} /></td>
                    <td><input value={n.descricao} onChange={e => alterarNivel(i, 'descricao', e.target.value)} /></td>
                    <td><label className="check" title="O aprovador é o chefe da área de quem pede, pelo organograma (o substituto quando o chefe falta)">
                      <input type="checkbox" checked={!!n.chefe_area} onChange={e => alterarNivel(i, 'chefe_area', e.target.checked)} /> organograma</label></td>
                    <td><input style={{ width: 90 }} type="number" value={n.aprovador_id ?? ''}
                      onChange={e => alterarNivel(i, 'aprovador_id', e.target.value ? Number(e.target.value) : null)} /></td>
                    <td><input style={{ width: 90 }} type="number" value={n.perfil_id ?? ''}
                      onChange={e => alterarNivel(i, 'perfil_id', e.target.value ? Number(e.target.value) : null)} /></td>
                    <td><input style={{ width: 110 }} type="number" value={n.valor_minimo}
                      onChange={e => alterarNivel(i, 'valor_minimo', Number(e.target.value))} /></td>
                    <td><input style={{ width: 80 }} type="number" value={n.sla_horas ?? ''}
                      onChange={e => alterarNivel(i, 'sla_horas', e.target.value ? Number(e.target.value) : null)} /></td>
                    <td className="acoes"><button className="pequeno perigo"
                      onClick={() => setEditando({ ...editando, niveis: editando.niveis.filter((_, idx) => idx !== i) })}>
                      Remover</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="botoes">
            <button onClick={() => setEditando({ ...editando,
              niveis: [...editando.niveis, { ...NIVEL_VAZIO, sequencia: editando.niveis.length + 1 }] })}>
              Adicionar nível</button>
            <button className="primario" onClick={salvar}>Salvar</button>
          </div>
        </Modal>
      )}
    </>
  )
}

// ---- Delegações --------------------------------------------------------------------

export function Delegacoes() {
  const [lista, setLista] = useState<any[]>([])
  const [usuarios, setUsuarios] = useState<any[]>([])
  const [editando, setEditando] = useState<any | null>(null)
  const [revogar, setRevogar] = useState<any | null>(null)
  const [erro, setErro] = useState('')

  const carregar = useCallback(() => {
    api<any[]>('/workflow/delegacoes').then(setLista).catch(e => setErro(e.message))
  }, [])
  useEffect(() => { carregar(); api<any[]>('/usuarios').then(setUsuarios).catch(() => setUsuarios([])) }, [carregar])
  const nome = (id: number | null) => usuarios.find(u => u.id === id)?.nome ?? (id ? `#${id}` : '—')

  const tentarAcao = async (fn: () => Promise<unknown>) => {
    try { setErro(''); await fn(); carregar(); return true } catch (e: any) { setErro(e.message); return false }
  }
  const salvar = async () => {
    if (await tentarAcao(() => editando.id ? api(`/workflow/delegacoes/${editando.id}`, { method: 'PUT', body: editando }) : api('/workflow/delegacoes', { body: editando }))) setEditando(null)
  }

  return (
    <>
      <div className="topo">
        <h1>Delegação de aprovação</h1>
        <button className="primario" onClick={() => setEditando({
          usuario_origem_id: '', substituto_id: '', inicio: '', fim: '', limite_valor: '',
          justificativa: '', ativa: true })}>Nova delegação</button>
      </div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">
        O substituto decide no lugar do titular dentro do período e do limite de valor, e a decisão fica registrada como feita por
        delegação. O limite não passa da alçada do titular; ninguém cria a própria delegação; quando outra pessoa cadastra, o titular (ou
        quem aprova delegações) ativa. Delegação que vigorou não é excluída: é revogada e fica no histórico.
      </p>
      <div className="tabela">
        <table>
          <thead><tr><th>Titular</th><th>Substituto</th><th>De</th><th>Até</th><th className="num">Limite</th>
            <th>Justificativa</th><th>Situação</th><th></th></tr></thead>
          <tbody>
            {lista.map(d => (
              <tr key={d.id}>
                <td>{nome(d.usuario_origem_id)}</td><td>{nome(d.substituto_id)}</td><td>{dataBR(d.inicio)}</td><td>{dataBR(d.fim)}</td>
                <td className="num">{d.limite_valor ? brl(d.limite_valor) : 'sem limite'}</td>
                <td style={{ whiteSpace: 'normal' }}>{d.justificativa}{d.motivo_revogacao && <div className="muted">Revogada por {nome(d.revogada_por_id)}: {d.motivo_revogacao}</div>}</td>
                <td><Situacao s={d.estado ?? (d.ativa ? 'ATIVA' : 'INATIVA')} />{d.aprovada_por_id && <div className="muted">aprovada por {nome(d.aprovada_por_id)}</div>}</td>
                <td className="acoes">
                  {d.estado !== 'REVOGADA' && <button className="pequeno" onClick={() => setEditando(d)}>Editar</button>}
                  {d.estado === 'PROPOSTA' && <button className="pequeno primario" onClick={() => tentarAcao(() => api(`/workflow/delegacoes/${d.id}/aprovar`, { method: 'POST' }))}>Aprovar</button>}
                  {d.estado !== 'REVOGADA' && <button className="pequeno perigo" onClick={() => setRevogar({ id: d.id, motivo: '' })}>Revogar</button>}
                  {d.estado === 'PROPOSTA' && !d.aprovada_por_id && <button className="pequeno perigo" onClick={() => tentarAcao(() => api(`/workflow/delegacoes/${d.id}`, { method: 'DELETE' }))}>Excluir</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {lista.length === 0 && <div className="vazio">Nenhuma delegação.</div>}
      </div>

      {revogar && <Modal titulo="Revogar delegação" onFechar={() => setRevogar(null)}>
        <div className="form"><label className="span4">Motivo<textarea rows={2} value={revogar.motivo} onChange={e => setRevogar({ ...revogar, motivo: e.target.value })} /></label></div>
        <div className="botoes"><button className="primario" onClick={async () => { if (await tentarAcao(() => api(`/workflow/delegacoes/${revogar.id}/revogar`, { body: { motivo: revogar.motivo } }))) setRevogar(null) }}>Revogar</button></div>
      </Modal>}

      {editando && (
        <Modal titulo="Delegação" onFechar={() => setEditando(null)}>
          <div className="form">
            <label className="span2">Titular
              <select value={editando.usuario_origem_id} onChange={e => setEditando({ ...editando, usuario_origem_id: Number(e.target.value) })}>
                <option value="">—</option>{usuarios.filter(u => u.ativo !== false).map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></label>
            <label className="span2">Substituto
              <select value={editando.substituto_id} onChange={e => setEditando({ ...editando, substituto_id: Number(e.target.value) })}>
                <option value="">—</option>{usuarios.filter(u => u.ativo !== false && u.id !== editando.usuario_origem_id).map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></label>
            <label className="span1">Início
              <input type="date" value={editando.inicio} onChange={e => setEditando({ ...editando, inicio: e.target.value })} /></label>
            <label className="span1">Fim
              <input type="date" value={editando.fim} onChange={e => setEditando({ ...editando, fim: e.target.value })} /></label>
            <label className="span2">Limite de valor (vazio = sem limite, só para quem não tem teto de alçada)
              <input type="number" value={editando.limite_valor ?? ''}
                onChange={e => setEditando({ ...editando, limite_valor: e.target.value ? Number(e.target.value) : null })} /></label>
            <label className="span4">Justificativa
              <textarea rows={2} value={editando.justificativa}
                onChange={e => setEditando({ ...editando, justificativa: e.target.value })} /></label>
          </div>
          <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button></div>
        </Modal>
      )}
    </>
  )
}

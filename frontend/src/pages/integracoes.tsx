import { useCallback, useEffect, useState } from 'react'
import { api, num } from '../api'
import Modal from '../components/Modal'

type Sistema = { id: number; codigo: string; nome: string; tipo: string; responsavel: string | null; ativo: boolean }
type Chave = {
  id: number; sistema_id: number; nome: string; prefixo: string; escopos: string; ip_allowlist: string | null
  vigencia_inicio: string | null; vigencia_fim: string | null; limite_por_minuto: number
  ultimo_uso: string | null; ativa: boolean; revogada_em: string | null
}
type Operacao = {
  id: number; sistema_id: number; tipo: string; idempotency_key: string; external_id: string | null
  correlation_id: string; estado: string; documento_tipo: string | null; documento_ids: string | null
  resultado: string | null; erro: string | null; tentativas: number; duracao_ms: number | null
  recebida_em: string; concluida_em: string | null
}

const ESTADO_CLASSE: Record<string, string> = {
  CONCLUIDA: 'FATURADO', PENDENTE: 'APROVADO', RECEBIDA: 'EM_APROVACAO',
  REJEITADA: 'CANCELADO', CONFLITO: 'CANCELADO', ERRO: 'CANCELADO',
}
const quando = (v: string | null) => (v ? new Date(v).toLocaleString('pt-BR') : '—')

export function Sistemas() {
  const [sistemas, setSistemas] = useState<Sistema[]>([])
  const [chaves, setChaves] = useState<Chave[]>([])
  const [editando, setEditando] = useState<any | null>(null)
  const [novaChave, setNovaChave] = useState<any | null>(null)
  const [credencial, setCredencial] = useState('')
  const [erro, setErro] = useState('')

  const carregar = useCallback(() => {
    api<Sistema[]>('/integracoes/sistemas').then(setSistemas).catch(e => setErro(e.message))
    api<Chave[]>('/integracoes/chaves').then(setChaves).catch(() => undefined)
  }, [])
  useEffect(() => { carregar() }, [carregar])

  const salvar = async () => {
    try {
      setErro('')
      if (editando.id) await api(`/integracoes/sistemas/${editando.id}`, { method: 'PUT', body: editando })
      else await api('/integracoes/sistemas', { body: editando })
      setEditando(null); carregar()
    } catch (e: any) { setErro(e.message) }
  }

  const gerarChave = async () => {
    try {
      setErro('')
      const r = await api<any>('/integracoes/chaves', { body: {
        ...novaChave, escopos: String(novaChave.escopos).split(',').map((s: string) => s.trim()).filter(Boolean) } })
      setCredencial(r.credencial)
      setNovaChave(null)
      carregar()
    } catch (e: any) { setErro(e.message) }
  }

  const revogar = async (id: number) => {
    try { await api(`/integracoes/chaves/${id}/revogar`, { method: 'POST' }); carregar() } catch (e: any) { setErro(e.message) }
  }

  return (
    <>
      <div className="topo">
        <h1>Sistemas externos e credenciais</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => setEditando({ codigo: '', nome: '', tipo: 'OUTRO', responsavel: '', ativo: true })}>
            Novo sistema</button>
          <button className="primario" disabled={!sistemas.length}
            onClick={() => setNovaChave({ sistema_id: sistemas[0]?.id, nome: '', escopos: '*', limite_por_minuto: 120 })}>
            Gerar credencial</button>
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      {credencial && (
        <div className="aviso">
          <strong>Credencial gerada — copie agora.</strong> O ERP guarda apenas o hash; esta é a única vez que
          ela aparece.
          <pre className="sql" style={{ marginTop: 8 }}>{credencial}</pre>
          <button className="pequeno" onClick={() => setCredencial('')}>Entendi, ocultar</button>
        </div>
      )}

      <h2>Sistemas</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>Código</th><th>Nome</th><th>Tipo</th><th>Responsável</th><th>Ativo</th><th></th></tr></thead>
          <tbody>
            {sistemas.map(s => (
              <tr key={s.id}>
                <td>{s.codigo}</td><td>{s.nome}</td><td>{s.tipo}</td><td>{s.responsavel ?? '—'}</td>
                <td>{s.ativo ? 'sim' : 'não'}</td>
                <td className="acoes"><button className="pequeno" onClick={() => setEditando(s)}>Editar</button></td>
              </tr>
            ))}
          </tbody>
        </table>
        {sistemas.length === 0 && <div className="vazio">Nenhum sistema conectado.</div>}
      </div>

      <h2 style={{ marginTop: 20 }}>Credenciais de API</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>Sistema</th><th>Nome</th><th>Prefixo</th><th>Escopos</th><th>Vigência</th>
            <th>Último uso</th><th>Situação</th><th></th></tr></thead>
          <tbody>
            {chaves.map(c => (
              <tr key={c.id}>
                <td>{sistemas.find(s => s.id === c.sistema_id)?.codigo ?? c.sistema_id}</td>
                <td>{c.nome}</td><td><code>{c.prefixo}</code></td>
                <td style={{ whiteSpace: 'normal' }}>{c.escopos}</td>
                <td>{c.vigencia_inicio ?? '—'} a {c.vigencia_fim ?? '—'}</td>
                <td>{quando(c.ultimo_uso)}</td>
                <td><span className={`status ${c.ativa ? 'FATURADO' : 'CANCELADO'}`}>
                  {c.ativa ? 'ativa' : 'revogada'}</span></td>
                <td className="acoes">{c.ativa &&
                  <button className="pequeno perigo" onClick={() => revogar(c.id)}>Revogar</button>}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {chaves.length === 0 && <div className="vazio">Nenhuma credencial emitida.</div>}
      </div>

      {editando && (
        <Modal titulo={editando.id ? 'Sistema externo' : 'Novo sistema externo'} onFechar={() => setEditando(null)}>
          <div className="form">
            <label className="span2">Código
              <input value={editando.codigo} onChange={e => setEditando({ ...editando, codigo: e.target.value })} /></label>
            <label className="span2">Nome
              <input value={editando.nome} onChange={e => setEditando({ ...editando, nome: e.target.value })} /></label>
            <label className="span2">Tipo
              <select value={editando.tipo} onChange={e => setEditando({ ...editando, tipo: e.target.value })}>
                {['ERP', 'CRM', 'FISCAL', 'RH', 'BANCO', 'OUTRO'].map(t => <option key={t}>{t}</option>)}
              </select></label>
            <label className="span2">Responsável
              <input value={editando.responsavel ?? ''}
                onChange={e => setEditando({ ...editando, responsavel: e.target.value })} /></label>
            <label className="span4 check"><input type="checkbox" checked={editando.ativo}
              onChange={e => setEditando({ ...editando, ativo: e.target.checked })} /> Ativo</label>
          </div>
          <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button></div>
        </Modal>
      )}

      {novaChave && (
        <Modal titulo="Gerar credencial de API" onFechar={() => setNovaChave(null)}>
          <div className="form">
            <label className="span2">Sistema
              <select value={novaChave.sistema_id}
                onChange={e => setNovaChave({ ...novaChave, sistema_id: Number(e.target.value) })}>
                {sistemas.map(s => <option key={s.id} value={s.id}>{s.codigo} — {s.nome}</option>)}
              </select></label>
            <label className="span2">Nome da credencial
              <input value={novaChave.nome} onChange={e => setNovaChave({ ...novaChave, nome: e.target.value })} /></label>
            <label className="span4">Escopos (separados por vírgula, ou *)
              <input value={novaChave.escopos}
                onChange={e => setNovaChave({ ...novaChave, escopos: e.target.value })} />
            </label>
            <label className="span2">Vigência de
              <input type="date" value={novaChave.vigencia_inicio ?? ''}
                onChange={e => setNovaChave({ ...novaChave, vigencia_inicio: e.target.value || null })} /></label>
            <label className="span2">até
              <input type="date" value={novaChave.vigencia_fim ?? ''}
                onChange={e => setNovaChave({ ...novaChave, vigencia_fim: e.target.value || null })} /></label>
            <label className="span2">IPs autorizados (opcional)
              <input value={novaChave.ip_allowlist ?? ''}
                onChange={e => setNovaChave({ ...novaChave, ip_allowlist: e.target.value || null })} /></label>
            <label className="span2">Limite por minuto
              <input type="number" value={novaChave.limite_por_minuto}
                onChange={e => setNovaChave({ ...novaChave, limite_por_minuto: Number(e.target.value) })} /></label>
          </div>
          <p className="muted">
            Escopos disponíveis: <code>financeiro.titulos.pagar</code>, <code>financeiro.titulos.receber</code>,
            <code> compras.requisicoes</code>.
          </p>
          <div className="botoes"><button className="primario" onClick={gerarChave}>Gerar</button></div>
        </Modal>
      )}
    </>
  )
}

export function Monitor() {
  const [monitor, setMonitor] = useState<any>(null)
  const [operacoes, setOperacoes] = useState<Operacao[]>([])
  const [eventos, setEventos] = useState<any[]>([])
  const [estado, setEstado] = useState('')
  const [detalhe, setDetalhe] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')

  const carregar = useCallback(() => {
    api('/integracoes/monitor').then(setMonitor).catch(e => setErro(e.message))
    api<Operacao[]>(`/integracoes/operacoes${estado ? `?estado=${estado}` : ''}`).then(setOperacoes)
      .catch(e => setErro(e.message))
    api<any[]>('/integracoes/eventos').then(setEventos).catch(() => undefined)
  }, [estado])
  useEffect(() => { carregar() }, [carregar])

  const acao = async (caminho: string, mensagem: string) => {
    try {
      setErro(''); setOk('')
      const r = await api<any>(caminho, { method: 'POST' })
      setOk(`${mensagem}: ${JSON.stringify(r)}`)
      carregar()
    } catch (e: any) { setErro(e.message) }
  }

  return (
    <>
      <div className="topo">
        <h1>Monitor de integrações</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => acao('/integracoes/eventos/entregar', 'Fila processada')}>Entregar eventos</button>
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      {ok && <div className="ok">{ok}</div>}
      {monitor && (
        <div className="cards">
          <div className="card kpi"><div className="rotulo">Requisições (7 dias)</div><div className="valor">{num(monitor.volume_requisicoes, 0)}</div></div>
          <div className="card kpi fechado"><div className="rotulo">Concluídas</div><div className="valor">{num(monitor.sucessos, 0)}</div></div>
          <div className="card kpi alerta"><div className="rotulo">Erros</div><div className="valor">{num(monitor.erros, 0)}</div></div>
          <div className="card kpi"><div className="rotulo">Sem confirmação</div><div className="valor">{num(monitor.pendentes_sem_confirmacao, 0)}</div></div>
          <div className="card kpi"><div className="rotulo">Latência p95</div><div className="valor">{monitor.latencia_p95_ms ?? '—'} ms</div></div>
          <div className="card kpi"><div className="rotulo">Fila / dead-letter</div><div className="valor">{monitor.fila_eventos} / {monitor.dead_letter}</div></div>
        </div>
      )}

      <div className="filtros">
        <label>Estado
          <select value={estado} onChange={e => setEstado(e.target.value)}>
            <option value="">Todos</option>
            {['RECEBIDA', 'CONCLUIDA', 'PENDENTE', 'REJEITADA', 'CONFLITO', 'ERRO'].map(e => <option key={e}>{e}</option>)}
          </select>
        </label>
      </div>

      <h2>Operações recebidas</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>#</th><th>Tipo</th><th>ID externo</th><th>Idempotência</th><th>Estado</th>
            <th>Documento</th><th className="num">ms</th><th>Recebida</th><th></th></tr></thead>
          <tbody>
            {operacoes.map(o => (
              <tr key={o.id}>
                <td>{o.id}</td><td>{o.tipo}</td><td>{o.external_id ?? '—'}</td>
                <td><code>{o.idempotency_key}</code></td>
                <td><span className={`status ${ESTADO_CLASSE[o.estado] ?? ''}`}>{o.estado}</span></td>
                <td>{o.documento_tipo ? `${o.documento_tipo} ${o.documento_ids ?? ''}` : '—'}</td>
                <td className="num">{o.duracao_ms ?? '—'}</td>
                <td>{quando(o.recebida_em)}</td>
                <td className="acoes">
                  <button className="pequeno" onClick={() => api(`/integracoes/operacoes/${o.id}`).then(setDetalhe)}>
                    Ver</button>
                  {['PENDENTE', 'ERRO', 'REJEITADA'].includes(o.estado) && (
                    <button className="pequeno primario"
                      onClick={() => acao(`/integracoes/operacoes/${o.id}/reprocessar`, 'Reprocessada')}>
                      Reprocessar</button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {operacoes.length === 0 && <div className="vazio">Nenhuma operação recebida.</div>}
      </div>

      <h2 style={{ marginTop: 20 }}>Fila de eventos (outbox)</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>#</th><th>Tipo</th><th>Agregado</th><th>Estado</th><th className="num">Tentativas</th>
            <th>Próxima</th><th>Última resposta</th><th></th></tr></thead>
          <tbody>
            {eventos.map(e => (
              <tr key={e.id}>
                <td>{e.id}</td><td>{e.tipo}</td><td>{e.chave_agregado}</td>
                <td><span className={`status ${e.estado === 'ENTREGUE' ? 'FATURADO' : e.estado === 'DESCARTADO' ? 'CANCELADO' : 'EM_APROVACAO'}`}>
                  {e.estado}</span></td>
                <td className="num">{e.tentativas}</td><td>{quando(e.proxima_tentativa)}</td>
                <td style={{ whiteSpace: 'normal' }}>{e.ultima_resposta ?? '—'}</td>
                <td className="acoes">{e.estado !== 'ENTREGUE' && (
                  <button className="pequeno" onClick={() => acao(`/integracoes/eventos/${e.id}/reenfileirar`, 'Reenfileirado')}>
                    Reenfileirar</button>)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {eventos.length === 0 && <div className="vazio">Fila vazia.</div>}
      </div>

      {detalhe && (
        <Modal titulo={`Operação ${detalhe.id} — ${detalhe.tipo}`} onFechar={() => setDetalhe(null)} largo>
          <p className="muted">
            correlação <code>{detalhe.correlation_id}</code> · estado {detalhe.estado} ·
            {detalhe.tentativas} tentativa(s){detalhe.erro && <> · <span className="vencido">{detalhe.erro}</span></>}
          </p>
          <pre className="sql">{JSON.stringify(detalhe.payload, null, 2)}</pre>
        </Modal>
      )}
    </>
  )
}

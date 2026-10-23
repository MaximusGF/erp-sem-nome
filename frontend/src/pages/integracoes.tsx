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

  const rotacionar = async (id: number) => {
    const dias = prompt('Dias em que a credencial antiga continua valendo', '7')
    if (dias === null) return
    try {
      const r = await api<any>(`/integracoes/chaves/${id}/rotacionar`, { body: { dias_transicao: Number(dias) } })
      setCredencial(r.credencial); carregar()
    } catch (e: any) { setErro(e.message) }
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
                <td className="acoes">{c.ativa && <>
                  <button className="pequeno" onClick={() => rotacionar(c.id)}>Rotacionar</button>
                  <button className="pequeno perigo" onClick={() => revogar(c.id)}>Revogar</button></>}</td>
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

// ---- Catálogo de APIs, versões e teste de contrato (ERP-0328, 0339, 0341) ----------------

export function CatalogoApis() {
  const [rotas, setRotas] = useState<any[]>([])
  const [teste, setTeste] = useState<any | null>(null)
  const [resultado, setResultado] = useState<any | null>(null)
  const [versao, setVersao] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/integracoes/catalogo').then(setRotas).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const testar = async () => {
    try {
      setErro('')
      setResultado(await api('/integracoes/contratos/testar', { body: { metodo: teste.metodo, rota: teste.rota, payload: JSON.parse(teste.payload || '{}') } }))
    } catch (e: any) { setErro(e.message) }
  }
  return (
    <>
      <div className="topo"><h1>Catálogo de APIs</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Rotas da API pública com versão, estado, escopo exigido e contrato. Rota depreciada responde com os
        cabeçalhos <code>Deprecation</code> e <code>Sunset</code>; desativada responde 410. Cada credencial tem cota por minuto
        (<code>X-RateLimit-*</code>, 429 ao exceder). O teste de contrato confere o corpo sem executar nada.</p>
      <div className="tabela">
        <table>
          <thead><tr><th>Método</th><th>Rota</th><th>Versão</th><th>Estado</th><th>Escopo</th><th>Autenticação</th><th>Descrição</th><th></th></tr></thead>
          <tbody>
            {rotas.map(r => (
              <tr key={r.metodo + r.rota}><td><code>{r.metodo}</code></td><td><code>{r.rota}</code></td><td>{r.versao}</td>
                <td><span className={`status ${r.estado === 'ATIVA' ? 'FATURADO' : r.estado === 'DEPRECIADA' ? 'PARCIAL' : 'CANCELADO'}`}>{r.estado}</span>
                  {r.desligar_em && <div className="muted">desliga {r.desligar_em}</div>}</td>
                <td>{r.escopo ?? '—'}</td><td>{r.autenticacao}</td><td style={{ whiteSpace: 'normal' }}>{r.descricao}
                  {r.contrato && <div className="muted">obrigatórios: {r.contrato.obrigatorios.join(', ')}</div>}</td>
                <td className="acoes">
                  {r.contrato && <button className="pequeno" onClick={() => { setResultado(null); setTeste({ metodo: r.metodo, rota: r.rota, payload: '{\n}' }) }}>Testar contrato</button>}
                  <button className="pequeno" onClick={() => setVersao({ metodo: r.metodo, rota: r.rota, estado: r.estado, desligar_em: r.desligar_em ?? '', substituta: r.substituta ?? '' })}>Versão</button>
                </td></tr>
            ))}
          </tbody>
        </table>
      </div>
      {teste && (
        <Modal titulo={`Testar ${teste.metodo} ${teste.rota}`} onFechar={() => setTeste(null)} largo>
          <textarea rows={14} style={{ width: '100%', fontFamily: 'monospace' }} value={teste.payload}
            onChange={e => setTeste({ ...teste, payload: e.target.value })} />
          <div className="botoes"><button className="primario" onClick={testar}>Validar</button></div>
          {resultado && (resultado.valido
            ? <div className="ok">Corpo válido para o contrato{resultado.escopo_exigido ? `; escopo exigido: ${resultado.escopo_exigido}` : ''}.</div>
            : <div className="erro">{resultado.erros.map((e: any) => <div key={e.campo + e.erro}><code>{e.campo}</code>: {e.erro}</div>)}</div>)}
        </Modal>
      )}
      {versao && (
        <Modal titulo={`Versão de ${versao.metodo} ${versao.rota}`} onFechar={() => setVersao(null)} estreito>
          <div className="form">
            <label className="span2">Estado<select value={versao.estado} onChange={e => setVersao({ ...versao, estado: e.target.value })}>
              <option>ATIVA</option><option>DEPRECIADA</option><option>DESATIVADA</option></select></label>
            <label className="span2">Desligar em<input type="date" value={versao.desligar_em} onChange={e => setVersao({ ...versao, desligar_em: e.target.value })} /></label>
            <label className="span4">Rota substituta<input value={versao.substituta} onChange={e => setVersao({ ...versao, substituta: e.target.value })} /></label>
          </div>
          <div className="botoes"><button className="primario" onClick={async () => {
            try {
              await api('/integracoes/catalogo/versao', { method: 'PUT', body: { ...versao, desligar_em: versao.desligar_em || null, substituta: versao.substituta || null } })
              setVersao(null); carregar()
            } catch (e: any) { setErro(e.message) }
          }}>Salvar</button></div>
        </Modal>
      )}
    </>
  )
}

// ---- Mapeamentos e transformações (ERP-0333) --------------------------------------------

const ENTIDADES = ['TITULO_PAGAR', 'TITULO_RECEBER', 'SOLICITACAO_PAGAMENTO', 'REQUISICAO']
const TRANSFORMACOES = ['NENHUMA', 'MAIUSCULA', 'MINUSCULA', 'DIGITOS', 'DATA_BR', 'DECIMAL_BR', 'FIXO', 'DEPARA', 'PADRAO']
const REGRA_VAZIA = { campo_origem: '', campo_destino: '', transformacao: 'NENHUMA', parametro: '', obrigatorio: false }

export function Mapeamentos() {
  const [sistemas, setSistemas] = useState<any[]>([])
  const [sistema, setSistema] = useState<number | null>(null)
  const [entidade, setEntidade] = useState('SOLICITACAO_PAGAMENTO')
  const [regras, setRegras] = useState<any[]>([])
  const [nova, setNova] = useState<any>(REGRA_VAZIA)
  const [amostra, setAmostra] = useState('{\n}')
  const [resultado, setResultado] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api<any[]>('/integracoes/sistemas').then(setSistemas).catch(e => setErro(e.message)) }, [])
  const atual = sistema ?? sistemas[0]?.id ?? null
  const carregar = useCallback(() => {
    if (atual) api<any[]>(`/integracoes/mapeamentos?sistema_id=${atual}&entidade=${entidade}`).then(setRegras).catch(e => setErro(e.message))
  }, [atual, entidade])
  useEffect(carregar, [carregar])
  const tentar = async (f: () => Promise<unknown>) => { try { setErro(''); await f(); carregar() } catch (e: any) { setErro(e.message) } }
  return (
    <>
      <div className="topo"><h1>Mapeamentos e transformações</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">O sistema de origem envia o JSON no leiaute dele para <code>POST /api/v1/entrada/ENTIDADE</code>;
        estas regras montam o contrato do ERP. O caminho de origem usa pontos (ex.: <code>fornecedor.cnpj</code>). DEPARA usa
        <code> A=1;B=2</code>; DATA_BR aceita o formato no parâmetro.</p>
      <div className="filtros">
        <label className="campo">Sistema<select value={atual ?? ''} onChange={e => setSistema(Number(e.target.value))}>
          {sistemas.map(s => <option key={s.id} value={s.id}>{s.codigo}</option>)}</select></label>
        <label className="campo">Entidade<select value={entidade} onChange={e => setEntidade(e.target.value)}>
          {ENTIDADES.map(x => <option key={x}>{x}</option>)}</select></label>
      </div>
      <div className="tabela">
        <table>
          <thead><tr><th>Ordem</th><th>Origem</th><th>Destino</th><th>Transformação</th><th>Parâmetro</th><th>Obrigatório</th><th></th></tr></thead>
          <tbody>
            {regras.map(r => (
              <tr key={r.id}><td>{r.ordem}</td><td><code>{r.campo_origem ?? '—'}</code></td><td><code>{r.campo_destino}</code></td>
                <td>{r.transformacao}</td><td>{r.parametro ?? ''}</td><td>{r.obrigatorio ? 'sim' : ''}</td>
                <td className="acoes"><button className="pequeno perigo" onClick={() => tentar(() => api(`/integracoes/mapeamentos/${r.id}`, { method: 'DELETE' }))}>Excluir</button></td></tr>
            ))}
            <tr>
              <td /><td><input value={nova.campo_origem} onChange={e => setNova({ ...nova, campo_origem: e.target.value })} /></td>
              <td><input value={nova.campo_destino} onChange={e => setNova({ ...nova, campo_destino: e.target.value })} /></td>
              <td><select value={nova.transformacao} onChange={e => setNova({ ...nova, transformacao: e.target.value })}>
                {TRANSFORMACOES.map(t => <option key={t}>{t}</option>)}</select></td>
              <td><input value={nova.parametro} onChange={e => setNova({ ...nova, parametro: e.target.value })} /></td>
              <td><input type="checkbox" checked={nova.obrigatorio} onChange={e => setNova({ ...nova, obrigatorio: e.target.checked })} /></td>
              <td><button className="pequeno primario" disabled={!atual || !nova.campo_destino} onClick={() => tentar(async () => {
                await api('/integracoes/mapeamentos', { body: { ...nova, sistema_id: atual, entidade, campo_origem: nova.campo_origem || null,
                  parametro: nova.parametro || null, ordem: regras.length } })
                setNova(REGRA_VAZIA)
              })}>Incluir</button></td>
            </tr>
          </tbody>
        </table>
      </div>
      <h2 style={{ marginTop: 16 }}>Testar com uma amostra da origem</h2>
      <textarea rows={10} style={{ width: '100%', fontFamily: 'monospace' }} value={amostra} onChange={e => setAmostra(e.target.value)} />
      <div className="botoes"><button className="primario" onClick={async () => {
        try { setErro(''); setResultado(await api('/integracoes/mapeamentos/testar', { body: { sistema_id: atual, entidade, payload: JSON.parse(amostra) } })) }
        catch (e: any) { setErro(e.message) }
      }}>Montar e validar</button></div>
      {resultado && <>
        <pre className="sql">{JSON.stringify(resultado.corpo, null, 2)}</pre>
        {resultado.valido ? <div className="ok">Atende o contrato.</div>
          : <div className="erro">{resultado.erros.map((e: any) => <div key={e.campo + e.erro}><code>{e.campo}</code>: {e.erro}</div>)}</div>}
      </>}
    </>
  )
}

// ---- Webhooks: assinaturas e recebidos (ERP-0332, 0337) ----------------------------------

export function Webhooks() {
  const [sistemas, setSistemas] = useState<any[]>([])
  const [assinaturas, setAssinaturas] = useState<any[]>([])
  const [recebidos, setRecebidos] = useState<any[]>([])
  const [editando, setEditando] = useState<any | null>(null)
  const [segredo, setSegredo] = useState<any | null>(null)
  const [msg, setMsg] = useState('')
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>('/integracoes/webhooks').then(setAssinaturas).catch(e => setErro(e.message))
    api<any[]>('/integracoes/webhooks-recebidos').then(setRecebidos).catch(() => undefined)
  }, [])
  useEffect(() => { carregar(); api<any[]>('/integracoes/sistemas').then(setSistemas).catch(() => undefined) }, [carregar])
  const nome = (id: number) => sistemas.find(s => s.id === id)?.codigo ?? id
  const tentar = async (f: () => Promise<unknown>, ok?: string) => { try { setErro(''); await f(); if (ok) setMsg(ok); carregar() } catch (e: any) { setErro(e.message) } }
  return (
    <>
      <div className="topo">
        <h1>Webhooks</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => setSegredo({ sistema_id: sistemas[0]?.id, segredo: '' })}>Segredo de entrada</button>
          <button className="primario" onClick={() => setEditando({ sistema_id: sistemas[0]?.id, url: 'https://', eventos: '*', segredo: '', timeout_segundos: 10, max_tentativas: 5, ativa: true })}>Nova assinatura</button>
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      {msg && <div className="aviso">{msg}</div>}
      <p className="muted">Saída: o ERP avisa os sistemas assinantes, com HMAC e retentativa. Entrada: provedores enviam para
        <code> POST /api/v1/webhooks/CODIGO</code> assinando o corpo com HMAC-SHA256 no cabeçalho <code>X-Assinatura</code>;
        cada evento é registrado uma única vez.</p>
      <h2>Assinaturas (saída)</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>Sistema</th><th>URL</th><th>Eventos</th><th className="num">Timeout</th><th className="num">Tentativas</th><th>Ativa</th><th></th></tr></thead>
          <tbody>
            {assinaturas.map(a => (
              <tr key={a.id}><td>{nome(a.sistema_id)}</td><td>{a.url}</td><td>{a.eventos}</td><td className="num">{a.timeout_segundos}s</td>
                <td className="num">{a.max_tentativas}</td><td>{a.ativa ? 'sim' : 'não'}</td>
                <td className="acoes">
                  <button className="pequeno" onClick={() => setEditando({ ...a })}>Editar</button>
                  <button className="pequeno" onClick={() => tentar(() => api(`/integracoes/webhooks/${a.id}/testar`, { method: 'POST' }), 'Evento de teste enfileirado.')}>Testar</button>
                  <button className="pequeno perigo" onClick={() => tentar(() => api(`/integracoes/webhooks/${a.id}`, { method: 'DELETE' }))}>Excluir</button>
                </td></tr>
            ))}
          </tbody>
        </table>
        {assinaturas.length === 0 && <div className="vazio">Nenhuma assinatura.</div>}
      </div>
      <h2 style={{ marginTop: 16 }}>Recebidos (entrada)</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>Quando</th><th>Sistema</th><th>Evento</th><th>Tipo</th><th>HMAC</th><th>Situação</th><th>Efeito</th></tr></thead>
          <tbody>
            {recebidos.map(w => (
              <tr key={w.id}><td>{quando(w.recebido_em)}</td><td>{nome(w.sistema_id)}</td><td>{w.evento}</td><td>{w.tipo}</td>
                <td>{w.assinatura_valida ? 'válida' : 'inválida'}</td><td>{w.estado}</td><td className="muted" style={{ whiteSpace: 'normal' }}>{w.efeito ?? ''}</td></tr>
            ))}
          </tbody>
        </table>
        {recebidos.length === 0 && <div className="vazio">Nenhum webhook recebido.</div>}
      </div>
      {segredo && (
        <Modal titulo="Segredo HMAC de entrada" onFechar={() => setSegredo(null)} estreito>
          <div className="form">
            <label className="span4">Sistema<select value={segredo.sistema_id} onChange={e => setSegredo({ ...segredo, sistema_id: Number(e.target.value) })}>
              {sistemas.map(s => <option key={s.id} value={s.id}>{s.codigo}</option>)}</select></label>
            <label className="span4">Segredo (mínimo 16 caracteres)<input value={segredo.segredo} onChange={e => setSegredo({ ...segredo, segredo: e.target.value })} /></label>
          </div>
          <div className="botoes"><button className="primario" onClick={() => tentar(async () => {
            await api(`/integracoes/sistemas/${segredo.sistema_id}/segredo-webhook`, { method: 'PUT', body: { segredo: segredo.segredo } }); setSegredo(null)
          }, 'Segredo gravado.')}>Salvar</button></div>
        </Modal>
      )}
      {editando && (
        <Modal titulo={editando.id ? 'Assinatura' : 'Nova assinatura'} onFechar={() => setEditando(null)}>
          <div className="form">
            {!editando.id && <label className="span2">Sistema<select value={editando.sistema_id} onChange={e => setEditando({ ...editando, sistema_id: Number(e.target.value) })}>
              {sistemas.map(s => <option key={s.id} value={s.id}>{s.codigo}</option>)}</select></label>}
            <label className="span4">URL (https)<input value={editando.url} onChange={e => setEditando({ ...editando, url: e.target.value })} /></label>
            <label className="span4">Eventos (vírgula, ou *)<input value={editando.eventos} onChange={e => setEditando({ ...editando, eventos: e.target.value })} /></label>
            {!editando.id && <label className="span4">Segredo HMAC<input value={editando.segredo} onChange={e => setEditando({ ...editando, segredo: e.target.value })} /></label>}
            <label className="span1">Timeout (s)<input type="number" value={editando.timeout_segundos} onChange={e => setEditando({ ...editando, timeout_segundos: Number(e.target.value) })} /></label>
            <label className="span1">Tentativas<input type="number" value={editando.max_tentativas} onChange={e => setEditando({ ...editando, max_tentativas: Number(e.target.value) })} /></label>
            <label className="check"><input type="checkbox" checked={editando.ativa} onChange={e => setEditando({ ...editando, ativa: e.target.checked })} />Ativa</label>
          </div>
          <div className="botoes"><button className="primario" onClick={() => tentar(async () => {
            const eventos = String(editando.eventos).split(',').map((x: string) => x.trim()).filter(Boolean)
            if (editando.id) await api(`/integracoes/webhooks/${editando.id}`, { method: 'PUT', body: { url: editando.url, eventos,
              timeout_segundos: editando.timeout_segundos, max_tentativas: editando.max_tentativas, ativa: editando.ativa } })
            else await api('/integracoes/webhooks', { body: { ...editando, eventos } })
            setEditando(null)
          })}>Salvar</button></div>
        </Modal>
      )}
    </>
  )
}

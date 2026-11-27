import { useCallback, useEffect, useRef, useState } from 'react'
import { api, baixar, brl, num } from '../api'
import Modal from '../components/Modal'
import { pedirTexto } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'

type Coluna = { nome: string; obrigatoria: boolean; tipo: string }
type Entidade = {
  entidade: string; nome: string; descricao: string; modos: string[]; exige_filial: boolean
  reversivel: boolean; colunas: Coluna[]
}
type Linha = {
  numero: number; estado: string; erros: string | null; chave_externa: string | null
  registro_id: number | null; registro_tipo: string | null; valor: number | null
  observacao: string | null; dados: Record<string, any>
}
type Job = {
  id: number; entidade: string; modo: string; estado: string; arquivo_nome: string; formato: string
  checksum: string; total_linhas: number; validas: number; invalidas: number; criadas: number
  atualizadas: number; ignoradas: number; valor_total: number; erro: string | null
  executado_em: string | null; revertido_em: string | null; motivo_reversao: string | null
  criado_em: string; linhas?: Linha[]
  mapeamento?: { colunas?: Record<string, string>; reconhecidas?: Record<string, string> } | null  // claude-2
}

const ESTADO_CLASSE: Record<string, string> = {
  CARREGADO: 'EM_APROVACAO', VALIDADO: 'EM_APROVACAO', SIMULADO: 'APROVADO',
  CONCLUIDO: 'FATURADO', PARCIAL: 'APROVADO', REJEITADO: 'CANCELADO', REVERTIDO: 'CANCELADO',
}
const quando = (v: string | null) => (v ? new Date(v).toLocaleString('pt-BR') : '—')

export default function Importacao() {
  const [entidades, setEntidades] = useState<Entidade[]>([])
  const [jobs, setJobs] = useState<Job[]>([])
  const [painel, setPainel] = useState<any>(null)
  const [entidade, setEntidade] = useState('PARCEIROS')
  const [modo, setModo] = useState('OPERACIONAL')
  const [mapeamento, setMapeamento] = useState('')
  const [padroes, setPadroes] = useState('')
  const [arquivo, setArquivo] = useState<File | null>(null)
  const [abrindo, setAbrindo] = useState<number | null>(null)
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const entrada = useRef<HTMLInputElement>(null)

  const carregar = useCallback(() => {
    api<Job[]>('/importacao/jobs').then(setJobs).catch(e => setErro(e.message))
    api('/importacao/painel').then(setPainel).catch(() => undefined)
  }, [])

  useEffect(() => {
    api<Entidade[]>('/importacao/entidades').then(setEntidades).catch(e => setErro(e.message))
    carregar()
  }, [carregar])

  const escolhida = entidades.find(e => e.entidade === entidade)

  const enviar = async () => {
    if (!arquivo) { setErro('Escolha o arquivo'); return }
    const dados = new FormData()
    dados.append('arquivo', arquivo)
    dados.append('entidade', entidade)
    dados.append('modo', modo)
    if (mapeamento.trim()) dados.append('mapeamento', mapeamento)
    if (padroes.trim()) dados.append('padroes', padroes)
    try {
      setErro(''); setOk('')
      const job = await api<Job>('/importacao/jobs', { form: dados })
      setOk(`Carga ${job.id} criada: ${job.validas} linha(s) válida(s), ${job.invalidas} com erro`)
      setArquivo(null)
      if (entrada.current) entrada.current.value = ''
      carregar()
      setAbrindo(job.id)
    } catch (e: any) { setErro(e.message) }
  }

  return (
    <>
      <div className="topo"><h1>Central de importações</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {ok && <div className="ok">{ok}</div>}
      <p className="muted">
        O assistente segue a ordem do briefing: origem → mapeamento → pré-validação → simulação → execução →
        reconciliação. Linha com erro é rejeitada sozinha; o resto entra. Carga histórica não movimenta o
        extrato e carga de abertura usa o saldo em aberto na data de corte.
      </p>

      {painel && (
        <div className="cards">
          <div className="card kpi"><div className="rotulo">Cargas</div><div className="valor">{painel.jobs}</div></div>
          <div className="card kpi"><div className="rotulo">Registros lidos</div><div className="valor">{num(painel.registros_lidos, 0)}</div></div>
          <div className="card kpi fechado"><div className="rotulo">Registros criados</div><div className="valor">{num(painel.registros_criados, 0)}</div></div>
          <div className="card kpi alerta"><div className="rotulo">Linhas rejeitadas</div><div className="valor">{num(painel.linhas_rejeitadas, 0)}</div></div>
          <div className="card kpi"><div className="rotulo">Entidades suportadas</div><div className="valor">{painel.entidades_suportadas}</div></div>
        </div>
      )}

      <h2>Nova carga</h2>
      <div className="filtros">
        <label>Entidade
          <select value={entidade} onChange={e => { setEntidade(e.target.value); setModo('OPERACIONAL') }}
            style={{ minWidth: 220 }}>
            {entidades.map(e => <option key={e.entidade} value={e.entidade}>{e.nome}</option>)}
          </select>
        </label>
        <label>Modo
          <select value={modo} onChange={e => setModo(e.target.value)}>
            {(escolhida?.modos ?? ['OPERACIONAL']).map(m => <option key={m}>{m}</option>)}
          </select>
        </label>
        <label>Arquivo (CSV ou XLSX)
          <input ref={entrada} type="file" accept=".csv,.xlsx,.xlsm,.xml,.zip,.txt,.afd"
            onChange={e => setArquivo(e.target.files?.[0] ?? null)} />
        </label>
        <button className="primario" onClick={enviar}>Carregar e validar</button>
        <button onClick={() => baixar(`/importacao/entidades/${entidade}/modelo`).catch(e => setErro(e.message))}>
          Baixar modelo
        </button>
      </div>

      {escolhida && (
        <div className="card" style={{ marginBottom: 12 }}>
          <strong>{escolhida.nome}</strong> <span className="muted">— {escolhida.descricao}</span>
          <div className="chips">
            {escolhida.colunas.map(c => (
              <span key={c.nome} className={`chip${c.obrigatoria ? ' on' : ''}`}>
                {c.nome}{c.obrigatoria ? ' *' : ''} <small>{c.tipo}</small>
              </span>
            ))}
          </div>
          {escolhida.exige_filial && <p className="muted">Exige filial selecionada no topo da barra lateral.</p>}
        </div>
      )}

      <div className="duas-colunas" style={{ marginBottom: 16 }}>
        <label className="campo">Mapeamento (JSON: coluna do arquivo → campo do ERP)
          <textarea className="sql" rows={3} value={mapeamento} onChange={e => setMapeamento(e.target.value)}
            placeholder='{"documento": "cpf_cnpj", "razao_social": "nome"}' />
        </label>
        <label className="campo">Valores padrão (JSON aplicado às colunas vazias)
          <textarea className="sql" rows={3} value={padroes} onChange={e => setPadroes(e.target.value)}
            placeholder='{"fornecedor": "sim"}' />
        </label>
      </div>

      <h2>Histórico de cargas</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>#</th><th>Entidade</th><th>Modo</th><th>Arquivo</th><th>Estado</th>
            <th className="num">Linhas</th><th className="num">Válidas</th><th className="num">Criadas</th>
            <th className="num">Rejeitadas</th><th className="num">Valor</th><th>Quando</th><th></th></tr></thead>
          <tbody>
            {jobs.map(j => (
              <tr key={j.id}>
                <td>{j.id}</td><td>{j.entidade}</td><td>{j.modo}</td><td>{j.arquivo_nome}</td>
                <td><span className={`status ${ESTADO_CLASSE[j.estado] ?? ''}`}>{rotuloCodigo(j.estado)}</span></td>
                <td className="num">{j.total_linhas}</td><td className="num">{j.validas}</td>
                <td className="num">{j.criadas}</td><td className="num">{j.invalidas}</td>
                <td className="num">{brl(j.valor_total)}</td><td>{quando(j.criado_em)}</td>
                <td className="acoes"><button className="pequeno" onClick={() => setAbrindo(j.id)}>Abrir</button></td>
              </tr>
            ))}
          </tbody>
        </table>
        {jobs.length === 0 && <div className="vazio">Nenhuma carga ainda.</div>}
      </div>

      {abrindo && <DetalheJob id={abrindo} fechar={() => setAbrindo(null)} aoMudar={carregar} />}
    </>
  )
}

function DetalheJob({ id, fechar, aoMudar }: { id: number; fechar: () => void; aoMudar: () => void }) {
  const [job, setJob] = useState<Job | null>(null)
  const [previa, setPrevia] = useState<any | null>(null)
  const [reconciliacao, setReconciliacao] = useState<any | null>(null)
  const [atualizar, setAtualizar] = useState(false)
  const [motivo, setMotivo] = useState('')
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')

  const [aprovacao, setAprovacao] = useState<any | null>(null)
  const carregar = useCallback(() => {
    api<Job>(`/importacao/jobs/${id}`).then(setJob).catch(e => setErro(e.message))
    api(`/importacao/jobs/${id}/aprovacao`).then(setAprovacao).catch(() => setAprovacao(null))
  }, [id])
  useEffect(() => { carregar() }, [carregar])

  const chamar = async (caminho: string, corpo?: unknown) => {
    try {
      setErro(''); setOk('')
      const r = await api<any>(caminho, { method: 'POST', body: corpo })
      setOk(typeof r === 'object' && 'estado' in r ? `Estado: ${r.estado}` : JSON.stringify(r))
      if (caminho.endsWith('simular')) setPrevia(r)
      carregar(); aoMudar()
    } catch (e: any) { setErro(e.message) }
  }

  if (!job) return <Modal titulo={`Carga ${id}`} onFechar={fechar}><div className="carregando">Carregando…</div></Modal>

  const rejeitadas = (job.linhas ?? []).filter(l => l.estado === 'INVALIDA')

  return (
    <Modal titulo={`Carga ${job.id} — ${job.entidade} (${job.modo})`} onFechar={fechar} largo>
      {erro && <div className="erro">{erro}</div>}
      {ok && <div className="ok">{ok}</div>}
      {job.erro && <div className="aviso">{job.erro}</div>}
      <p className="muted">
        <span className={`status ${ESTADO_CLASSE[job.estado] ?? ''}`}>{rotuloCodigo(job.estado)}</span>{' '}
        {job.arquivo_nome} · {job.formato} · {job.total_linhas} linhas · válidas {job.validas} ·
        rejeitadas {job.invalidas} · criadas {job.criadas} · atualizadas {job.atualizadas} ·
        ignoradas {job.ignoradas} · valor {brl(job.valor_total)}
      </p>
      <p className="muted">checksum <code>{job.checksum.slice(0, 16)}…</code>
        {job.executado_em && <> · executada em {quando(job.executado_em)}</>}
        {job.revertido_em && <> · revertida em {quando(job.revertido_em)}: {job.motivo_reversao}</>}
      </p>
      {job.mapeamento?.reconhecidas && Object.keys(job.mapeamento.reconhecidas).length > 0 && <p className="muted">{/* claude-2 */}
        Colunas reconhecidas automaticamente: {Object.entries(job.mapeamento.reconhecidas).map(([de, para]) => `${de} → ${para}`).join(' · ')}.
        Se alguma estiver errada, informe o mapeamento na carga.</p>}

      {aprovacao?.exige && (
        <div className="aviso">Esta carga exige aprovação de outra pessoa antes de executar ·{' '}
          {aprovacao.aprovacao ? <>situação <b>{aprovacao.aprovacao.estado}</b>{aprovacao.aprovacao.comentario ? ` — ${aprovacao.aprovacao.comentario}` : ''}</> : 'ainda não solicitada'}
          {' '}<button className="pequeno" onClick={() => chamar(`/importacao/jobs/${job.id}/aprovacao/solicitar`)}>Solicitar aprovação</button>
          {aprovacao.aprovacao?.estado === 'PENDENTE' && <>
            <button className="pequeno" onClick={() => chamar(`/importacao/jobs/${job.id}/aprovacao/decidir`, { aprovar: true })}>Aprovar</button>
            <button className="pequeno perigo" onClick={async () => { const c = await pedirTexto('Motivo da rejeição:'); if (c) chamar(`/importacao/jobs/${job.id}/aprovacao/decidir`, { aprovar: false, comentario: c }) }}>Rejeitar</button></>}
        </div>)}
      <div className="filtros">
        <label className="inline"><input type="checkbox" checked={atualizar}
          onChange={e => setAtualizar(e.target.checked)} /> Atualizar registros existentes</label>
        <button onClick={() => chamar(`/importacao/jobs/${job.id}/validar`)}>Revalidar</button>
        <button onClick={() => chamar(`/importacao/jobs/${job.id}/simular?atualizar=${atualizar}`)}>Simular</button>
        <button className="primario" onClick={() => chamar(`/importacao/jobs/${job.id}/executar?atualizar=${atualizar}`)}>
          Executar</button>
        <button onClick={() => api(`/importacao/jobs/${job.id}/reconciliacao`).then(setReconciliacao)
          .catch(e => setErro(e.message))}>Reconciliar</button>
      </div>

      {previa && (
        <div className="card" style={{ marginBottom: 12 }}>
          <strong>Prévia (nada foi gravado)</strong>
          <p className="muted">criadas {previa.criadas} · atualizadas {previa.atualizadas} ·
            ignoradas {previa.ignoradas} · inválidas {previa.invalidas}</p>
          {previa.erros?.length > 0 && (
            <ul className="muted">{previa.erros.slice(0, 10).map((e: any) => (
              <li key={e.linha}>linha {e.linha}: {e.erro}</li>))}</ul>
          )}
        </div>
      )}

      {reconciliacao && (
        <div className="card" style={{ marginBottom: 12 }}>
          <strong>Reconciliação</strong>
          <p className="muted">
            origem {reconciliacao.contagem_origem} × destino {reconciliacao.contagem_destino} ·
            valor origem {brl(reconciliacao.valor_origem)} × destino {brl(reconciliacao.valor_destino)} ·
            diferença {brl(reconciliacao.diferenca_valor)}
          </p>
        </div>
      )}

      {rejeitadas.length > 0 && (
        <>
          <h2>Linhas rejeitadas ({rejeitadas.length})</h2>
          <div className="tabela">
            <table>
              <thead><tr><th>Linha</th><th>Erro</th><th>Conteúdo</th></tr></thead>
              <tbody>
                {rejeitadas.slice(0, 100).map(l => (
                  <tr key={l.numero}>
                    <td>{l.numero}</td>
                    <td style={{ whiteSpace: 'normal' }} className="vencido">{l.erros}</td>
                    <td style={{ whiteSpace: 'normal' }}><code>{JSON.stringify(l.dados)}</code></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      <h2 style={{ marginTop: 16 }}>Linhas processadas</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>Linha</th><th>Estado</th><th>Chave externa</th><th>Registro</th>
            <th className="num">Valor</th><th>Observação</th></tr></thead>
          <tbody>
            {(job.linhas ?? []).filter(l => l.estado !== 'INVALIDA').slice(0, 200).map(l => (
              <tr key={l.numero}>
                <td>{l.numero}</td><td>{l.estado}</td><td>{l.chave_externa ?? '—'}</td>
                <td>{l.registro_tipo ? `${l.registro_tipo} ${l.registro_id}` : '—'}</td>
                <td className="num">{l.valor ? brl(l.valor) : '—'}</td>
                <td style={{ whiteSpace: 'normal' }}>{l.observacao ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {['CONCLUIDO', 'PARCIAL'].includes(job.estado) && (
        <>
          <h2 style={{ marginTop: 16 }}>Reverter a carga</h2>
          <p className="muted">
            A reversão compensa o que foi criado (cancela título, estorna lançamento, inativa cadastro).
            O histórico da carga permanece.
          </p>
          <div className="form">
            <label className="span3">Motivo
              <input value={motivo} onChange={e => setMotivo(e.target.value)}
                placeholder="Arquivo enviado com valores errados" /></label>
            <div className="span1" style={{ display: 'flex', alignItems: 'end' }}>
              <button className="perigo" disabled={motivo.trim().length < 5}
                onClick={() => chamar(`/importacao/jobs/${job.id}/reverter`, { motivo })}>Reverter</button>
            </div>
          </div>
        </>
      )}
    </Modal>
  )
}

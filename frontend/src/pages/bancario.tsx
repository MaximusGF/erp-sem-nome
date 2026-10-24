import { useCallback, useEffect, useRef, useState } from 'react'
import { api, baixar, brl, dataBR, hoje } from '../api'
import Modal from '../components/Modal'

type Convenio = {
  id: number; codigo: string; descricao: string; codigo_banco: string; nome_banco: string
  agencia: string; conta: string; modalidade: string; layout: string; ambiente: string; canal: string
  tipo_servico: string; sequencial_remessa: number; limite_lote: number | null
  exige_aprovacao: boolean; ativo: boolean; filial_id: number; conta_bancaria_id: number
}
type Favorecido = {
  id: number; nome: string; cpf_cnpj: string; tipo: string; codigo_banco: string | null
  agencia: string | null; conta: string | null; chave_pix: string | null; tipo_chave_pix: string | null
  titularidade_conferida: boolean; status_aprovacao: string; ativo: boolean; parceiro_id: number | null
  tipo_conta: string
}
type Elegivel = {
  titulo_id: number; documento: string; parcela: number; parceiro: string; vencimento: string
  saldo: number; favorecido_id: number | null; favorecido: string | null; meio_sugerido: string
  elegivel: boolean; impedimentos: string[]; alerta_duplicidade: boolean; vencido: boolean
}
type Ordem = {
  id: number; lote_id: number | null; titulo_id: number | null; favorecido_id: number; meio: string
  data_agendada: string; valor: number; valor_efetivado: number | null; estado: string
  seu_numero: string; protocolo_banco: string | null; ocorrencia_codigo: string | null
  ocorrencia_mensagem: string | null; data_liquidacao: string | null; baixa_id: number | null
  motivo_cancelamento: string | null
  eventos?: { data: string; origem: string; estado: string; mensagem: string | null; protocolo: string | null }[]
}
type Lote = {
  id: number; numero: number; convenio_id: number; data_alvo: string; estado: string
  quantidade: number; valor_total: number; criado_por: number | null; aprovado_por: number | null
  observacao: string | null; motivo_cancelamento: string | null; ordens?: Ordem[]
}

const CLASSE: Record<string, string> = {
  PREPARADO: 'EM_APROVACAO', AGUARDANDO_AUTORIZACAO: 'EM_APROVACAO', AUTORIZADO: 'APROVADO',
  REMESSA_GERADA: 'APROVADO', ENVIADO: 'APROVADO', PROCESSADO: 'FATURADO', CANCELADO: 'CANCELADO',
  PREPARADA: 'EM_APROVACAO', AUTORIZADA: 'APROVADO', ENVIADA: 'APROVADO', ACEITA: 'APROVADO',
  LIQUIDADA: 'FATURADO', CONCILIADA: 'FATURADO', REJEITADA: 'CANCELADO', DEVOLVIDA: 'CANCELADO',
  CANCELADA: 'CANCELADO', RESULTADO_DESCONHECIDO: 'APROVADO', APROVADO: 'FATURADO', PENDENTE: 'EM_APROVACAO',
  BLOQUEADO: 'CANCELADO',
}
const Marca = ({ e }: { e: string }) => <span className={`status ${CLASSE[e] ?? ''}`}>{e}</span>

// ---- Convênios e favorecidos --------------------------------------------------------

export function Convenios() {
  const [convenios, setConvenios] = useState<Convenio[]>([])
  const [favorecidos, setFavorecidos] = useState<Favorecido[]>([])
  const [editando, setEditando] = useState<any | null>(null)
  const [favorecido, setFavorecido] = useState<any | null>(null)
  const [filiais, setFiliais] = useState<any[]>([])
  const [contas, setContas] = useState<any[]>([])
  const [erro, setErro] = useState('')

  const carregar = useCallback(() => {
    api<Convenio[]>('/bancario/convenios').then(setConvenios).catch(e => setErro(e.message))
    api<Favorecido[]>('/bancario/favorecidos').then(setFavorecidos).catch(() => undefined)
  }, [])

  useEffect(() => {
    carregar()
    api<any[]>('/filiais').then(setFiliais).catch(() => undefined)
    api<any[]>('/financeiro/contas').then(setContas).catch(() => undefined)
  }, [carregar])

  const salvarConvenio = async () => {
    try {
      setErro('')
      if (editando.id) await api(`/bancario/convenios/${editando.id}`, { method: 'PUT', body: editando })
      else await api('/bancario/convenios', { body: editando })
      setEditando(null); carregar()
    } catch (e: any) { setErro(e.message) }
  }

  const salvarFavorecido = async () => {
    try {
      setErro('')
      if (favorecido.id) await api(`/bancario/favorecidos/${favorecido.id}`, { method: 'PUT', body: favorecido })
      else await api('/bancario/favorecidos', { body: favorecido })
      setFavorecido(null); carregar()
    } catch (e: any) { setErro(e.message) }
  }

  const aprovar = async (id: number) => {
    try { await api(`/bancario/favorecidos/${id}/aprovar`, { method: 'POST' }); carregar() }
    catch (e: any) { setErro(e.message) }
  }

  return (
    <>
      <div className="topo">
        <h1>Convênios e favorecidos</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => setEditando({
            filial_id: filiais[0]?.id, conta_bancaria_id: contas[0]?.id, codigo: '', descricao: '',
            codigo_banco: '001', nome_banco: '', agencia: '', agencia_dv: '', conta: '', conta_dv: '',
            convenio_banco: '', modalidade: 'PAGAMENTO_FORNECEDOR', layout: 'CNAB240', versao_layout: '103',
            versao_lote: '046', tipo_servico: '20', ambiente: 'HOMOLOGACAO', canal: 'ARQUIVO',
            exige_aprovacao: true, ativo: true })}>Novo convênio</button>
          <button className="primario" onClick={() => setFavorecido({
            tipo: 'FORNECEDOR', nome: '', cpf_cnpj: '', tipo_conta: 'CORRENTE', ativo: true })}>
            Novo favorecido</button>
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">
        O convênio define banco, conta pagadora, layout e ambiente. Nenhum pagamento sai para favorecido
        sem aprovação e titularidade conferida — e trocar os dados bancários derruba a aprovação.
      </p>

      <h2>Convênios</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>Código</th><th>Descrição</th><th>Banco</th><th>Ag./Conta</th><th>Modalidade</th>
            <th>Layout</th><th>Ambiente</th><th className="num">Seq. remessa</th><th>Ativo</th><th></th></tr></thead>
          <tbody>
            {convenios.map(c => (
              <tr key={c.id}>
                <td>{c.codigo}</td><td>{c.descricao}</td><td>{c.codigo_banco} {c.nome_banco}</td>
                <td>{c.agencia}/{c.conta}</td><td>{c.modalidade}</td><td>{c.layout}</td>
                <td>{c.ambiente}</td><td className="num">{c.sequencial_remessa}</td>
                <td>{c.ativo ? 'sim' : 'não'}</td>
                <td className="acoes"><button className="pequeno" onClick={() => setEditando(c)}>Editar</button></td>
              </tr>
            ))}
          </tbody>
        </table>
        {convenios.length === 0 && <div className="vazio">Nenhum convênio cadastrado.</div>}
      </div>

      <h2 style={{ marginTop: 20 }}>Favorecidos</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>Nome</th><th>CPF/CNPJ</th><th>Tipo</th><th>Banco/Ag./Conta</th><th>Chave Pix</th>
            <th>Titularidade</th><th>Situação</th><th></th></tr></thead>
          <tbody>
            {favorecidos.map(f => (
              <tr key={f.id}>
                <td>{f.nome}</td><td>{f.cpf_cnpj}</td><td>{f.tipo}</td>
                <td>{f.codigo_banco ? `${f.codigo_banco} ${f.agencia}/${f.conta}` : '—'}</td>
                <td>{f.chave_pix ?? '—'}</td>
                <td>{f.titularidade_conferida ? 'conferida' : 'pendente'}</td>
                <td><Marca e={f.status_aprovacao} /></td>
                <td className="acoes">
                  <button className="pequeno" onClick={() => setFavorecido(f)}>Editar</button>
                  {f.status_aprovacao !== 'APROVADO' &&
                    <button className="pequeno primario" onClick={() => aprovar(f.id)}>Aprovar</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {favorecidos.length === 0 && <div className="vazio">Nenhum favorecido cadastrado.</div>}
      </div>

      {editando && (
        <Modal titulo={editando.id ? `Convênio ${editando.codigo}` : 'Novo convênio'}
          onFechar={() => setEditando(null)} largo>
          <div className="form">
            <label className="span1">Código<input value={editando.codigo}
              onChange={e => setEditando({ ...editando, codigo: e.target.value })} /></label>
            <label className="span3">Descrição<input value={editando.descricao}
              onChange={e => setEditando({ ...editando, descricao: e.target.value })} /></label>
            <label className="span2">Filial (CNPJ pagador)
              <select value={editando.filial_id} onChange={e => setEditando({ ...editando, filial_id: Number(e.target.value) })}>
                {filiais.map(f => <option key={f.id} value={f.id}>{f.codigo} - {f.razao_social}</option>)}
              </select></label>
            <label className="span2">Conta/caixa do ERP
              <select value={editando.conta_bancaria_id}
                onChange={e => setEditando({ ...editando, conta_bancaria_id: Number(e.target.value) })}>
                {contas.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}
              </select></label>
            <label className="span1">Banco<input value={editando.codigo_banco}
              onChange={e => setEditando({ ...editando, codigo_banco: e.target.value })} /></label>
            <label className="span2">Nome do banco<input value={editando.nome_banco}
              onChange={e => setEditando({ ...editando, nome_banco: e.target.value })} /></label>
            <label className="span1">Convênio no banco<input value={editando.convenio_banco}
              onChange={e => setEditando({ ...editando, convenio_banco: e.target.value })} /></label>
            <label className="span1">Agência<input value={editando.agencia}
              onChange={e => setEditando({ ...editando, agencia: e.target.value })} /></label>
            <label className="span1">DV ag.<input value={editando.agencia_dv}
              onChange={e => setEditando({ ...editando, agencia_dv: e.target.value })} /></label>
            <label className="span1">Conta<input value={editando.conta}
              onChange={e => setEditando({ ...editando, conta: e.target.value })} /></label>
            <label className="span1">DV conta<input value={editando.conta_dv}
              onChange={e => setEditando({ ...editando, conta_dv: e.target.value })} /></label>
            <label className="span1">Modalidade
              <select value={editando.modalidade} onChange={e => setEditando({ ...editando, modalidade: e.target.value })}>
                {['PAGAMENTO_FORNECEDOR', 'SALARIO', 'TRIBUTO', 'PIX'].map(m => <option key={m}>{m}</option>)}
              </select></label>
            <label className="span1">Tipo de serviço (CNAB)<input value={editando.tipo_servico}
              onChange={e => setEditando({ ...editando, tipo_servico: e.target.value })} /></label>
            <label className="span1">Ambiente
              <select value={editando.ambiente} onChange={e => setEditando({ ...editando, ambiente: e.target.value })}>
                {['HOMOLOGACAO', 'PRODUCAO'].map(a => <option key={a}>{a}</option>)}
              </select></label>
            <label className="span1">Canal
              <select value={editando.canal} onChange={e => setEditando({ ...editando, canal: e.target.value })}>
                {['ARQUIVO', 'SFTP', 'API'].map(a => <option key={a}>{a}</option>)}
              </select></label>
            <label className="span2">Limite por lote (vazio = sem teto)
              <input type="number" value={editando.limite_lote ?? ''}
                onChange={e => setEditando({ ...editando, limite_lote: e.target.value ? Number(e.target.value) : null })} /></label>
            <label className="span2 check"><input type="checkbox" checked={editando.exige_aprovacao}
              onChange={e => setEditando({ ...editando, exige_aprovacao: e.target.checked })} />
              Exige aprovação do lote (segregação)</label>
          </div>
          <div className="botoes"><button className="primario" onClick={salvarConvenio}>Salvar</button></div>
        </Modal>
      )}

      {favorecido && (
        <Modal titulo={favorecido.id ? `Favorecido ${favorecido.nome}` : 'Novo favorecido'}
          onFechar={() => setFavorecido(null)} largo>
          <div className="form">
            <label className="span2">Nome<input value={favorecido.nome}
              onChange={e => setFavorecido({ ...favorecido, nome: e.target.value })} /></label>
            <label className="span1">CPF/CNPJ<input value={favorecido.cpf_cnpj}
              onChange={e => setFavorecido({ ...favorecido, cpf_cnpj: e.target.value })} /></label>
            <label className="span1">Tipo
              <select value={favorecido.tipo} onChange={e => setFavorecido({ ...favorecido, tipo: e.target.value })}>
                {['FORNECEDOR', 'FUNCIONARIO', 'OUTRO'].map(t => <option key={t}>{t}</option>)}
              </select></label>
            <label className="span1">Banco<input value={favorecido.codigo_banco ?? ''}
              onChange={e => setFavorecido({ ...favorecido, codigo_banco: e.target.value || null })} /></label>
            <label className="span1">Agência<input value={favorecido.agencia ?? ''}
              onChange={e => setFavorecido({ ...favorecido, agencia: e.target.value || null })} /></label>
            <label className="span1">Conta<input value={favorecido.conta ?? ''}
              onChange={e => setFavorecido({ ...favorecido, conta: e.target.value || null })} /></label>
            <label className="span1">DV<input value={favorecido.conta_dv ?? ''}
              onChange={e => setFavorecido({ ...favorecido, conta_dv: e.target.value || null })} /></label>
            <label className="span1">Tipo de conta
              <select value={favorecido.tipo_conta}
                onChange={e => setFavorecido({ ...favorecido, tipo_conta: e.target.value })}>
                {['CORRENTE', 'POUPANCA', 'PAGAMENTO'].map(t => <option key={t}>{t}</option>)}
              </select></label>
            <label className="span1">Tipo da chave Pix
              <select value={favorecido.tipo_chave_pix ?? ''}
                onChange={e => setFavorecido({ ...favorecido, tipo_chave_pix: e.target.value || null })}>
                <option value="">—</option>
                {['CPF', 'CNPJ', 'EMAIL', 'TELEFONE', 'ALEATORIA'].map(t => <option key={t}>{t}</option>)}
              </select></label>
            <label className="span2">Chave Pix<input value={favorecido.chave_pix ?? ''}
              onChange={e => setFavorecido({ ...favorecido, chave_pix: e.target.value || null })} /></label>
            <label className="span4">Observação<input value={favorecido.observacao ?? ''}
              onChange={e => setFavorecido({ ...favorecido, observacao: e.target.value || null })} /></label>
          </div>
          <div className="botoes"><button className="primario" onClick={salvarFavorecido}>Salvar</button></div>
        </Modal>
      )}
    </>
  )
}

// ---- Fábrica de pagamentos ----------------------------------------------------------

export function Pagamentos() {
  const [convenios, setConvenios] = useState<Convenio[]>([])
  const [convenio, setConvenio] = useState<number | ''>('')
  const [dataAlvo, setDataAlvo] = useState(hoje(1))
  const [elegiveis, setElegiveis] = useState<Elegivel[]>([])
  const [selecao, setSelecao] = useState<Record<number, { favorecido_id: number; meio: string }>>({})
  const [lotes, setLotes] = useState<Lote[]>([])
  const [abrindo, setAbrindo] = useState<number | null>(null)
  const [monitor, setMonitor] = useState<any>(null)
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')

  const carregar = useCallback(() => {
    api<Lote[]>('/bancario/lotes').then(setLotes).catch(e => setErro(e.message))
    api('/bancario/monitor').then(setMonitor).catch(() => undefined)
  }, [])

  useEffect(() => {
    api<Convenio[]>('/bancario/convenios').then(c => { setConvenios(c); if (c[0]) setConvenio(c[0].id) })
      .catch(e => setErro(e.message))
    carregar()
  }, [carregar])

  const buscar = async () => {
    try {
      setErro('')
      const lista = await api<Elegivel[]>(`/bancario/elegiveis?data_alvo=${dataAlvo}`)
      setElegiveis(lista)
      const inicial: Record<number, { favorecido_id: number; meio: string }> = {}
      lista.filter(e => e.elegivel && e.favorecido_id).forEach(e => {
        inicial[e.titulo_id] = { favorecido_id: e.favorecido_id!, meio: e.meio_sugerido }
      })
      setSelecao(inicial)
    } catch (e: any) { setErro(e.message) }
  }

  const montar = async () => {
    const itens = Object.entries(selecao).map(([titulo_id, v]) => ({
      titulo_id: Number(titulo_id), favorecido_id: v.favorecido_id, meio: v.meio }))
    if (!itens.length) { setErro('Selecione ao menos um título'); return }
    try {
      setErro(''); setOk('')
      const lote = await api<Lote>('/bancario/lotes', { body: {
        convenio_id: convenio, data_alvo: dataAlvo, itens } })
      setOk(`Lote ${lote.numero} criado com ${lote.quantidade} ordem(ns), total ${brl(lote.valor_total)}`)
      setElegiveis([]); setSelecao({})
      carregar()
      setAbrindo(lote.id)
    } catch (e: any) { setErro(e.message) }
  }

  const alternar = (e: Elegivel) => {
    setSelecao(s => {
      const copia = { ...s }
      if (copia[e.titulo_id]) delete copia[e.titulo_id]
      else if (e.favorecido_id) copia[e.titulo_id] = { favorecido_id: e.favorecido_id, meio: e.meio_sugerido }
      return copia
    })
  }

  const total = elegiveis.filter(e => selecao[e.titulo_id]).reduce((s, e) => s + e.saldo, 0)

  return (
    <>
      <div className="topo"><h1>Fábrica de pagamentos</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {ok && <div className="ok">{ok}</div>}
      <div className="aviso">
        Enviar remessa não é pagar: a baixa do título só acontece com confirmação de liquidação do banco
        (retorno) ou confirmação manual com evidência.
      </div>

      {monitor && (
        <div className="cards">
          <div className="card kpi"><div className="rotulo">Ordens</div><div className="valor">{monitor.ordens}</div></div>
          <div className="card kpi"><div className="rotulo">Em trânsito</div><div className="valor">{monitor.em_transito}</div></div>
          <div className="card kpi"><div className="rotulo">Valor em trânsito</div><div className="valor">{brl(monitor.valor_em_transito)}</div></div>
          <div className="card kpi alerta"><div className="rotulo">Rejeitadas</div><div className="valor">{monitor.rejeitadas?.length ?? 0}</div></div>
          <div className="card kpi"><div className="rotulo">Liquidadas a conciliar</div><div className="valor">{monitor.liquidadas_nao_conciliadas}</div></div>
          <div className="card kpi"><div className="rotulo">Lotes abertos</div><div className="valor">{monitor.lotes_abertos}</div></div>
        </div>
      )}

      <div className="filtros">
        <label>Convênio
          <select value={convenio} onChange={e => setConvenio(Number(e.target.value))} style={{ minWidth: 240 }}>
            {convenios.map(c => <option key={c.id} value={c.id}>{c.codigo} — {c.descricao}</option>)}
          </select>
        </label>
        <label>Data alvo<input type="date" value={dataAlvo} onChange={e => setDataAlvo(e.target.value)} /></label>
        <button className="primario" onClick={buscar}>Buscar elegíveis</button>
        {elegiveis.length > 0 && <button onClick={montar}>Montar lote ({Object.keys(selecao).length} · {brl(total)})</button>}
      </div>

      {elegiveis.length > 0 && (
        <div className="tabela">
          <table>
            <thead><tr><th></th><th>Documento</th><th>Fornecedor</th><th>Vencimento</th>
              <th className="num">Saldo</th><th>Favorecido</th><th>Meio</th><th>Situação</th></tr></thead>
            <tbody>
              {elegiveis.map(e => (
                <tr key={e.titulo_id} className={selecao[e.titulo_id] ? 'selecionada' : undefined}>
                  <td><input type="checkbox" disabled={!e.elegivel} checked={!!selecao[e.titulo_id]}
                    onChange={() => alternar(e)} /></td>
                  <td>{e.documento}/{e.parcela}</td><td>{e.parceiro}</td>
                  <td className={e.vencido ? 'vencido' : undefined}>{dataBR(e.vencimento)}</td>
                  <td className="num">{brl(e.saldo)}</td>
                  <td>{e.favorecido ?? '—'}</td>
                  <td>
                    {selecao[e.titulo_id] ? (
                      <select value={selecao[e.titulo_id].meio}
                        onChange={ev => setSelecao(s => ({ ...s,
                          [e.titulo_id]: { ...s[e.titulo_id], meio: ev.target.value } }))}>
                        {['TED', 'PIX', 'DOC', 'CREDITO_CONTA'].map(m => <option key={m}>{m}</option>)}
                      </select>
                    ) : e.meio_sugerido}
                  </td>
                  <td style={{ whiteSpace: 'normal' }}>
                    {e.elegivel ? (e.alerta_duplicidade ? <span className="vencido">possível duplicidade</span> : 'elegível')
                      : <span className="muted">{e.impedimentos.join('; ')}</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <h2 style={{ marginTop: 20 }}>Lotes</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>#</th><th>Data alvo</th><th>Estado</th><th className="num">Ordens</th>
            <th className="num">Valor</th><th>Observação</th><th></th></tr></thead>
          <tbody>
            {lotes.map(l => (
              <tr key={l.id}>
                <td>{l.numero}</td><td>{dataBR(l.data_alvo)}</td><td><Marca e={l.estado} /></td>
                <td className="num">{l.quantidade}</td><td className="num">{brl(l.valor_total)}</td>
                <td style={{ whiteSpace: 'normal' }}>{l.observacao ?? l.motivo_cancelamento ?? '—'}</td>
                <td className="acoes"><button className="pequeno" onClick={() => setAbrindo(l.id)}>Abrir</button></td>
              </tr>
            ))}
          </tbody>
        </table>
        {lotes.length === 0 && <div className="vazio">Nenhum lote.</div>}
      </div>

      {abrindo && <DetalheLote id={abrindo} fechar={() => setAbrindo(null)} aoMudar={carregar} />}
    </>
  )
}

function DetalheLote({ id, fechar, aoMudar }: { id: number; fechar: () => void; aoMudar: () => void }) {
  const [lote, setLote] = useState<Lote | null>(null)
  const [remessas, setRemessas] = useState<any[]>([])
  const [motivo, setMotivo] = useState('')
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')

  const carregar = useCallback(() => {
    api<Lote>(`/bancario/lotes/${id}`).then(setLote).catch(e => setErro(e.message))
    api<any[]>('/bancario/remessas').then(r => setRemessas(r.filter(x => x.lote_id === id)))
      .catch(() => undefined)
  }, [id])
  useEffect(() => { carregar() }, [carregar])

  const chamar = async (caminho: string, corpo?: unknown, mensagem = 'Feito') => {
    try {
      setErro(''); setOk('')
      await api(caminho, { method: 'POST', body: corpo })
      setOk(mensagem)
      carregar(); aoMudar()
    } catch (e: any) { setErro(e.message) }
  }

  if (!lote) return <Modal titulo={`Lote ${id}`} onFechar={fechar}><div className="carregando">Carregando…</div></Modal>

  return (
    <Modal titulo={`Lote ${lote.numero} — ${brl(lote.valor_total)}`} onFechar={fechar} largo>
      {erro && <div className="erro">{erro}</div>}
      {ok && <div className="ok">{ok}</div>}
      <p className="muted">
        <Marca e={lote.estado} /> · data alvo {dataBR(lote.data_alvo)} · {lote.quantidade} ordem(ns)
        {lote.aprovado_por && <> · autorizado pelo usuário {lote.aprovado_por}</>}
      </p>

      <div className="botoes" style={{ justifyContent: 'flex-start' }}>
        {lote.estado === 'PREPARADO' &&
          <button onClick={() => chamar(`/bancario/lotes/${lote.id}/enviar-aprovacao`, undefined, 'Enviado para aprovação')}>
            Enviar para aprovação</button>}
        {['PREPARADO', 'AGUARDANDO_AUTORIZACAO'].includes(lote.estado) &&
          <button className="primario" onClick={() => chamar(`/bancario/lotes/${lote.id}/autorizar`, undefined, 'Lote autorizado')}>
            Autorizar</button>}
        {lote.estado === 'AUTORIZADO' &&
          <button className="primario" onClick={() => chamar(`/bancario/lotes/${lote.id}/remessa`, undefined, 'Remessa CNAB gerada')}>
            Gerar remessa CNAB 240</button>}
        {['AUTORIZADO', 'ENVIADO'].includes(lote.estado) &&
          <button onClick={() => chamar(`/bancario/canais/lotes/${lote.id}/transmitir-api`, undefined, 'Ordens enviadas pela API do banco')}>
            Transmitir pela API do banco</button>}
      </div>

      {remessas.length > 0 && (
        <>
          <h2 style={{ marginTop: 16 }}>Remessas</h2>
          <div className="tabela">
            <table>
              <thead><tr><th>Seq.</th><th>Arquivo</th><th>Estado</th><th className="num">Registros</th>
                <th className="num">Valor</th><th>Protocolo</th><th>Transmitida</th><th></th></tr></thead>
              <tbody>
                {remessas.map(r => (
                  <tr key={r.id}>
                    <td>{r.sequencial}</td><td>{r.nome_arquivo}</td><td><Marca e={r.estado} /></td>
                    <td className="num">{r.quantidade_registros}</td><td className="num">{brl(r.valor_total)}</td>
                    <td>{r.protocolo ?? '—'}</td>
                    <td>{r.transmitida_em ? new Date(r.transmitida_em).toLocaleString('pt-BR') : '—'}</td>
                    <td className="acoes">
                      <button className="pequeno" onClick={() => baixar(`/bancario/remessas/${r.id}/arquivo`)
                        .catch(e => setErro(e.message))}>Baixar</button>
                      {r.estado === 'GERADA' && <button className="pequeno primario"
                        onClick={() => chamar(`/bancario/remessas/${r.id}/transmitir`, undefined, 'Remessa transmitida')}>
                        Transmitir</button>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      <h2 style={{ marginTop: 16 }}>Ordens</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>Nosso nº</th><th>Meio</th><th>Agendada</th><th className="num">Valor</th>
            <th>Estado</th><th>Ocorrência</th><th>Baixa</th></tr></thead>
          <tbody>
            {(lote.ordens ?? []).map(o => (
              <tr key={o.id}>
                <td>{o.seu_numero}</td><td>{o.meio}</td><td>{dataBR(o.data_agendada)}</td>
                <td className="num">{brl(o.valor)}</td><td><Marca e={o.estado} /></td>
                <td style={{ whiteSpace: 'normal' }}>
                  {o.ocorrencia_codigo ? `${o.ocorrencia_codigo} · ${o.ocorrencia_mensagem}` : '—'}</td>
                <td>{o.baixa_id ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {!['ENVIADO', 'PROCESSADO', 'CANCELADO'].includes(lote.estado) && (
        <div className="form" style={{ marginTop: 16 }}>
          <label className="span3">Motivo do cancelamento
            <input value={motivo} onChange={e => setMotivo(e.target.value)} /></label>
          <div className="span1" style={{ display: 'flex', alignItems: 'end' }}>
            <button className="perigo" disabled={motivo.trim().length < 5}
              onClick={() => chamar(`/bancario/lotes/${lote.id}/cancelar`, { motivo }, 'Lote cancelado')}>
              Cancelar lote</button>
          </div>
        </div>
      )}
    </Modal>
  )
}

// ---- Retornos, ordens e conciliação -------------------------------------------------

export function Retornos() {
  const [convenios, setConvenios] = useState<Convenio[]>([])
  const [convenio, setConvenio] = useState<number | ''>('')
  const [retornos, setRetornos] = useState<any[]>([])
  const [ordens, setOrdens] = useState<Ordem[]>([])
  const [estado, setEstado] = useState('')
  const [arquivo, setArquivo] = useState<File | null>(null)
  const [detalhe, setDetalhe] = useState<Ordem | null>(null)
  const [conciliacao, setConciliacao] = useState<any | null>(null)
  const [contas, setContas] = useState<any[]>([])
  const [periodo, setPeriodo] = useState({ de: hoje(-30), ate: hoje() })
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const entrada = useRef<HTMLInputElement>(null)

  const carregar = useCallback(() => {
    api<any[]>('/bancario/retornos').then(setRetornos).catch(e => setErro(e.message))
    api<Ordem[]>(`/bancario/ordens${estado ? `?estado=${estado}` : ''}`).then(setOrdens).catch(() => undefined)
  }, [estado])

  useEffect(() => {
    api<Convenio[]>('/bancario/convenios').then(c => { setConvenios(c); if (c[0]) setConvenio(c[0].id) })
      .catch(() => undefined)
    api<any[]>('/financeiro/contas').then(setContas).catch(() => undefined)
    carregar()
  }, [carregar])

  const importar = async () => {
    if (!arquivo || !convenio) { setErro('Escolha o convênio e o arquivo de retorno'); return }
    const dados = new FormData()
    dados.append('arquivo', arquivo)
    dados.append('convenio_id', String(convenio))
    try {
      setErro(''); setOk('')
      const r = await api<any>('/bancario/retornos', { form: dados })
      setOk(`Retorno processado: ${r.liquidadas} liquidada(s), ${r.aceitas} aceita(s), `
        + `${r.rejeitadas} rejeitada(s), ${r.nao_identificadas} não identificada(s). `
        + `Valor liquidado ${brl(r.valor_liquidado)}`)
      setArquivo(null)
      if (entrada.current) entrada.current.value = ''
      carregar()
    } catch (e: any) { setErro(e.message) }
  }

  const conciliar = async (contaId: number) => {
    try {
      setErro('')
      setConciliacao(await api(`/bancario/conciliar?conta_id=${contaId}&de=${periodo.de}&ate=${periodo.ate}`,
        { method: 'POST' }))
      carregar()
    } catch (e: any) { setErro(e.message) }
  }

  return (
    <>
      <div className="topo"><h1>Retornos, ordens e conciliação</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {ok && <div className="ok">{ok}</div>}

      <h2>Importar retorno</h2>
      <div className="filtros">
        <label>Convênio
          <select value={convenio} onChange={e => setConvenio(Number(e.target.value))} style={{ minWidth: 240 }}>
            {convenios.map(c => <option key={c.id} value={c.id}>{c.codigo} — {c.descricao}</option>)}
          </select>
        </label>
        <label>Arquivo de retorno (CNAB)
          <input ref={entrada} type="file" onChange={e => setArquivo(e.target.files?.[0] ?? null)} />
        </label>
        <button className="primario" onClick={importar}>Processar retorno</button>
      </div>

      <div className="tabela">
        <table>
          <thead><tr><th>#</th><th>Arquivo</th><th>Processado</th><th className="num">Itens</th>
            <th className="num">Liquidadas</th><th className="num">Aceitas</th><th className="num">Rejeitadas</th>
            <th className="num">Não ident.</th><th className="num">Valor liquidado</th></tr></thead>
          <tbody>
            {retornos.map(r => (
              <tr key={r.id}>
                <td>{r.id}</td><td>{r.nome_arquivo}</td>
                <td>{new Date(r.processado_em).toLocaleString('pt-BR')}</td>
                <td className="num">{r.quantidade_itens}</td><td className="num">{r.liquidadas}</td>
                <td className="num">{r.aceitas}</td><td className="num">{r.rejeitadas}</td>
                <td className="num">{r.nao_identificadas}</td><td className="num">{brl(r.valor_liquidado)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {retornos.length === 0 && <div className="vazio">Nenhum retorno processado.</div>}
      </div>

      <h2 style={{ marginTop: 20 }}>Ordens bancárias</h2>
      <div className="filtros">
        <label>Estado
          <select value={estado} onChange={e => setEstado(e.target.value)}>
            <option value="">Todos</option>
            {['PREPARADA', 'AUTORIZADA', 'ENVIADA', 'ACEITA', 'LIQUIDADA', 'CONCILIADA', 'REJEITADA',
              'DEVOLVIDA', 'CANCELADA', 'RESULTADO_DESCONHECIDO'].map(e => <option key={e}>{e}</option>)}
          </select>
        </label>
      </div>
      <div className="tabela">
        <table>
          <thead><tr><th>Nosso nº</th><th>Meio</th><th>Agendada</th><th className="num">Valor</th>
            <th className="num">Efetivado</th><th>Estado</th><th>Ocorrência</th><th>Liquidação</th><th></th></tr></thead>
          <tbody>
            {ordens.map(o => (
              <tr key={o.id}>
                <td>{o.seu_numero}</td><td>{o.meio}</td><td>{dataBR(o.data_agendada)}</td>
                <td className="num">{brl(o.valor)}</td>
                <td className="num">{o.valor_efetivado ? brl(o.valor_efetivado) : '—'}</td>
                <td><Marca e={o.estado} /></td>
                <td style={{ whiteSpace: 'normal' }}>
                  {o.ocorrencia_codigo ? `${o.ocorrencia_codigo} · ${o.ocorrencia_mensagem}` : '—'}</td>
                <td>{dataBR(o.data_liquidacao)}</td>
                <td className="acoes">
                  <button className="pequeno" onClick={() => api<Ordem>(`/bancario/ordens/${o.id}`)
                    .then(setDetalhe).catch(e => setErro(e.message))}>Abrir</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {ordens.length === 0 && <div className="vazio">Nenhuma ordem.</div>}
      </div>

      <h2 style={{ marginTop: 20 }}>Conciliação bancária</h2>
      <div className="filtros">
        <label>De<input type="date" value={periodo.de}
          onChange={e => setPeriodo({ ...periodo, de: e.target.value })} /></label>
        <label>Até<input type="date" value={periodo.ate}
          onChange={e => setPeriodo({ ...periodo, ate: e.target.value })} /></label>
        {contas.map(c => (
          <button key={c.id} onClick={() => conciliar(c.id)}>Conciliar {c.descricao}</button>
        ))}
      </div>
      {conciliacao && (
        <div className="card">
          <strong>Resultado</strong>
          <p className="muted">
            {conciliacao.ordens_liquidadas} ordem(ns) liquidada(s) × {conciliacao.transacoes_extrato} transação(ões)
            do extrato · {conciliacao.conciliadas} conciliada(s) · divergência {brl(conciliacao.divergencia_valor)}
          </p>
          {conciliacao.ordens_sem_extrato?.length > 0 && (
            <p className="muted">Sem correspondência no extrato: {conciliacao.ordens_sem_extrato
              .map((o: any) => o.seu_numero).join(', ')}</p>
          )}
          {conciliacao.extrato_sem_ordem?.length > 0 && (
            <p className="muted">No extrato sem ordem: {conciliacao.extrato_sem_ordem.length} movimento(s)</p>
          )}
        </div>
      )}

      {detalhe && <DetalheOrdem ordem={detalhe} fechar={() => setDetalhe(null)} aoMudar={carregar} />}
    </>
  )
}

function DetalheOrdem({ ordem, fechar, aoMudar }: { ordem: Ordem; fechar: () => void; aoMudar: () => void }) {
  const [atual, setAtual] = useState(ordem)
  const [liquidacao, setLiquidacao] = useState({ data_liquidacao: hoje(), valor: ordem.valor, evidencia: '' })
  const [motivo, setMotivo] = useState('')
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')

  const chamar = async (caminho: string, corpo?: unknown, mensagem = 'Feito') => {
    try {
      setErro(''); setOk('')
      const r = await api<Ordem>(caminho, { method: 'POST', body: corpo })
      setAtual(r)
      setOk(mensagem)
      aoMudar()
    } catch (e: any) { setErro(e.message) }
  }

  return (
    <Modal titulo={`Ordem ${atual.seu_numero} — ${brl(atual.valor)}`} onFechar={fechar} largo>
      {erro && <div className="erro">{erro}</div>}
      {ok && <div className="ok">{ok}</div>}
      <p className="muted">
        <Marca e={atual.estado} /> · {atual.meio} · agendada para {dataBR(atual.data_agendada)}
        {atual.protocolo_banco && <> · protocolo {atual.protocolo_banco}</>}
        {atual.baixa_id && <> · baixa {atual.baixa_id}</>}
      </p>

      <div className="tabela">
        <table>
          <thead><tr><th>Quando</th><th>Origem</th><th>Estado</th><th>Mensagem</th></tr></thead>
          <tbody>
            {(atual.eventos ?? []).map((e, i) => (
              <tr key={i}>
                <td>{new Date(e.data).toLocaleString('pt-BR')}</td><td>{e.origem}</td><td>{e.estado}</td>
                <td style={{ whiteSpace: 'normal' }}>{e.mensagem ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {['ENVIADA', 'RECEBIDA_BANCO', 'ACEITA', 'RESULTADO_DESCONHECIDO', 'LIQUIDADA_PARCIAL']
        .includes(atual.estado) && (
        <>
          <h2 style={{ marginTop: 16 }}>Confirmar liquidação</h2>
          <p className="muted">Só com evidência — é esta confirmação que baixa o título.</p>
          <div className="form">
            <label className="span1">Data<input type="date" value={liquidacao.data_liquidacao}
              onChange={e => setLiquidacao({ ...liquidacao, data_liquidacao: e.target.value })} /></label>
            <label className="span1">Valor<input type="number" value={liquidacao.valor}
              onChange={e => setLiquidacao({ ...liquidacao, valor: Number(e.target.value) })} /></label>
            <label className="span2">Evidência (protocolo, comprovante, E2E)
              <input value={liquidacao.evidencia}
                onChange={e => setLiquidacao({ ...liquidacao, evidencia: e.target.value })} /></label>
          </div>
          <div className="botoes">
            <button className="primario" disabled={liquidacao.evidencia.trim().length < 3}
              onClick={() => chamar(`/bancario/ordens/${atual.id}/liquidar`, liquidacao, 'Liquidação confirmada')}>
              Confirmar liquidação</button>
            <button onClick={() => chamar(`/bancario/canais/ordens/${atual.id}/consultar`, undefined, 'Consulta feita')}>
              Consultar no banco</button>
          </div>
        </>
      )}

      {['LIQUIDADA', 'LIQUIDADA_PARCIAL', 'CONCILIADA'].includes(atual.estado) && (
        <div className="botoes">
          <button onClick={() => baixar(`/bancario/ordens/${atual.id}/comprovante`).catch(() => undefined)}>
            Baixar comprovante (PDF)</button>
        </div>
      )}

      {['REJEITADA', 'DEVOLVIDA'].includes(atual.estado) && (
        <div className="botoes">
          <button className="primario"
            onClick={() => chamar(`/bancario/ordens/${atual.id}/reprocessar`, {}, 'Ordem liberada para novo lote')}>
            Reprocessar</button>
        </div>
      )}

      {!['LIQUIDADA', 'CONCILIADA', 'CANCELADA'].includes(atual.estado) && (
        <div className="form" style={{ marginTop: 12 }}>
          <label className="span3">Motivo do cancelamento
            <input value={motivo} onChange={e => setMotivo(e.target.value)} /></label>
          <div className="span1" style={{ display: 'flex', alignItems: 'end' }}>
            <button className="perigo" disabled={motivo.trim().length < 5}
              onClick={() => chamar(`/bancario/ordens/${atual.id}/cancelar`, { motivo }, 'Cancelamento registrado')}>
              Cancelar</button>
          </div>
        </div>
      )}
    </Modal>
  )
}

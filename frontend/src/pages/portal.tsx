import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje, num } from '../api'
import Modal from '../components/Modal'
import { rotuloCodigo } from '../rotulos'

type Item = {
  item: number; produto_id: number | null; descricao: string; unidade: string; quantidade: number
  valor_estimado: number; centro_custo_id: number | null; data_necessidade: string | null
  marca_preferida: string | null; aceita_substituto: boolean; observacao: string | null
  saldo_disponivel: number | null; quantidade_recebida: number; quantidade_aceita: number
  quantidade_avariada: number
}
type Solicitacao = {
  id: number; numero: number; tipo: string; estado: string; titulo: string; prioridade: string
  solicitante_id: number; centro_custo_id: number | null; natureza_id: number | null
  valor_estimado: number; data_necessidade: string | null; requisicao_id: number | null
  titulo_financeiro_id: number | null; atendida_por_estoque: boolean; motivo_recusa: string | null
  enviada_em: string | null; encerrada_em: string | null; criado_em: string
  justificativa?: string; motivo_urgencia?: string | null; comprovante?: string | null
  documento_numero?: string | null; vencimento?: string | null; itens?: Item[]
  rateios?: { centro_custo_id: number; percentual: number; valor: number }[]
}
type Catalogo = {
  produto_id: number; codigo: string; descricao: string; unidade: string; preco_referencia: number
  saldo_disponivel: number; disponivel_no_estoque: boolean
}

const CLASSE: Record<string, string> = {
  RASCUNHO: 'ABERTO', EM_APROVACAO: 'EM_APROVACAO', APROVADA: 'APROVADO', REPROVADA: 'CANCELADO',
  DEVOLVIDA: 'APROVADO', EM_COMPRAS: 'EM_COTACAO', EM_FINANCEIRO: 'EM_COTACAO', ATENDIDA: 'FATURADO',
  RECEBIDA: 'PARCIAL', ENCERRADA: 'FATURADO', CANCELADA: 'CANCELADO',
}
const Marca = ({ e }: { e: string }) => <span className={`status ${CLASSE[e] ?? ''}`}>{rotuloCodigo(e)}</span>

const VAZIA = {
  tipo: 'COMPRA', titulo: '', justificativa: '', prioridade: 'NORMAL', motivo_urgencia: '',
  centro_custo_id: null as number | null, natureza_id: null as number | null,
  data_necessidade: hoje(15), endereco_entrega: '', fornecedor_sugerido_id: null as number | null,
  documento_numero: '', vencimento: '', data_ocorrencia: '', comprovante: '', valor_estimado: 0,
  observacao: '', itens: [] as any[], rateios: [] as any[],
}

export default function Portal() {
  const [painel, setPainel] = useState<any>(null)
  const [lista, setLista] = useState<Solicitacao[]>([])
  const [minhas, setMinhas] = useState(true)
  const [nova, setNova] = useState<any | null>(null)
  const [abrindo, setAbrindo] = useState<number | null>(null)
  const [catalogo, setCatalogo] = useState<Catalogo[]>([])
  const [busca, setBusca] = useState('')
  const [centros, setCentros] = useState<any[]>([])
  const [naturezas, setNaturezas] = useState<any[]>([])
  const [fornecedores, setFornecedores] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')

  const carregar = useCallback(() => {
    api('/portal/painel').then(setPainel).catch(e => setErro(e.message))
    api<Solicitacao[]>(`/portal/solicitacoes?minhas=${minhas}`).then(setLista).catch(e => setErro(e.message))
  }, [minhas])

  useEffect(() => {
    carregar()
    api<any[]>('/contabil/centros-custo').then(setCentros).catch(() => undefined)
    api<any[]>('/cadastros/naturezas').then(setNaturezas).catch(() => undefined)
    api<any[]>('/cadastros/parceiros?eh_fornecedor=true').then(setFornecedores).catch(() => undefined)
  }, [carregar])

  const buscarCatalogo = useCallback(() => {
    api<Catalogo[]>(`/portal/catalogo?limite=50${busca ? `&q=${encodeURIComponent(busca)}` : ''}`)
      .then(setCatalogo).catch(e => setErro(e.message))
  }, [busca])

  const salvar = async () => {
    const corpo = {
      ...nova,
      vencimento: nova.vencimento || null,
      data_ocorrencia: nova.data_ocorrencia || null,
      data_necessidade: nova.data_necessidade || null,
      motivo_urgencia: nova.motivo_urgencia || null,
      comprovante: nova.comprovante || null,
      documento_numero: nova.documento_numero || null,
      endereco_entrega: nova.endereco_entrega || null,
    }
    try {
      setErro(''); setOk('')
      const s = nova.id
        ? await api<Solicitacao>(`/portal/solicitacoes/${nova.id}`, { method: 'PUT', body: corpo })
        : await api<Solicitacao>('/portal/solicitacoes', { body: corpo })
      setOk(`Solicitação ${s.numero} salva como rascunho`)
      setNova(null)
      carregar()
      setAbrindo(s.id)
    } catch (e: any) { setErro(e.message) }
  }

  const adicionarItem = (c?: Catalogo) => {
    setNova((n: any) => ({ ...n, itens: [...n.itens, {
      produto_id: c?.produto_id ?? null, descricao: c?.descricao ?? '', unidade: c?.unidade ?? 'UN',
      quantidade: 1, valor_estimado: c?.preco_referencia ?? 0, aceita_substituto: true,
      marca_preferida: '', observacao: '' }] }))
  }

  const ehCompra = nova?.tipo === 'COMPRA'

  return (
    <>
      <div className="topo">
        <h1>Portal do solicitante</h1>
        <button className="primario" onClick={() => { setNova({ ...VAZIA }); buscarCatalogo() }}>
          Nova solicitação</button>
      </div>
      {erro && <div className="erro">{erro}</div>}
      {ok && <div className="ok">{ok}</div>}

      {painel && (
        <div className="cards">
          <div className="card kpi"><div className="rotulo">Em aprovação</div><div className="valor">{painel.em_aprovacao}</div></div>
          <div className="card kpi"><div className="rotulo">Em compras</div><div className="valor">{painel.em_compras}</div></div>
          <div className="card kpi"><div className="rotulo">A receber</div><div className="valor">{painel.a_receber}</div></div>
          <div className="card kpi alerta"><div className="rotulo">Devolvidas</div><div className="valor">{painel.devolvidas}</div></div>
          <div className="card kpi"><div className="rotulo">Total</div><div className="valor">{painel.total}</div></div>
        </div>
      )}

      <div className="filtros">
        <label className="inline"><input type="checkbox" checked={minhas}
          onChange={e => setMinhas(e.target.checked)} /> Somente as minhas</label>
      </div>

      <div className="tabela">
        <table>
          <thead><tr><th>#</th><th>Tipo</th><th>Título</th><th>Prioridade</th><th className="num">Valor</th>
            <th>Necessidade</th><th>Estado</th><th>Documentos</th><th></th></tr></thead>
          <tbody>
            {lista.map(s => (
              <tr key={s.id}>
                <td>{s.numero}</td><td>{s.tipo}</td><td>{s.titulo}</td>
                <td>{s.prioridade}</td><td className="num">{brl(s.valor_estimado)}</td>
                <td>{dataBR(s.data_necessidade)}</td><td><Marca e={s.estado} /></td>
                <td>
                  {s.requisicao_id ? `Req ${s.requisicao_id}` : ''}
                  {s.titulo_financeiro_id ? `Título ${s.titulo_financeiro_id}` : ''}
                  {s.atendida_por_estoque ? 'estoque' : ''}
                  {!s.requisicao_id && !s.titulo_financeiro_id && !s.atendida_por_estoque ? '—' : ''}
                </td>
                <td className="acoes"><button className="pequeno" onClick={() => setAbrindo(s.id)}>Abrir</button></td>
              </tr>
            ))}
          </tbody>
        </table>
        {lista.length === 0 && <div className="vazio">Nenhuma solicitação.</div>}
      </div>

      {abrindo && <DetalheSolicitacao id={abrindo} fechar={() => setAbrindo(null)} aoMudar={carregar} />}

      {nova && (
        <Modal titulo={nova.id ? `Solicitação ${nova.numero}` : 'Nova solicitação'}
          onFechar={() => setNova(null)} largo>
          <div className="form">
            <label className="span1">Tipo
              <select value={nova.tipo} onChange={e => setNova({ ...nova, tipo: e.target.value })}>
                {['COMPRA', 'DESPESA', 'PAGAMENTO', 'REEMBOLSO'].map(t => <option key={t}>{t}</option>)}
              </select></label>
            <label className="span3">O que você precisa
              <input value={nova.titulo} onChange={e => setNova({ ...nova, titulo: e.target.value })} /></label>
            <label className="span4">Justificativa (finalidade, necessidade, consequência do atraso)
              <textarea rows={2} value={nova.justificativa}
                onChange={e => setNova({ ...nova, justificativa: e.target.value })} /></label>
            <label className="span1">Prioridade
              <select value={nova.prioridade} onChange={e => setNova({ ...nova, prioridade: e.target.value })}>
                {['NORMAL', 'URGENTE', 'EMERGENCIA'].map(p => <option key={p}>{p}</option>)}
              </select></label>
            {nova.prioridade !== 'NORMAL' && (
              <label className="span3">Motivo da urgência
                <input value={nova.motivo_urgencia ?? ''}
                  onChange={e => setNova({ ...nova, motivo_urgencia: e.target.value })} /></label>
            )}
            <label className="span2">Centro de custo
              <select value={nova.centro_custo_id ?? ''}
                onChange={e => setNova({ ...nova, centro_custo_id: e.target.value ? Number(e.target.value) : null })}>
                <option value="">—</option>
                {centros.map(c => <option key={c.id} value={c.id}>{c.codigo} - {c.descricao}</option>)}
              </select></label>
            <label className="span2">Data de necessidade
              <input type="date" value={nova.data_necessidade ?? ''}
                onChange={e => setNova({ ...nova, data_necessidade: e.target.value })} /></label>

            {ehCompra ? (
              <>
                <label className="span2">Endereço de entrega
                  <input value={nova.endereco_entrega ?? ''}
                    onChange={e => setNova({ ...nova, endereco_entrega: e.target.value })} /></label>
                <label className="span2">Fornecedor sugerido (não dispensa homologação)
                  <select value={nova.fornecedor_sugerido_id ?? ''}
                    onChange={e => setNova({ ...nova, fornecedor_sugerido_id: e.target.value ? Number(e.target.value) : null })}>
                    <option value="">—</option>
                    {fornecedores.map(f => <option key={f.id} value={f.id}>{f.nome}</option>)}
                  </select></label>
              </>
            ) : (
              <>
                <label className="span1">Valor estimado
                  <input type="number" value={nova.valor_estimado}
                    onChange={e => setNova({ ...nova, valor_estimado: Number(e.target.value) })} /></label>
                <label className="span1">Natureza financeira
                  <select value={nova.natureza_id ?? ''}
                    onChange={e => setNova({ ...nova, natureza_id: e.target.value ? Number(e.target.value) : null })}>
                    <option value="">—</option>
                    {naturezas.filter(n => n.tipo === 'DESPESA').map(n =>
                      <option key={n.id} value={n.id}>{n.codigo} - {n.descricao}</option>)}
                  </select></label>
                <label className="span1">Favorecido / fornecedor
                  <select value={nova.fornecedor_sugerido_id ?? ''}
                    onChange={e => setNova({ ...nova, fornecedor_sugerido_id: e.target.value ? Number(e.target.value) : null })}>
                    <option value="">—</option>
                    {fornecedores.map(f => <option key={f.id} value={f.id}>{f.nome}</option>)}
                  </select></label>
                <label className="span1">Nº da nota/fatura
                  <input value={nova.documento_numero ?? ''}
                    onChange={e => setNova({ ...nova, documento_numero: e.target.value })} /></label>
                <label className="span1">Vencimento
                  <input type="date" value={nova.vencimento ?? ''}
                    onChange={e => setNova({ ...nova, vencimento: e.target.value })} /></label>
                <label className="span1">Data da ocorrência
                  <input type="date" value={nova.data_ocorrencia ?? ''}
                    onChange={e => setNova({ ...nova, data_ocorrencia: e.target.value })} /></label>
                <label className="span2">Comprovante (referência do anexo)
                  <input value={nova.comprovante ?? ''}
                    onChange={e => setNova({ ...nova, comprovante: e.target.value })} /></label>
              </>
            )}
          </div>

          {ehCompra && (
            <>
              <h2 style={{ marginTop: 16 }}>Catálogo corporativo</h2>
              <div className="filtros">
                <label>Buscar
                  <input value={busca} onChange={e => setBusca(e.target.value)}
                    placeholder="cadeira, cimento…" /></label>
                <button onClick={buscarCatalogo}>Pesquisar</button>
                <button onClick={() => adicionarItem()}>Item não cadastrado</button>
              </div>
              <div className="tabela" style={{ maxHeight: 220, overflowY: 'auto' }}>
                <table>
                  <thead><tr><th>Código</th><th>Descrição</th><th>Un.</th><th className="num">Preço ref.</th>
                    <th className="num">Saldo</th><th></th></tr></thead>
                  <tbody>
                    {catalogo.map(c => (
                      <tr key={c.produto_id}>
                        <td>{c.codigo}</td><td>{c.descricao}</td><td>{c.unidade}</td>
                        <td className="num">{brl(c.preco_referencia)}</td>
                        <td className="num">{num(c.saldo_disponivel, 2)}</td>
                        <td className="acoes"><button className="pequeno" onClick={() => adicionarItem(c)}>
                          Adicionar</button></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {catalogo.length === 0 && <div className="vazio">Pesquise o catálogo.</div>}
              </div>

              <h2 style={{ marginTop: 16 }}>Itens da solicitação</h2>
              <div className="tabela">
                <table>
                  <thead><tr><th>#</th><th>Produto / descrição</th><th>Un.</th><th className="num">Qtd.</th>
                    <th className="num">Valor estimado</th><th>Marca</th><th>Substituto</th><th></th></tr></thead>
                  <tbody>
                    {nova.itens.map((i: any, idx: number) => (
                      <tr key={idx}>
                        <td>{idx + 1}</td>
                        <td><input value={i.descricao} style={{ minWidth: 220 }}
                          onChange={e => setNova({ ...nova, itens: nova.itens.map((x: any, k: number) =>
                            k === idx ? { ...x, descricao: e.target.value } : x) })} /></td>
                        <td><input style={{ width: 60 }} value={i.unidade}
                          onChange={e => setNova({ ...nova, itens: nova.itens.map((x: any, k: number) =>
                            k === idx ? { ...x, unidade: e.target.value } : x) })} /></td>
                        <td><input style={{ width: 90 }} type="number" value={i.quantidade}
                          onChange={e => setNova({ ...nova, itens: nova.itens.map((x: any, k: number) =>
                            k === idx ? { ...x, quantidade: Number(e.target.value) } : x) })} /></td>
                        <td><input style={{ width: 110 }} type="number" value={i.valor_estimado}
                          onChange={e => setNova({ ...nova, itens: nova.itens.map((x: any, k: number) =>
                            k === idx ? { ...x, valor_estimado: Number(e.target.value) } : x) })} /></td>
                        <td><input style={{ width: 100 }} value={i.marca_preferida ?? ''}
                          onChange={e => setNova({ ...nova, itens: nova.itens.map((x: any, k: number) =>
                            k === idx ? { ...x, marca_preferida: e.target.value } : x) })} /></td>
                        <td><input type="checkbox" checked={i.aceita_substituto}
                          onChange={e => setNova({ ...nova, itens: nova.itens.map((x: any, k: number) =>
                            k === idx ? { ...x, aceita_substituto: e.target.checked } : x) })} /></td>
                        <td className="acoes"><button className="pequeno perigo"
                          onClick={() => setNova({ ...nova,
                            itens: nova.itens.filter((_: any, k: number) => k !== idx) })}>Remover</button></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {nova.itens.length === 0 && <div className="vazio">Adicione itens do catálogo ou descreva o que precisa.</div>}
              </div>
            </>
          )}

          <div className="botoes"><button className="primario" onClick={salvar}>Salvar rascunho</button></div>
        </Modal>
      )}
    </>
  )
}

function DetalheSolicitacao({ id, fechar, aoMudar }: { id: number; fechar: () => void; aoMudar: () => void }) {
  const [s, setS] = useState<Solicitacao | null>(null)
  const [timeline, setTimeline] = useState<any[]>([])
  const [envio, setEnvio] = useState<any | null>(null)
  const [locais, setLocais] = useState<any[]>([])
  const [recebimento, setRecebimento] = useState<any>({ item: 1, data_recebimento: hoje(),
    quantidade_entregue: 1, quantidade_aceita: 1, quantidade_avariada: 0,
    observacao_divergencia: '', evidencia: '' })
  const [motivo, setMotivo] = useState('')
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')

  const carregar = useCallback(() => {
    api<Solicitacao>(`/portal/solicitacoes/${id}`).then(setS).catch(e => setErro(e.message))
    api<any>(`/portal/solicitacoes/${id}/acompanhamento`).then(r => setTimeline(r.timeline))
      .catch(() => undefined)
  }, [id])

  useEffect(() => {
    carregar()
    api<any[]>('/estoque/locais').then(setLocais).catch(() => undefined)
  }, [carregar])

  const chamar = async (caminho: string, corpo?: unknown, mensagem = 'Feito') => {
    try {
      setErro(''); setOk('')
      const r = await api<any>(caminho, { method: 'POST', body: corpo })
      if (caminho.endsWith('/enviar')) setEnvio(r)
      setOk(mensagem)
      carregar(); aoMudar()
    } catch (e: any) { setErro(e.message) }
  }

  if (!s) return <Modal titulo={`Solicitação ${id}`} onFechar={fechar}><div className="carregando">Carregando…</div></Modal>

  return (
    <Modal titulo={`Solicitação ${s.numero} — ${s.titulo}`} onFechar={fechar} largo>
      {erro && <div className="erro">{erro}</div>}
      {ok && <div className="ok">{ok}</div>}
      <p className="muted">
        <Marca e={s.estado} /> · {s.tipo} · {s.prioridade} · valor estimado {brl(s.valor_estimado)}
        {s.data_necessidade && <> · precisa até {dataBR(s.data_necessidade)}</>}
        {s.motivo_recusa && <> · <span className="vencido">{s.motivo_recusa}</span></>}
      </p>
      <p className="muted">{s.justificativa}</p>

      <div className="botoes" style={{ justifyContent: 'flex-start' }}>
        {['RASCUNHO', 'DEVOLVIDA'].includes(s.estado) &&
          <button className="primario" onClick={() => chamar(`/portal/solicitacoes/${s.id}/enviar`, undefined,
            'Enviada para aprovação')}>Enviar para aprovação</button>}
        {s.estado === 'APROVADA' && s.tipo === 'COMPRA' && (
          <>
            <button className="primario" onClick={() => chamar(`/portal/solicitacoes/${s.id}/gerar-requisicao`,
              undefined, 'Requisição de compra criada')}>Gerar requisição de compra</button>
            {locais[0] && <button onClick={() => chamar(
              `/portal/solicitacoes/${s.id}/atender-estoque?local_id=${locais[0].id}`, undefined,
              'Atendida pelo estoque')}>Atender pelo estoque ({locais[0].codigo})</button>}
          </>
        )}
        {s.estado === 'APROVADA' && s.tipo !== 'COMPRA' &&
          <button className="primario" onClick={() => chamar(`/portal/solicitacoes/${s.id}/gerar-titulo`, {},
            'Título a pagar criado')}>Gerar título a pagar</button>}
      </div>

      {envio?.estoque?.length > 0 && (
        <div className="card" style={{ marginTop: 12 }}>
          <strong>Consulta ao estoque no envio</strong>
          <div className="tabela" style={{ marginTop: 8 }}>
            <table>
              <thead><tr><th>Item</th><th>Descrição</th><th className="num">Solicitado</th>
                <th className="num">Disponível</th><th>Atende pelo estoque?</th></tr></thead>
              <tbody>
                {envio.estoque.map((e: any) => (
                  <tr key={e.item}><td>{e.item}</td><td>{e.descricao}</td>
                    <td className="num">{num(e.quantidade_solicitada, 2)}</td>
                    <td className="num">{num(e.saldo_disponivel, 2)}</td>
                    <td>{e.atende_pelo_estoque ? 'sim' : 'não'}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {s.itens && s.itens.length > 0 && (
        <>
          <h2 style={{ marginTop: 16 }}>Itens</h2>
          <div className="tabela">
            <table>
              <thead><tr><th>#</th><th>Descrição</th><th>Un.</th><th className="num">Qtd.</th>
                <th className="num">Estimado</th><th className="num">Saldo</th><th className="num">Recebido</th>
                <th className="num">Aceito</th><th className="num">Avariado</th></tr></thead>
              <tbody>
                {s.itens.map(i => (
                  <tr key={i.item}>
                    <td>{i.item}</td><td>{i.descricao}</td><td>{i.unidade}</td>
                    <td className="num">{num(i.quantidade, 2)}</td>
                    <td className="num">{brl(i.valor_estimado)}</td>
                    <td className="num">{i.saldo_disponivel !== null ? num(i.saldo_disponivel, 2) : '—'}</td>
                    <td className="num">{num(i.quantidade_recebida, 2)}</td>
                    <td className="num">{num(i.quantidade_aceita, 2)}</td>
                    <td className="num">{num(i.quantidade_avariada, 2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      <h2 style={{ marginTop: 16 }}>Acompanhamento</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>Quando</th><th>Etapa</th><th>Estado</th><th>Responsável</th><th>Informação</th></tr></thead>
          <tbody>
            {timeline.map((e, i) => (
              <tr key={i}>
                <td>{e.data ? new Date(e.data).toLocaleString('pt-BR') : '—'}</td>
                <td>{e.etapa}</td><td>{e.estado}</td><td>{e.responsavel_id ?? '—'}</td>
                <td style={{ whiteSpace: 'normal' }}>{e.informacao ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {timeline.length === 0 && <div className="vazio">Sem movimentações.</div>}
      </div>

      {['EM_COMPRAS', 'APROVADA', 'RECEBIDA'].includes(s.estado) && s.tipo === 'COMPRA' && (
        <>
          <h2 style={{ marginTop: 16 }}>Confirmar recebimento</h2>
          <div className="form">
            <label className="span1">Item
              <select value={recebimento.item}
                onChange={e => setRecebimento({ ...recebimento, item: Number(e.target.value) })}>
                {(s.itens ?? []).map(i => <option key={i.item} value={i.item}>{i.item} - {i.descricao}</option>)}
              </select></label>
            <label className="span1">Data
              <input type="date" value={recebimento.data_recebimento}
                onChange={e => setRecebimento({ ...recebimento, data_recebimento: e.target.value })} /></label>
            <label className="span1">Entregue
              <input type="number" value={recebimento.quantidade_entregue}
                onChange={e => setRecebimento({ ...recebimento, quantidade_entregue: Number(e.target.value) })} /></label>
            <label className="span1">Aceito
              <input type="number" value={recebimento.quantidade_aceita}
                onChange={e => setRecebimento({ ...recebimento, quantidade_aceita: Number(e.target.value) })} /></label>
            <label className="span1">Avariado
              <input type="number" value={recebimento.quantidade_avariada}
                onChange={e => setRecebimento({ ...recebimento, quantidade_avariada: Number(e.target.value) })} /></label>
            <label className="span2">Observação da divergência
              <input value={recebimento.observacao_divergencia}
                onChange={e => setRecebimento({ ...recebimento, observacao_divergencia: e.target.value })} /></label>
            <label className="span1">Evidência
              <input value={recebimento.evidencia}
                onChange={e => setRecebimento({ ...recebimento, evidencia: e.target.value })} /></label>
          </div>
          <div className="botoes">
            <button className="primario" onClick={() => chamar(`/portal/solicitacoes/${s.id}/recebimento`,
              recebimento, 'Recebimento registrado')}>Confirmar recebimento</button>
          </div>
        </>
      )}

      {!['ATENDIDA', 'ENCERRADA', 'CANCELADA'].includes(s.estado) && (
        <div className="form" style={{ marginTop: 12 }}>
          <label className="span3">Motivo do cancelamento
            <input value={motivo} onChange={e => setMotivo(e.target.value)} /></label>
          <div className="span1" style={{ display: 'flex', alignItems: 'end' }}>
            <button className="perigo" disabled={motivo.trim().length < 5}
              onClick={() => chamar(`/portal/solicitacoes/${s.id}/cancelar`, { motivo }, 'Solicitação cancelada')}>
              Cancelar</button>
          </div>
        </div>
      )}
    </Modal>
  )
}

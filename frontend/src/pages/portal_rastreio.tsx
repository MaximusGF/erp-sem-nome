// claude-2 — 11/12/2026: rastreio do pedido no portal do cliente. Do pedido à fábrica até a montagem, como um
// rastreio de encomenda; depois, o pós-venda (reclamar com fotos, garantias e pesquisa), tudo dentro do pedido.
import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { brl, dataBR, num } from '../api'
import Modal from '../components/Modal'
import { arquivoBase64, criarApi, tentar } from './portal_externo'

const { api, baixar } = criarApi('cliente')
const B = '/portal-cliente'
const dataHora = (s?: string | null) => (s ? `${dataBR(s)}${s.length > 10 ? ` ${s.slice(11, 16)}` : ''}` : '')
const PERIODO: Record<string, string> = { MANHA: 'Manhã', TARDE: 'Tarde', QUALQUER: 'Qualquer horário' }

function useDados<T>(caminho: string | null, inicial: T): [T, () => void, string, (m: string) => void] {
  const [dados, setDados] = useState<T>(inicial)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { if (caminho) api<T>(caminho).then(setDados).catch(e => setErro(e.message)) }, [caminho])
  useEffect(carregar, [carregar])
  return [dados, carregar, erro, setErro]
}

/** Config do portal para o menu: a loja virtual pode estar desligada na empresa. */
export function useConfigPortal() {
  const [cfg, setCfg] = useState<any | null>(null)
  useEffect(() => { api('/rastreio/config').then(setCfg).catch(() => setCfg({ loja_ativa: true })) }, [])
  return cfg
}

const Barra = ({ p }: { p: number }) => <div className="rst-barra" aria-label={`${p}% concluído`}><span style={{ width: `${p}%` }} /></div>

// ---- meus projetos --------------------------------------------------------------------------------------------------
export function MeusProjetos() {
  const [lista, , erro] = useDados<any[] | null>('/rastreio/pedidos', null)
  if (erro) return <div className="erro">{erro}</div>
  if (!lista) return <div className="carregando">Carregando…</div>
  return (
    <>
      <div className="topo"><h1>Meus pedidos</h1><span className="muted">Acompanhe cada etapa, da fábrica até a montagem.</span></div>
      {lista.length === 0 && <div className="vazio">Você ainda não tem pedidos conosco.</div>}
      <div className="rst-projetos">
        {lista.map(p => (
          <Link key={p.id} to={`${B}/meus-projetos/${p.id}`} className="card rst-cartao">
            <span className="rst-marca">{p.marca}</span>
            <h3>{p.projeto || `Pedido ${p.numero}`}</h3>
            <span className="muted">Pedido {p.numero} · {p.situacao}</span>
            <Barra p={p.progresso} />
            <div><strong>{p.etapa_atual_nome}</strong>{p.data_prometida && <span className="muted"> · previsão de entrega {dataBR(p.data_prometida)}</span>}</div>
            {p.proximo_agendamento && <span className="muted">{p.proximo_agendamento.tipo}: {dataBR(p.proximo_agendamento.data)}{p.proximo_agendamento.janela ? ` (${p.proximo_agendamento.janela})` : ''}</span>}
            {p.avisos_nao_lidos > 0 && <span className="alerta" style={{ margin: 0 }}>{p.avisos_nao_lidos} novidade(s)</span>}
          </Link>
        ))}
      </div>
    </>
  )
}

// ---- um pedido ------------------------------------------------------------------------------------------------------
function Trilha({ etapas }: { etapas: any[] }) {
  const classe: Record<string, string> = { CONCLUIDA: 'feita', PARCIAL: 'parcial', ATUAL: 'atual', PENDENTE: 'pendente' }
  return (
    <div className="rst-trilha">
      {etapas.map((e, i) => (
        <div key={e.codigo} className={`rst-etapa ${classe[e.situacao] ?? 'pendente'}`}>
          <div className="rst-ponto" aria-hidden>{e.situacao === 'CONCLUIDA' ? '✓' : i + 1}</div>
          <div>
            <div className="rst-nome">{e.nome}{e.situacao === 'ATUAL' && <span className="muted"> · etapa atual</span>}
              {e.situacao === 'PARCIAL' && e.itens_total && <span className="muted"> · {e.itens_concluidos} de {e.itens_total} itens</span>}</div>
            <div className="rst-info">
              {e.situacao === 'PENDENTE' || e.situacao === 'ATUAL' ? e.explicacao : <>
                {dataHora(e.data)}{e.detalhe && e.detalhe !== 'Deduzida da etapa seguinte' ? `${e.data ? ' · ' : ''}${e.detalhe}` : ''}</>}
            </div>
          </div>
        </div>
      ))}
    </div>
  )
}

export function Projeto() {
  const { id } = useParams()
  const [d, recarregar, erro, setErro] = useDados<any>(`/rastreio/pedidos/${id}`, null)
  const [reclamar, setReclamar] = useState<number | 0 | null>(null)
  const [agenda, setAgenda] = useState<any | null>(null)
  const [ciencia, setCiencia] = useState<any | null>(null)
  const cfg = useConfigPortal()
  if (erro && !d) return <div className="erro">{erro}</div>
  if (!d) return <div className="carregando">Carregando…</div>
  const avisoPrazo = d.avisos.find((a: any) => a.id === d.prazo_aviso_pendente)
  return (
    <>
      <div className="topo"><div><span className="rst-marca muted">{d.marca}</span><h1>{d.projeto || `Pedido ${d.numero}`}</h1>
        <span className="muted">Pedido {d.numero}{d.loja ? ` · ${d.loja}` : ''} · {d.situacao}</span></div>
        <Link to={`${B}/meus-projetos`}>Voltar aos pedidos</Link></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="card rst-destaque">
        <div><span className="muted">Etapa atual</span><br /><strong>{d.etapa_atual_nome}</strong></div>
        <div><span className="muted">Previsão de entrega</span><br /><strong>{d.data_prometida ? dataBR(d.data_prometida) : 'a definir'}</strong><br /><span className="muted">{d.prazo_origem}</span></div>
        {d.proximo_agendamento && <div><span className="muted">{d.proximo_agendamento.tipo}</span><br /><strong>{dataBR(d.proximo_agendamento.data)}</strong>{d.proximo_agendamento.janela && <span className="muted"> {d.proximo_agendamento.janela}</span>}</div>}
        <div style={{ flex: 1, minWidth: 200 }}><span className="muted">{d.progresso}% concluído</span><Barra p={d.progresso} /></div>
      </div>
      {avisoPrazo && <div className="alerta">{avisoPrazo.mensagem}
        <div className="botoes"><button className="pequeno primario" onClick={() => setCiencia({ id: avisoPrazo.id, decisao: 'CIENTE', resposta: '' })}>Responder</button></div></div>}
      {d.pesquisa_pendente && <Pesquisa id={d.pesquisa_pendente.id} momento={d.pesquisa_pendente.momento} feito={recarregar} />}
      {d.proposta.pode_aprovar && <div className="card">
        <h3>Sua proposta está pronta</h3>
        <p>Valor total <strong>{brl(d.proposta.valor)}</strong>{Number(d.proposta.entrada) > 0 && <> · entrada de {brl(d.proposta.entrada)}</>}{d.proposta.parcelas > 1 && <> em {d.proposta.parcelas} parcelas</>}.
          Ao aprovar, a loja prepara o contrato para assinatura.</p>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/rastreio/pedidos/${id}/aprovar-proposta`, { method: 'POST' }), setErro, recarregar)}>Aprovar a proposta</button></div>
      </div>}

      <div className="duas-colunas" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 18 }}>
        <div className="card"><h3>Andamento</h3><Trilha etapas={d.etapas} /></div>
        <div style={{ display: 'grid', gap: 18, alignContent: 'start' }}>
          {(d.agenda.length > 0 || d.etapas.some((e: any) => e.codigo === 'CHEGOU' && e.situacao === 'CONCLUIDA')) && d.situacao === 'Em andamento' && <div className="card">
            <h3>Entrega e {d.instalacao ? 'instalação' : 'montagem'}</h3>
            {d.agenda.map((a: any) => <div key={a.id} className="linha-info" style={{ marginBottom: 8 }}>
              <strong>{a.tipo === 'ENTREGA' || a.tipo === 'RETIRADA' ? 'Entrega' : a.tipo === 'INSTALACAO' ? 'Instalação' : 'Montagem'}</strong> em {a.data_prevista ? dataBR(a.data_prevista) : 'data a definir'}{a.janela ? ` (${a.janela})` : ''}
              <div className="botoes"><button className="pequeno primario" onClick={() => setAgenda({ acao: 'CONFIRMA', execucao_id: a.id, quem_recebe: '' })}>Confirmar</button>
                <button className="pequeno" onClick={() => setAgenda({ acao: 'PREFERE', tipo: a.tipo === 'RETIRADA' ? 'ENTREGA' : a.tipo, data: '', periodo: 'QUALQUER' })}>Prefiro outra data</button></div></div>)}
            {d.agenda.length === 0 && <><p className="muted">Seu pedido chegou. Diga quando prefere receber e a loja confirma a data.</p>
              <div className="botoes"><button className="pequeno primario" onClick={() => setAgenda({ acao: 'PREFERE', tipo: 'ENTREGA', data: '', periodo: 'QUALQUER' })}>Escolher data de entrega</button>
                {d.com_montagem && <button className="pequeno" onClick={() => setAgenda({ acao: 'PREFERE', tipo: d.instalacao ? 'INSTALACAO' : 'MONTAGEM', data: '', periodo: 'QUALQUER' })}>Escolher data de {d.instalacao ? 'instalação' : 'montagem'}</button>}</div></>}
            {d.preferencias.length > 0 && <p className="muted">Último pedido seu: {d.preferencias[0].acao === 'CONFIRMA' ? 'confirmação' : 'preferência'} de {d.preferencias[0].tipo.toLowerCase()}{d.preferencias[0].data ? ` em ${dataBR(d.preferencias[0].data)}` : ''}.</p>}
          </div>}
          <div className="card"><h3>Precisa de ajuda?</h3>
            <p className="muted">Algo chegou com defeito, avariado, faltando ou a montagem não ficou boa? Conte para nós com fotos: o setor certo já recebe.</p>
            <div className="botoes">{d.pode_reclamar && <button className="primario" onClick={() => setReclamar(0)}>Relatar um problema</button>}
              {(d.whatsapp_loja || cfg?.whatsapp_loja) && <a className="rst-link-botao" href={`https://wa.me/55${String(d.whatsapp_loja || cfg?.whatsapp_loja).replace(/^55/, '')}`} target="_blank" rel="noreferrer">Falar com a loja no WhatsApp</a>}</div>
            {d.chamados.length > 0 && <ul>{d.chamados.map((c: any) => <li key={c.id}><Link to={`${B}/chamados`}>Solicitação {c.codigo}</Link> — {c.assunto} · {c.status.replace(/_/g, ' ').toLowerCase()}{c.prazo_resolucao ? ` · solução até ${dataBR(c.prazo_resolucao)}` : ''}</li>)}</ul>}
          </div>
        </div>
      </div>

      <h3>Itens do pedido</h3>
      <div className="tabela"><table><thead><tr><th>Item</th><th>Ambiente</th><th className="num">Qtd.</th><th>Onde está</th><th>Chegada prevista</th><th></th></tr></thead>
        <tbody>{d.itens.map((i: any) => <tr key={i.item}><td>{i.descricao}{i.acabamento ? <span className="muted"> · {i.acabamento}</span> : null}</td><td>{i.ambiente || '—'}</td>
          <td className="num">{num(i.quantidade, 2)} {i.unidade}</td><td>{i.etapa_nome}</td><td>{i.previsao_chegada ? dataBR(i.previsao_chegada) : '—'}</td>
          <td>{d.pode_reclamar && <button className="pequeno" onClick={() => setReclamar(i.item)}>Relatar problema</button>}</td></tr>)}</tbody></table></div>

      <h3>Documentos e pagamentos</h3>
      <div className="tabela"><table><thead><tr><th>Documento</th><th>Data</th><th className="num">Valor</th><th></th></tr></thead><tbody>
        {d.documentos.contrato && <tr><td>Contrato {d.documentos.contrato.numero}</td><td>{d.documentos.contrato.assinado_em ? `assinado em ${dataBR(d.documentos.contrato.assinado_em)}` : 'aguardando assinatura'}</td><td /><td /></tr>}
        {d.documentos.notas.map((n: any) => <tr key={`n${n.id}`}><td>Nota fiscal {n.numero}/{n.serie}</td><td>{dataBR(n.data)}</td><td className="num">{brl(n.valor)}</td>
          <td><button className="pequeno" onClick={() => tentar(() => baixar(`/notas/${n.id}/danfe`, `danfe-${n.numero}.pdf`), setErro)}>DANFE</button></td></tr>)}
        {d.documentos.titulos.map((t: any) => <tr key={`t${t.id}`}><td>Parcela {t.parcela}{t.vencido ? ' — vencida' : ''}</td><td>vence {dataBR(t.vencimento)}</td><td className="num">{brl(t.saldo)}</td>
          <td>{['ABERTO', 'PARCIAL'].includes(t.status) ? <Link to={`${B}/pagamentos`}>2ª via / Pix</Link> : <span className="muted">paga</span>}</td></tr>)}
        {d.documentos.externos.map((x: any, k: number) => <tr key={`x${k}`}><td>{x.tipo === 'TITULO' ? 'Parcela' : x.tipo === 'NFE' ? 'Nota fiscal' : 'Contrato'} {x.identificador}</td><td>{x.data ? dataBR(x.data) : ''}</td><td className="num">{x.valor ? brl(x.valor) : ''}</td><td /></tr>)}
      </tbody></table>
        {!d.documentos.contrato && !d.documentos.notas.length && !d.documentos.titulos.length && !d.documentos.externos.length && <div className="vazio">Os documentos aparecem aqui conforme forem emitidos.</div>}</div>

      {d.avisos.length > 0 && <><h3>Novidades do pedido</h3>
        <div className="tabela"><table><tbody>{d.avisos.map((a: any) => <tr key={a.id}><td style={{ width: 130 }}>{dataHora(a.data)}</td><td><strong>{a.titulo}</strong><br /><span className="muted">{a.mensagem}</span></td></tr>)}</tbody></table></div></>}

      {reclamar !== null && <Reclamar fid={Number(id)} item={reclamar || null} itens={d.itens} motivos={cfg?.motivos ?? []} fechar={() => setReclamar(null)} feito={recarregar} />}
      {agenda && <Modal titulo={agenda.acao === 'CONFIRMA' ? 'Confirmar a data marcada' : 'Quando você prefere?'} onFechar={() => setAgenda(null)} estreito>
        <div className="form">
          {agenda.acao === 'CONFIRMA' ? <label className="span4">Quem vai receber a equipe<input value={agenda.quem_recebe} onChange={e => setAgenda({ ...agenda, quem_recebe: e.target.value })} placeholder="Nome de quem estará no local" /></label> : <>
            <label className="span2">Data<input type="date" value={agenda.data} onChange={e => setAgenda({ ...agenda, data: e.target.value })} /></label>
            <label className="span2">Período<select value={agenda.periodo} onChange={e => setAgenda({ ...agenda, periodo: e.target.value })}>{Object.entries(PERIODO).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label></>}
          <label className="span4">Observação<textarea value={agenda.observacao ?? ''} onChange={e => setAgenda({ ...agenda, observacao: e.target.value })} placeholder="Portaria, horário do prédio, elevador de serviço…" /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/rastreio/pedidos/${id}/agenda`, { body: { ...agenda, data: agenda.data || null } }), setErro, () => { setAgenda(null); recarregar() })}>Enviar</button></div>
      </Modal>}
      {ciencia && <Modal titulo="Sua resposta à nova data" onFechar={() => setCiencia(null)} estreito>
        <div className="form">
          <label className="span4">Decisão<select value={ciencia.decisao} onChange={e => setCiencia({ ...ciencia, decisao: e.target.value })}><option value="CIENTE">Estou ciente</option><option value="CONCORDO">Concordo com a nova data</option><option value="DISCORDO">Não concordo</option></select></label>
          <label className="span4">Comentário (obrigatório se não concordar)<textarea value={ciencia.resposta} onChange={e => setCiencia({ ...ciencia, resposta: e.target.value })} /></label></div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/rastreio/avisos/${ciencia.id}/ciencia`, { body: { decisao: ciencia.decisao, resposta: ciencia.resposta || null } }), setErro, () => { setCiencia(null); recarregar() })}>Enviar resposta</button></div>
      </Modal>}
    </>
  )
}

function Reclamar({ fid, item, itens, motivos, fechar, feito }: { fid: number; item: number | null; itens: any[]; motivos: any[]; fechar: () => void; feito: () => void }) {
  const [f, setF] = useState<any>({ item: item ?? '', motivo: '', descricao: '' })
  const [fotos, setFotos] = useState<{ nome: string; conteudo: string; url: string }[]>([])
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState<any | null>(null)
  const anexar = async (lista: FileList | null) => {
    if (!lista) return
    const novas = await Promise.all(Array.from(lista).slice(0, 6 - fotos.length).map(async a => ({ nome: a.name, conteudo: await arquivoBase64(a), url: URL.createObjectURL(a) })))
    setFotos([...fotos, ...novas])
  }
  if (ok) return <Modal titulo="Recebemos o seu relato" onFechar={() => { fechar(); feito() }} estreito>
    <p>Sua solicitação <strong>nº {ok.codigo}</strong> já está com o setor de <strong>{ok.setor.toLowerCase()}</strong>.
      {ok.prazo_resolucao && <> O prazo para a solução é {dataBR(ok.prazo_resolucao)}.</>}
      {ok.garantia?.elegivel && <> O item está na garantia{ok.garantia.data_fim ? ` até ${dataBR(ok.garantia.data_fim)}` : ''}.</>}</p>
    <p className="muted">Você acompanha as respostas em Atendimento.</p>
    <div className="botoes"><button className="primario" onClick={() => { fechar(); feito() }}>Fechar</button></div>
  </Modal>
  return (
    <Modal titulo="Relatar um problema" onFechar={fechar}>
      {erro && <div className="erro">{erro}</div>}
      <div className="form">
        <label className="span2">Item<select value={f.item} onChange={e => setF({ ...f, item: e.target.value })}><option value="">O pedido todo</option>
          {itens.map(i => <option key={i.item} value={i.item}>{i.descricao}</option>)}</select></label>
        <label className="span2">O que aconteceu<select value={f.motivo} onChange={e => setF({ ...f, motivo: e.target.value })}><option value="">Escolha…</option>
          {motivos.map((m: any) => <option key={m.codigo} value={m.codigo}>{m.nome}</option>)}</select></label>
        <label className="span4">Conte com detalhes<textarea value={f.descricao} onChange={e => setF({ ...f, descricao: e.target.value })} rows={4} placeholder="Onde está o problema, quando percebeu…" /></label>
        <label className="span4">Fotos (até 6)<input type="file" accept="image/jpeg,image/png,image/webp,image/heic" multiple onChange={e => anexar(e.target.files)} /></label>
      </div>
      {fotos.length > 0 && <div className="rst-fotos">{fotos.map((x, k) => <img key={k} src={x.url} alt={x.nome} title="Clique para remover" onClick={() => setFotos(fotos.filter((_, j) => j !== k))} />)}</div>}
      <div className="botoes"><button className="primario" onClick={() => tentar(async () => setOk(await api(`/rastreio/pedidos/${fid}/reclamacoes`, {
        body: { item: f.item ? Number(f.item) : null, motivo: f.motivo, descricao: f.descricao, fotos: fotos.map(({ nome, conteudo }) => ({ nome, conteudo })) } })), setErro)}>Enviar</button></div>
    </Modal>
  )
}

function Pesquisa({ id, momento, feito }: { id: number; momento: string; feito: () => void }) {
  const [nota, setNota] = useState<number | null>(null)
  const [comentario, setComentario] = useState('')
  const [erro, setErro] = useState('')
  return (
    <div className="card">
      <h3>Como foi a {momento === 'MONTAGEM' ? 'montagem' : 'entrega'}?</h3>
      <p className="muted">De 0 a 10, quanto você recomendaria a nossa loja a um amigo?</p>
      <div className="rst-nota">{Array.from({ length: 11 }, (_, n) => <button key={n} className={`pequeno${nota === n ? ' escolhida' : ''}`} onClick={() => setNota(n)}>{n}</button>)}</div>
      {nota !== null && <div className="form" style={{ marginTop: 10 }}><label className="span4">{nota <= 6 ? 'O que não foi bom? (vamos resolver)' : 'Quer comentar algo? (opcional)'}
        <textarea value={comentario} onChange={e => setComentario(e.target.value)} /></label></div>}
      {erro && <div className="erro">{erro}</div>}
      {nota !== null && <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/rastreio/pesquisas/${id}`, { body: { nota, comentario: comentario || null } }), setErro, feito)}>Enviar</button></div>}
    </div>
  )
}

// ---- avisos e garantias ---------------------------------------------------------------------------------------------
export function Avisos() {
  const [lista, recarregar, erro, setErro] = useDados<any[]>('/rastreio/avisos', [])
  return (
    <>
      <div className="topo"><h1>Avisos</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><tbody>{lista.map(a => <tr key={a.id} style={{ fontWeight: a.lido ? 400 : 600 }}>
        <td style={{ width: 130 }}>{dataHora(a.data)}</td>
        <td>{a.titulo}<br /><span className="muted" style={{ fontWeight: 400 }}>{a.mensagem}</span></td>
        <td>{a.formalizacao_id && <Link to={`${B}/meus-projetos/${a.formalizacao_id}`}>Ver pedido</Link>}</td>
        <td>{!a.lido && <button className="pequeno" onClick={() => tentar(() => api(`/rastreio/avisos/${a.id}/lido`, { method: 'POST' }), setErro, recarregar)}>Marcar como lido</button>}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum aviso por enquanto.</div>}</div>
    </>
  )
}

export function Garantias() {
  const [lista, , erro] = useDados<any[]>('/rastreio/garantias', [])
  return (
    <>
      <div className="topo"><h1>Garantias</h1><span className="muted">Problema com um item na garantia? Relate pelo pedido, em Meus pedidos.</span></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Garantia</th><th>Início</th><th>Até</th><th>Situação</th></tr></thead>
        <tbody>{lista.map((g, k) => <tr key={k}><td>{g.tipo === 'LEGAL' ? 'Garantia legal (90 dias)' : 'Garantia do serviço'} — {g.descricao}</td><td>{dataBR(g.inicio)}</td><td>{dataBR(g.fim)}</td><td>{g.vigente ? 'Vigente' : 'Encerrada'}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma garantia registrada.</div>}</div>
    </>
  )
}


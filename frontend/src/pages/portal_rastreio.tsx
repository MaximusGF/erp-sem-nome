// claude-2 — rastreio do pedido no portal do cliente (11/12/2026; simplificado em 14/12/2026).
// Cada tela responde uma pergunta: "onde está o meu pedido e quando chega?". Por isso: uma frase do que aconteceu,
// uma data, e no máximo um botão com o que o cliente precisa fazer agora. As grandes etapas num trilho curto; itens,
// documentos, novidades e ajuda ficam recolhidos até o cliente abrir.
import { useCallback, useEffect, useState } from 'react'
import { Link, NavLink, useLocation, useNavigate, useParams } from 'react-router-dom'
import { brl, dataBR, num } from '../api'
import Modal from '../components/Modal'
import { arquivoBase64, criarApi, tentar } from './portal_externo'

const { api, baixar } = criarApi('cliente')
const B = '/portal-cliente'
const dataHora = (s?: string | null) => (s ? `${dataBR(s)}${s.length > 10 ? ` às ${s.slice(11, 16)}` : ''}` : '')
const PERIODO: Record<string, string> = { MANHA: 'Manhã', TARDE: 'Tarde', QUALQUER: 'Qualquer horário' }
const marcaCurta = (m?: string | null) => (m ?? '').split(' (')[0]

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

// ---- ícones (traço único de 1,6) -------------------------------------------------------------------------------------
const Icone = ({ d, tamanho = 18 }: { d: string; tamanho?: number }) => (
  <svg width={tamanho} height={tamanho} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.6}
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={d} /></svg>)
const CHECK = 'M5 12.5l4.2 4.2L19 7'
const SETA_BAIXO = 'M6 9l6 6 6-6'
const SETA_DIR = 'M9 6l6 6-6 6'
const SETA_ESQ = 'M15 6l-6 6 6 6'
const MENU = 'M4 7h16M4 12h16M4 17h16'

// ---- topo do portal --------------------------------------------------------------------------------------------------
const PRINCIPAIS = [B, `${B}/meus-projetos`, `${B}/pagamentos`, `${B}/chamados`, `${B}/avisos`]
const NOMES: Record<string, string> = { [`${B}/meus-projetos`]: 'Meus pedidos', [`${B}/pedidos`]: 'Compras na loja virtual' }

/** Topo do portal do cliente: logo do Grupo, os 5 itens do dia a dia e o resto em "Mais"; no celular, um menu só. */
export function MolduraCliente({ itens, children }: { itens: [string, string][]; children: React.ReactNode }) {
  const cfg = useConfigPortal()
  const navigate = useNavigate()
  const local = useLocation()
  const [me, setMe] = useState<any | null>(null)
  const [aberto, setAberto] = useState<'' | 'mais' | 'menu'>('')
  useEffect(() => { api('/auth/me').then(setMe).catch(() => undefined) }, [])
  useEffect(() => setAberto(''), [local.pathname])
  const lista = itens.filter(([r]) => !(r === `${B}/pedidos` && cfg?.loja_ativa === false)).map(([r, n]) => [r, NOMES[r] ?? n] as [string, string])
  const principais = PRINCIPAIS.map(r => lista.find(([x]) => x === r)).filter(Boolean) as [string, string][]
  const mais = lista.filter(([r]) => !PRINCIPAIS.includes(r))
  const naoLidos = cfg?.avisos_nao_lidos ?? 0
  const sair = async () => {
    try { await api('/auth/logout', { method: 'POST' }) } catch { /* sessão já encerrada */ }
    try { localStorage.removeItem('ptl_token_cliente') } catch { /* indisponível */ }
    navigate(`${B}/login`)
  }
  const link = ([r, n]: [string, string]) => <NavLink key={r} to={r} end={r === B} className={({ isActive }) => `ptl-link${isActive ? ' ativo' : ''}`}>
    {n}{r === `${B}/avisos` && naoLidos > 0 && <span className="ptl-selo" aria-label={`${naoLidos} não lidos`}>{naoLidos}</span>}</NavLink>
  return (
    <div className="ptl-pagina">
      <header className="ptl-topo">
        <div className="ptl-topo-linha">
          <Link to={B} className="ptl-logo" aria-label="Início — Grupo IJP"><img src="/marca/logo-ijp-olive.png" alt="Grupo IJP" width={104} height={50} /></Link>
          <nav className="ptl-nav" aria-label="Portal do cliente">
            {principais.map(link)}
            {mais.length > 0 && <div className="ptl-mais">
              <button className="ptl-link" aria-expanded={aberto === 'mais'} onClick={() => setAberto(aberto === 'mais' ? '' : 'mais')}>Mais <Icone d={SETA_BAIXO} tamanho={14} /></button>
              {aberto === 'mais' && <div className="ptl-menu" role="menu">{mais.map(link)}</div>}
            </div>}
          </nav>
          <div className="ptl-conta">
            <span className="muted">{me?.conta?.nome}</span>
            <button className="pequeno" onClick={sair}>Sair</button>
          </div>
          <button className="ptl-hamburguer" aria-label="Abrir o menu" aria-expanded={aberto === 'menu'} onClick={() => setAberto(aberto === 'menu' ? '' : 'menu')}>
            <Icone d={MENU} />{naoLidos > 0 && <span className="ptl-selo">{naoLidos}</span>}</button>
        </div>
        {aberto === 'menu' && <nav className="ptl-menu-celular" aria-label="Menu do portal">
          {[...principais, ...mais].map(link)}
          <div className="ptl-conta-celular"><span className="muted">{me?.conta?.nome}</span><button className="pequeno" onClick={sair}>Sair</button></div>
        </nav>}
      </header>
      <main className="conteudo ptl-conteudo">{children}</main>
    </div>
  )
}

// ---- trilho das grandes etapas ---------------------------------------------------------------------------------------
type Passo = { nome: string; estado: 'feito' | 'agora' | 'depois' }

/** As 11 etapas viram no máximo 6 que o cliente entende: compra, fábrica (ou separação), a caminho, Manaus, entrega, montagem. */
function passos(etapas: any[], instalacao: boolean): Passo[] {
  const tem = (c: string) => etapas.find(e => e.codigo === c)
  const grupos: [string, string[], string][] = [
    ['Compra', ['VENDA'], 'VENDA'],
    [tem('PEDIDO_FABRICA') ? 'Fábrica' : 'Separação', ['SEPARADO', 'PEDIDO_FABRICA', 'EM_PRODUCAO', 'FATURADO'], tem('FATURADO') ? 'FATURADO' : 'SEPARADO'],
    ['A caminho', ['EMBARCADO'], 'EMBARCADO'],
    ['Em Manaus', ['CHEGOU'], 'CHEGOU'],
    ['Entrega', ['ENTREGA_AGENDADA', 'ENTREGUE'], 'ENTREGUE'],
    [instalacao ? 'Instalação' : 'Montagem', ['MONTAGEM_AGENDADA', 'MONTADO'], 'MONTADO'],
  ]
  const out: Passo[] = []
  for (const [nome, codigos, fato] of grupos) {
    const do_grupo = etapas.filter(e => codigos.includes(e.codigo))
    if (!do_grupo.length) continue
    const feito = tem(fato)?.situacao === 'CONCLUIDA'
    const mexeu = do_grupo.some(e => e.situacao !== 'PENDENTE')
    out.push({ nome, estado: feito ? 'feito' : mexeu ? 'agora' : 'depois' })
  }
  const primeiro = out.findIndex(p => p.estado !== 'feito')
  return out.map((p, i) => (i === primeiro && p.estado === 'depois' ? { ...p, estado: 'agora' } : i > primeiro && primeiro >= 0 && p.estado === 'agora' ? { ...p, estado: 'depois' } : p))
}

function Trilho({ etapas, instalacao }: { etapas: any[]; instalacao: boolean }) {
  const lista = passos(etapas, instalacao)
  return (
    <ol className="rst-passos" aria-label="Etapas do pedido">
      {lista.map(p => <li key={p.nome} className={`rst-passo ${p.estado}`} aria-current={p.estado === 'agora' ? 'step' : undefined}>
        <span className="rst-bolinha">{p.estado === 'feito' ? <Icone d={CHECK} tamanho={14} /> : null}</span>
        <span className="rst-passo-nome">{p.nome}</span>
      </li>)}
    </ol>
  )
}

/** Cada etapa com a data e de onde veio, para quem quer o detalhe. */
function Etapas({ etapas }: { etapas: any[] }) {
  const feitas = etapas.filter(e => e.situacao === 'CONCLUIDA' || e.situacao === 'PARCIAL')
  return (
    <ul className="rst-historico">
      {feitas.map(e => <li key={e.codigo}><span className="rst-historico-data">{dataBR(e.data) || '—'}</span>
        <span><strong>{e.nome}</strong>{e.detalhe && e.detalhe !== 'Deduzida da etapa seguinte' && <span className="muted"> · {e.detalhe}</span>}</span></li>)}
    </ul>
  )
}

const dataDoPedido = (p: any) => {
  if (p.proximo_agendamento) return `${p.proximo_agendamento.tipo === 'Entrega agendada' ? 'Entrega' : p.proximo_agendamento.tipo.replace(' agendada', '')} marcada para ${dataBR(p.proximo_agendamento.data)}${p.proximo_agendamento.janela ? `, ${p.proximo_agendamento.janela}` : ''}`
  if (p.data_prometida && p.situacao === 'Em andamento') return `Entrega prevista até ${dataBR(p.data_prometida)}`
  return ''
}

// ---- meus pedidos ----------------------------------------------------------------------------------------------------
export function MeusProjetos() {
  const [lista, , erro] = useDados<any[] | null>('/rastreio/pedidos', null)
  if (erro) return <div className="erro">{erro}</div>
  if (!lista) return <div className="carregando">Carregando…</div>
  return <div className="rst-pagina"><h1 className="rst-titulo">Meus pedidos</h1><ListaPedidos lista={lista} /></div>
}

// ---- um pedido ------------------------------------------------------------------------------------------------------
function Secao({ titulo, resumo, children, aberta = false }: { titulo: string; resumo?: string; children: React.ReactNode; aberta?: boolean }) {
  return (
    <details className="rst-secao" open={aberta}>
      <summary><span>{titulo}</span>{resumo && <span className="muted">{resumo}</span>}<Icone d={SETA_BAIXO} /></summary>
      <div className="rst-secao-corpo">{children}</div>
    </details>
  )
}

export function Projeto() {
  const { id } = useParams()
  const fid = Number(id)
  const [d, recarregar, erro, setErro] = useDados<any>(`/rastreio/pedidos/${id}`, null)
  const [modal, setModal] = useState<'' | 'PRAZO' | 'CONTRATO' | 'PROPOSTA' | 'PESQUISA' | 'AGENDA' | 'PREFERE' | 'RECLAMAR'>('')
  const [item, setItem] = useState<number | null>(null)
  const cfg = useConfigPortal()
  if (erro && !d) return <div className="erro">{erro}</div>
  if (!d) return <div className="carregando">Carregando…</div>
  const fechar = () => setModal('')
  const feito = () => { setModal(''); recarregar() }
  const whats = d.whatsapp_loja || cfg?.whatsapp_loja
  const emAndamento = d.situacao === 'Em andamento'
  const semAgenda = emAndamento && d.agenda.length === 0 && d.etapas.some((e: any) => e.codigo === 'CHEGOU' && e.situacao === 'CONCLUIDA')
  const docs = d.documentos
  const nDocs = (docs.contrato ? 1 : 0) + docs.notas.length + docs.titulos.length + docs.externos.length + (d.contrato_assinatura ? 1 : 0)
  return (
    <div className="rst-pagina">
      <Link to={`${B}/meus-projetos`} className="rst-voltar"><Icone d={SETA_ESQ} tamanho={16} />Meus pedidos</Link>
      <header className="rst-cabecalho">
        <h1 className="rst-titulo">{d.projeto || `Pedido ${d.numero}`}</h1>
        <p className="muted">{marcaCurta(d.marca)} · Pedido {d.numero}{d.loja ? ` · ${d.loja}` : ''}</p>
      </header>
      {erro && <div className="erro">{erro}</div>}

      <section className="rst-agora" aria-label="Situação do pedido">
        <p className="rst-frase-grande">{d.frase}</p>
        {dataDoPedido(d) && <p className="rst-data">{dataDoPedido(d)}</p>}
        {d.acao && <button className="primario rst-botao" onClick={() => setModal(d.acao.codigo)}>{d.acao.texto}</button>}
        {!d.acao && semAgenda && <button className="primario rst-botao" onClick={() => setModal('PREFERE')}>Escolher a data de entrega</button>}
        {emAndamento && <Trilho etapas={d.etapas} instalacao={d.instalacao} />}
      </section>

      <div className="rst-secoes">
        {emAndamento && <Secao titulo="Andamento" resumo={`${d.etapas.filter((e: any) => e.situacao === 'CONCLUIDA').length} etapas concluídas`}><Etapas etapas={d.etapas} /></Secao>}
        <Secao titulo="Itens do pedido" resumo={`${d.itens.length} ${d.itens.length === 1 ? 'item' : 'itens'}`}>
          <ul className="rst-itens">{d.itens.map((i: any) => <li key={i.item}>
            <div><strong>{i.descricao}</strong><span className="muted">{[i.ambiente, `${num(i.quantidade, 2)} ${i.unidade}`].filter(Boolean).join(' · ')}</span></div>
            <div className="rst-itens-situacao"><span>{i.etapa_nome}</span>{i.previsao_chegada && <span className="muted">chega até {dataBR(i.previsao_chegada)}</span>}</div>
          </li>)}</ul>
        </Secao>
        <Secao titulo="Documentos e pagamentos" resumo={nDocs ? `${nDocs} ${nDocs === 1 ? 'documento' : 'documentos'}` : 'nenhum ainda'}>
          <ul className="rst-docs">
            {d.proposta.pode_aprovar && <li><span>Proposta · {brl(d.proposta.valor)}</span><button className="pequeno" onClick={() => setModal('PROPOSTA')}>Ver</button></li>}
            {d.contrato_assinatura && <li><span>Contrato · {d.contrato_assinatura.estado === 'CONCLUIDO' ? 'assinado' : d.contrato_assinatura.minha_situacao === 'ASSINADO' ? 'você já assinou' : `assinar até ${dataBR(d.contrato_assinatura.prazo)}`}</span>
              <button className="pequeno" onClick={() => tentar(() => baixar(`/rastreio/pedidos/${fid}/contrato`, `contrato-${d.numero}.pdf`), setErro)}>Ler</button></li>}
            {docs.contrato && !d.contrato_assinatura && <li><span>Contrato {docs.contrato.numero}{docs.contrato.assinado_em ? ` · assinado em ${dataBR(docs.contrato.assinado_em)}` : ''}</span></li>}
            {docs.notas.map((n: any) => <li key={`n${n.id}`}><span>Nota fiscal {n.numero} · {brl(n.valor)}</span>
              <button className="pequeno" onClick={() => tentar(() => baixar(`/notas/${n.id}/danfe`, `danfe-${n.numero}.pdf`), setErro)}>Baixar</button></li>)}
            {docs.titulos.map((t: any) => <li key={`t${t.id}`}><span>Parcela {t.parcela} · {brl(t.saldo)} · {['ABERTO', 'PARCIAL'].includes(t.status) ? `vence ${dataBR(t.vencimento)}${t.vencido ? ' (vencida)' : ''}` : 'paga'}</span>
              {['ABERTO', 'PARCIAL'].includes(t.status) && <Link to={`${B}/pagamentos`}>Pagar</Link>}</li>)}
            {docs.externos.map((x: any, k: number) => <li key={`x${k}`}><span>{x.tipo === 'TITULO' ? 'Parcela' : x.tipo === 'NFE' ? 'Nota fiscal' : 'Contrato'} {x.identificador}{x.valor ? ` · ${brl(x.valor)}` : ''}</span></li>)}
            {nDocs === 0 && !d.proposta.pode_aprovar && <li className="muted">Os documentos aparecem aqui conforme forem emitidos.</li>}
          </ul>
        </Secao>
        {d.avisos.length > 0 && <Secao titulo="Novidades" resumo={`${d.avisos.length}`}>
          <ul className="rst-historico">{d.avisos.map((a: any) => <li key={a.id}><span className="rst-historico-data">{dataBR(a.data)}</span>
            <span><strong>{a.titulo}</strong><span className="muted"> · {a.mensagem}</span></span></li>)}</ul>
        </Secao>}
      </div>

      <aside className="rst-ajuda" aria-label="Ajuda">
        <p>{d.pode_reclamar ? 'Algum problema com o pedido?' : 'Ficou com alguma dúvida?'}</p>
        <div className="rst-ajuda-acoes">
          {d.pode_reclamar && <button onClick={() => { setItem(null); setModal('RECLAMAR') }}>Relatar um problema</button>}
          {whats && <a className="rst-link-botao" href={`https://wa.me/55${String(whats).replace(/^55/, '')}`} target="_blank" rel="noreferrer">Falar com a loja no WhatsApp</a>}
        </div>
        {d.chamados.length > 0 && <ul className="rst-chamados">{d.chamados.map((c: any) => <li key={c.id}>
          <Link to={`${B}/chamados`}>Solicitação {c.codigo}</Link> <span className="muted">· {(SITUACAO_CHAMADO[c.status] ?? c.status).toLowerCase()}{c.prazo_resolucao ? ` · solução até ${dataBR(c.prazo_resolucao)}` : ''}</span></li>)}</ul>}
      </aside>

      {modal === 'PRAZO' && <Ciencia aviso={d.avisos.find((a: any) => a.id === d.acao?.aviso_id)} fechar={fechar} feito={feito} />}
      {modal === 'CONTRATO' && d.contrato_assinatura && <Assinar fid={fid} numero={d.numero} c={d.contrato_assinatura} fechar={fechar} feito={feito} />}
      {modal === 'PROPOSTA' && <Proposta fid={fid} p={d.proposta} fechar={fechar} feito={feito} />}
      {modal === 'PESQUISA' && d.pesquisa_pendente && <Pesquisa id={d.pesquisa_pendente.id} momento={d.pesquisa_pendente.momento} fechar={fechar} feito={feito} />}
      {(modal === 'AGENDA' || modal === 'PREFERE') && <Agenda fid={fid} d={d} execucao={modal === 'AGENDA' ? d.agenda.find((a: any) => a.id === d.acao?.execucao_id) : null} fechar={fechar} feito={feito} />}
      {modal === 'RECLAMAR' && <Reclamar fid={fid} item={item} itens={d.itens} motivos={cfg?.motivos ?? []} fechar={fechar} feito={feito} />}
    </div>
  )
}

// ---- ações (cada uma numa janela curta) ------------------------------------------------------------------------------
function Ciencia({ aviso, fechar, feito }: { aviso: any; fechar: () => void; feito: () => void }) {
  const [f, setF] = useState({ decisao: 'CIENTE', resposta: '' })
  const [erro, setErro] = useState('')
  if (!aviso) return null
  return <Modal titulo="Nova data do seu pedido" onFechar={fechar} estreito>
    <p>{aviso.mensagem}</p>
    <div className="form">
      <label className="span4">Sua resposta<select value={f.decisao} onChange={e => setF({ ...f, decisao: e.target.value })}><option value="CIENTE">Estou ciente</option><option value="CONCORDO">Concordo com a nova data</option><option value="DISCORDO">Não concordo</option></select></label>
      {f.decisao === 'DISCORDO' && <label className="span4">Conte o motivo<textarea value={f.resposta} onChange={e => setF({ ...f, resposta: e.target.value })} /></label>}
    </div>
    {erro && <div className="erro">{erro}</div>}
    <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/rastreio/avisos/${aviso.id}/ciencia`, { body: { decisao: f.decisao, resposta: f.resposta || null } }), setErro, feito)}>Enviar</button></div>
  </Modal>
}

function Assinar({ fid, numero, c, fechar, feito }: { fid: number; numero: number; c: any; fechar: () => void; feito: () => void }) {
  const [f, setF] = useState({ nome: '', cpf: '', aceite: false })
  const [erro, setErro] = useState('')
  return <Modal titulo="Assinar o contrato" onFechar={fechar} estreito>
    <p>{c.titulo}. <button className="link" onClick={() => tentar(() => baixar(`/rastreio/pedidos/${fid}/contrato`, `contrato-${numero}.pdf`), setErro)}>Ler o contrato</button></p>
    <div className="form">
      <label className="span4">Seu nome completo, como no contrato<input value={f.nome} onChange={e => setF({ ...f, nome: e.target.value })} autoComplete="name" /></label>
      {c.pede_cpf && <label className="span4">CPF<input value={f.cpf} onChange={e => setF({ ...f, cpf: e.target.value })} inputMode="numeric" /></label>}
      <label className="span4 rst-aceite"><input type="checkbox" checked={f.aceite} onChange={e => setF({ ...f, aceite: e.target.checked })} /> Li o contrato e concordo em assiná-lo eletronicamente</label>
    </div>
    <p className="muted">A assinatura fica registrada com data, hora e a conferência do arquivo.</p>
    {erro && <div className="erro">{erro}</div>}
    <div className="botoes"><button className="primario" disabled={!f.aceite || f.nome.trim().length < 3} onClick={() => tentar(() => api(`/rastreio/pedidos/${fid}/contrato/assinar`, { body: { nome: f.nome, cpf: f.cpf || null, aceite: f.aceite } }), setErro, feito)}>Assinar</button></div>
  </Modal>
}

function Proposta({ fid, p, fechar, feito }: { fid: number; p: any; fechar: () => void; feito: () => void }) {
  const [erro, setErro] = useState('')
  return <Modal titulo="Sua proposta" onFechar={fechar} estreito>
    <ul className="rst-itens">{p.itens.map((i: any) => <li key={i.item}><div><strong>{i.descricao}</strong><span className="muted">{num(i.quantidade, 2)} {i.unidade}{i.acabamento ? ` · ${i.acabamento}` : ''}</span></div><div className="rst-itens-situacao">{brl(i.valor)}</div></li>)}</ul>
    <p className="rst-total">Total <strong>{brl(p.valor)}</strong>{Number(p.entrada) > 0 && <span className="muted"> · entrada de {brl(p.entrada)}</span>}{p.parcelas > 1 && <span className="muted"> · {p.parcelas} parcelas</span>}</p>
    <p className="muted">Ao aprovar, a loja prepara o contrato para você assinar.</p>
    {erro && <div className="erro">{erro}</div>}
    <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/rastreio/pedidos/${fid}/aprovar-proposta`, { method: 'POST' }), setErro, feito)}>Aprovar a proposta</button></div>
  </Modal>
}

function Agenda({ fid, d, execucao, fechar, feito }: { fid: number; d: any; execucao: any | null; fechar: () => void; feito: () => void }) {
  const tipoInicial = execucao ? (execucao.tipo === 'RETIRADA' ? 'ENTREGA' : execucao.tipo) : 'ENTREGA'
  const [f, setF] = useState<any>({ acao: execucao ? 'CONFIRMA' : 'PREFERE', tipo: tipoInicial, quem_recebe: '', data: '', periodo: 'QUALQUER', observacao: '' })
  const [erro, setErro] = useState('')
  const nome = f.tipo === 'ENTREGA' ? 'entrega' : f.tipo === 'INSTALACAO' ? 'instalação' : 'montagem'
  return <Modal titulo={f.acao === 'CONFIRMA' ? `Confirmar a ${nome}` : `Quando você prefere a ${nome}?`} onFechar={fechar} estreito>
    {f.acao === 'CONFIRMA' && execucao && <p>Marcada para <strong>{dataBR(execucao.data_prevista)}</strong>{execucao.janela ? `, ${execucao.janela}` : ''}. <button className="link" onClick={() => setF({ ...f, acao: 'PREFERE' })}>Prefiro outra data</button></p>}
    <div className="form">
      {f.acao === 'CONFIRMA' ? <label className="span4">Quem vai receber a equipe<input value={f.quem_recebe} onChange={e => setF({ ...f, quem_recebe: e.target.value })} placeholder="Nome de quem estará no local" /></label> : <>
        {!execucao && d.com_montagem && <label className="span4">O quê<select value={f.tipo} onChange={e => setF({ ...f, tipo: e.target.value })}><option value="ENTREGA">Entrega</option><option value={d.instalacao ? 'INSTALACAO' : 'MONTAGEM'}>{d.instalacao ? 'Instalação' : 'Montagem'}</option></select></label>}
        <label className="span2">Data<input type="date" value={f.data} onChange={e => setF({ ...f, data: e.target.value })} /></label>
        <label className="span2">Período<select value={f.periodo} onChange={e => setF({ ...f, periodo: e.target.value })}>{Object.entries(PERIODO).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label></>}
      <label className="span4">Observação (opcional)<textarea value={f.observacao} onChange={e => setF({ ...f, observacao: e.target.value })} placeholder="Portaria, horário do prédio, elevador de serviço…" /></label>
    </div>
    {erro && <div className="erro">{erro}</div>}
    <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/rastreio/pedidos/${fid}/agenda`, {
      body: { ...f, execucao_id: f.acao === 'CONFIRMA' ? execucao?.id : null, data: f.data || null, observacao: f.observacao || null } }), setErro, feito)}>{f.acao === 'CONFIRMA' ? 'Confirmar' : 'Enviar'}</button></div>
  </Modal>
}

function Reclamar({ fid, item, itens, motivos, fechar, feito }: { fid: number; item: number | null; itens: any[]; motivos: any[]; fechar: () => void; feito: () => void }) {
  const [f, setF] = useState<any>({ item: item ?? (itens.length === 1 ? itens[0].item : ''), motivo: '', descricao: '' })
  const [fotos, setFotos] = useState<{ nome: string; conteudo: string; url: string }[]>([])
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState<any | null>(null)
  const anexar = async (lista: FileList | null) => {
    if (!lista) return
    const novas = await Promise.all(Array.from(lista).slice(0, 6 - fotos.length).map(async a => ({ nome: a.name, conteudo: await arquivoBase64(a), url: URL.createObjectURL(a) })))
    setFotos([...fotos, ...novas])
  }
  if (ok) return <Modal titulo="Recebemos o seu relato" onFechar={feito} estreito>
    <p>Sua solicitação <strong>nº {ok.codigo}</strong> já está com o setor de {ok.setor.toLowerCase()}.
      {ok.prazo_resolucao && <> O prazo para a solução é {dataBR(ok.prazo_resolucao)}.</>}
      {ok.garantia?.elegivel && <> O item está na garantia.</>}</p>
    <p className="muted">As respostas aparecem em Atendimento.</p>
    <div className="botoes"><button className="primario" onClick={feito}>Fechar</button></div>
  </Modal>
  return (
    <Modal titulo="Relatar um problema" onFechar={fechar}>
      <div className="form">
        {itens.length > 1 && <label className="span2">Qual item<select value={f.item} onChange={e => setF({ ...f, item: e.target.value })}><option value="">O pedido todo</option>
          {itens.map(i => <option key={i.item} value={i.item}>{i.descricao}</option>)}</select></label>}
        <label className="span2">O que aconteceu<select value={f.motivo} onChange={e => setF({ ...f, motivo: e.target.value })}><option value="">Escolha…</option>
          {motivos.map((m: any) => <option key={m.codigo} value={m.codigo}>{m.nome}</option>)}</select></label>
        <label className="span4">Conte com detalhes<textarea value={f.descricao} onChange={e => setF({ ...f, descricao: e.target.value })} rows={4} placeholder="Onde está o problema, quando percebeu…" /></label>
        <label className="span4">Fotos (até 6)<input type="file" accept="image/jpeg,image/png,image/webp,image/heic" multiple onChange={e => anexar(e.target.files)} /></label>
      </div>
      {fotos.length > 0 && <div className="rst-fotos">{fotos.map((x, k) => <img key={k} src={x.url} alt={x.nome} title="Clique para remover" onClick={() => setFotos(fotos.filter((_, j) => j !== k))} />)}</div>}
      {erro && <div className="erro">{erro}</div>}
      <div className="botoes"><button className="primario" onClick={() => tentar(async () => setOk(await api(`/rastreio/pedidos/${fid}/reclamacoes`, {
        body: { item: f.item ? Number(f.item) : null, motivo: f.motivo, descricao: f.descricao, fotos: fotos.map(({ nome, conteudo }) => ({ nome, conteudo })) } })), setErro)}>Enviar</button></div>
    </Modal>
  )
}

function Pesquisa({ id, momento, fechar, feito }: { id: number; momento: string; fechar: () => void; feito: () => void }) {
  const [nota, setNota] = useState<number | null>(null)
  const [comentario, setComentario] = useState('')
  const [erro, setErro] = useState('')
  return <Modal titulo={`Como foi a ${momento === 'MONTAGEM' ? 'montagem' : 'entrega'}?`} onFechar={fechar} estreito>
    <p className="muted">De 0 a 10, quanto você recomendaria a nossa loja a um amigo?</p>
    <div className="rst-nota" role="radiogroup" aria-label="Nota de 0 a 10">{Array.from({ length: 11 }, (_, n) => <button key={n} role="radio" aria-checked={nota === n} className={`pequeno${nota === n ? ' escolhida' : ''}`} onClick={() => setNota(n)}>{n}</button>)}</div>
    {nota !== null && <div className="form" style={{ marginTop: 12 }}><label className="span4">{nota <= 6 ? 'O que não foi bom? Vamos resolver.' : 'Quer comentar algo? (opcional)'}
      <textarea value={comentario} onChange={e => setComentario(e.target.value)} /></label></div>}
    {erro && <div className="erro">{erro}</div>}
    <div className="botoes"><button className="primario" disabled={nota === null} onClick={() => tentar(() => api(`/rastreio/pesquisas/${id}`, { body: { nota, comentario: comentario || null } }), setErro, feito)}>Enviar</button></div>
  </Modal>
}

// ---- avisos e garantias ---------------------------------------------------------------------------------------------
export function Avisos() {
  const [lista, recarregar, erro, setErro] = useDados<any[]>('/rastreio/avisos', [])
  return (
    <div className="rst-pagina">
      <h1 className="rst-titulo">Avisos</h1>
      {erro && <div className="erro">{erro}</div>}
      {lista.length === 0 && <p className="vazio">Nenhum aviso por enquanto.</p>}
      <ul className="rst-avisos">{lista.map(a => <li key={a.id} className={a.lido ? '' : 'novo'}>
        <div><span className="muted">{dataHora(a.data)}</span><strong>{a.titulo}</strong><p>{a.mensagem}</p></div>
        <div className="rst-avisos-acoes">
          {a.formalizacao_id && <Link to={`${B}/meus-projetos/${a.formalizacao_id}`}>Ver pedido</Link>}
          {!a.lido && <button className="pequeno" onClick={() => tentar(() => api(`/rastreio/avisos/${a.id}/lido`, { method: 'POST' }), setErro, recarregar)}>Marcar como lido</button>}
        </div>
      </li>)}</ul>
    </div>
  )
}

export function Garantias() {
  const [lista, , erro] = useDados<any[]>('/rastreio/garantias', [])
  return (
    <div className="rst-pagina">
      <h1 className="rst-titulo">Garantias</h1>
      <p className="muted">Algum item na garantia com problema? Relate pelo pedido, em Meus pedidos.</p>
      {erro && <div className="erro">{erro}</div>}
      {lista.length === 0 && <p className="vazio">Nenhuma garantia registrada.</p>}
      <ul className="rst-docs">{lista.map((g, k) => <li key={k}><span><strong>{g.tipo === 'LEGAL' ? 'Garantia legal de 90 dias' : 'Garantia do serviço'}</strong><span className="muted"> · {g.descricao}</span></span>
        <span className="muted">{g.vigente ? `vale até ${dataBR(g.fim)}` : `encerrou em ${dataBR(g.fim)}`}</span></li>)}</ul>
    </div>
  )
}

// ---- início: o que precisa de você, os pedidos e o que está em aberto ------------------------------------------------
export function InicioCliente() {
  const [pedidos] = useDados<any[] | null>('/rastreio/pedidos', null)
  const [chamados] = useDados<any[]>('/chamados', [])
  const [fin] = useDados<any>('/titulos?situacao=ABERTOS', null)
  const [me, setMe] = useState<any | null>(null)
  useEffect(() => { api('/auth/me').then(setMe).catch(() => undefined) }, [])
  const abertos = (fin?.titulos ?? []).filter((t: any) => ['ABERTO', 'PARCIAL'].includes(t.status))
  const total = abertos.reduce((s: number, t: any) => s + Number(t.saldo || 0), 0)
  const vencidos = abertos.filter((t: any) => t.vencido)
  const pendencias: { texto: string; para: string }[] = [
    ...(pedidos ?? []).filter(p => p.acao).map(p => ({ texto: `${p.acao.texto} — ${p.projeto || `pedido ${p.numero}`}`, para: `${B}/meus-projetos/${p.id}` })),
    ...chamados.filter(c => c.aguardando_voce).map(c => ({ texto: `Responder à solicitação ${c.codigo}`, para: `${B}/chamados` })),
    ...chamados.filter(c => c.status === 'RESOLVIDO').map(c => ({ texto: `Confirmar a solução da solicitação ${c.codigo}`, para: `${B}/chamados` })),
    ...(vencidos.length ? [{ texto: `${vencidos.length === 1 ? 'Uma parcela vencida' : `${vencidos.length} parcelas vencidas`}`, para: `${B}/pagamentos` }] : []),
  ]
  const nome = (me?.conta?.nome ?? '').split(' ')[0]
  return (
    <div className="rst-pagina">
      <h1 className="rst-titulo">{nome ? `Olá, ${nome}` : 'Olá'}</h1>
      {pendencias.length > 0 && <section className="rst-agora" aria-label="Precisa de você">
        <p className="rst-frase">Precisa de você</p>
        <ul className="rst-pendencias">{pendencias.map((p, i) => <li key={i}><Link to={p.para}>{p.texto}<Icone d={SETA_DIR} tamanho={16} /></Link></li>)}</ul>
      </section>}
      {pedidos === null ? <div className="carregando">Carregando…</div> : <ListaPedidos lista={pedidos} />}
      {abertos.length > 0 && <Link to={`${B}/pagamentos`} className="rst-pedido">
        <div className="rst-pedido-corpo"><h3>Pagamentos</h3><p className="rst-frase">{brl(total)} em aberto</p>
          <p className="muted">Próximo vencimento: {dataBR([...abertos].sort((a: any, b: any) => String(a.vencimento).localeCompare(String(b.vencimento)))[0].vencimento)}</p></div>
        <span className="rst-pedido-seta"><Icone d={SETA_DIR} /></span></Link>}
    </div>
  )
}

/** A lista de pedidos agrupada por projeto (usada no Início e em Meus pedidos). */
function ListaPedidos({ lista }: { lista: any[] }) {
  const projetos: { chave: string; nome: string; pedidos: any[] }[] = []
  for (const p of lista) {
    const chave = String(p.dossie_id ?? `p${p.id}`)
    const g = projetos.find(x => x.chave === chave)
    if (g) g.pedidos.push(p)
    else projetos.push({ chave, nome: p.projeto || `Pedido ${p.numero}`, pedidos: [p] })
  }
  if (!lista.length) return <p className="vazio">Quando você fizer uma compra conosco, ela aparece aqui.</p>
  return <>{projetos.map(g => <section key={g.chave} className="rst-grupo" aria-labelledby={`g${g.chave}`}>
    <h2 id={`g${g.chave}`}>{g.nome}</h2>
    <div className="rst-lista-pedidos">
      {g.pedidos.map(p => (
        <Link key={p.id} to={`${B}/meus-projetos/${p.id}`} className="rst-pedido">
          <div className="rst-pedido-corpo">
            <h3>{marcaCurta(p.marca)}</h3>
            <p className="rst-frase">{p.frase}</p>
            {dataDoPedido(p) && <p className="muted">{dataDoPedido(p)}</p>}
            {p.acao && <span className="rst-acao">{p.acao.texto}</span>}
          </div>
          <span className="rst-pedido-seta"><Icone d={SETA_DIR} /></span>
        </Link>
      ))}
    </div>
  </section>)}</>
}

// ---- pagamentos ------------------------------------------------------------------------------------------------------
export function PagamentosCliente() {
  const [verPagos, setVerPagos] = useState(false)
  const [d, recarregar, erro, setErro] = useDados<any>(`/titulos?situacao=${verPagos ? 'PAGOS' : 'ABERTOS'}`, null)
  const [pagar, setPagar] = useState<any | null>(null)
  const [meio, setMeio] = useState<any | null>(null)
  const lista = d?.titulos ?? []
  const total = lista.reduce((s: number, t: any) => s + Number(t.saldo || 0), 0)
  const gerar = (qual: 'pix' | 'segunda-via') => tentar(async () => { setMeio({ qual, ...(await api(`/titulos/${pagar.id}/${qual}`, { method: 'POST' })) }); recarregar() }, setErro)
  const copiar = (txt: string) => { try { navigator.clipboard.writeText(txt) } catch { /* sem permissão: o campo fica selecionável */ } }
  return (
    <div className="rst-pagina">
      <h1 className="rst-titulo">Pagamentos</h1>
      {erro && <div className="erro">{erro}</div>}
      {!verPagos && d && lista.length > 0 && <section className="rst-agora">
        <p className="rst-frase-grande">{brl(total)} em aberto</p>
        {Number(d.creditos_disponiveis) > 0 && <p className="rst-data">Você tem {brl(d.creditos_disponiveis)} de crédito com a loja.</p>}
      </section>}
      {d && lista.length === 0 && <p className="vazio">{verPagos ? 'Nenhum pagamento registrado.' : 'Tudo em dia. Nenhuma parcela em aberto.'}</p>}
      <ul className="rst-docs">{lista.map((t: any) => <li key={t.id}>
        <span><strong>{brl(verPagos ? t.valor_original : t.saldo)}</strong>
          <span className="muted"> · {verPagos ? `paga${t.alocacoes?.[0] ? ` em ${dataBR(t.alocacoes[t.alocacoes.length - 1].data)}` : ''}` : `${t.vencido ? 'venceu' : 'vence'} em ${dataBR(t.vencimento)}`}</span>
          {t.vencido && !verPagos && <span className="rst-alerta-texto"> · vencida</span>}</span>
        {!verPagos && ['ABERTO', 'PARCIAL'].includes(t.status) && <button className="pequeno primario" onClick={() => { setPagar(t); setMeio(null) }}>Pagar</button>}
      </li>)}</ul>
      <div className="rst-ajuda-acoes">
        <button className="link" onClick={() => setVerPagos(!verPagos)}>{verPagos ? 'Ver o que está em aberto' : 'Ver pagamentos feitos'}</button>
        <Link to={`${B}/pagamentos/detalhado`} className="muted">Ver em tabela</Link>
      </div>
      {pagar && <Modal titulo={`Pagar ${brl(pagar.saldo)}`} onFechar={() => setPagar(null)} estreito>
        <p className="muted">Vencimento {dataBR(pagar.vencimento)}. Escolha como pagar:</p>
        <div className="botoes" style={{ justifyContent: 'flex-start' }}>
          <button className={meio?.qual === 'pix' ? 'primario' : ''} onClick={() => gerar('pix')}>Pix</button>
          <button className={meio?.qual === 'segunda-via' ? 'primario' : ''} onClick={() => gerar('segunda-via')}>Boleto</button>
        </div>
        {meio?.qr_pix && <div className="form"><label className="span4">Pix copia e cola<textarea readOnly rows={3} value={meio.qr_pix} onFocus={e => e.target.select()} /></label>
          <div className="botoes"><button className="pequeno" onClick={() => copiar(meio.qr_pix)}>Copiar o código</button></div></div>}
        {meio?.codigo_boleto && <div className="form"><label className="span4">Linha digitável do boleto<input readOnly value={meio.codigo_boleto} onFocus={e => e.target.select()} /></label>
          <div className="botoes"><button className="pequeno" onClick={() => copiar(meio.codigo_boleto)}>Copiar a linha</button></div></div>}
        {erro && <div className="erro">{erro}</div>}
      </Modal>}
    </div>
  )
}

// ---- atendimento -----------------------------------------------------------------------------------------------------
const SITUACAO_CHAMADO: Record<string, string> = {
  ABERTO: 'Recebida', EM_TRIAGEM: 'Em análise', EM_ATENDIMENTO: 'Em atendimento', AGUARDANDO_CLIENTE: 'Aguardando a sua resposta',
  RESOLVIDO: 'Resolvida — confirme', ENCERRADO: 'Encerrada', CANCELADO: 'Cancelada',
}

export function AtendimentoCliente() {
  const [lista, recarregar, erro, setErro] = useDados<any[]>('/chamados', [])
  const [det, setDet] = useState<any | null>(null)
  const [novo, setNovo] = useState<any | null>(null)
  const [texto, setTexto] = useState('')
  const abrir = (id: number) => tentar(async () => setDet(await api(`/chamados/${id}`)), setErro)
  const agir = (caminho: string, body: unknown) => tentar(async () => { setDet(await api(`/chamados/${det.id}/${caminho}`, { body })); setTexto(''); recarregar() }, setErro)
  const ativos = lista.filter(c => !['ENCERRADO', 'CANCELADO'].includes(c.status))
  const antigos = lista.filter(c => ['ENCERRADO', 'CANCELADO'].includes(c.status))
  const linha = (c: any) => <li key={c.id}><button className="rst-linha-botao" onClick={() => abrir(c.id)}>
    <span><strong>{c.assunto}</strong><span className="muted"> · solicitação {c.codigo}</span></span>
    <span className={c.aguardando_voce || c.status === 'RESOLVIDO' ? 'rst-acao' : 'muted'}>{SITUACAO_CHAMADO[c.status] ?? c.status}</span></button></li>
  return (
    <div className="rst-pagina">
      <h1 className="rst-titulo">Atendimento</h1>
      <p className="muted">Problema com um produto? Relate pelo pedido, em <Link to={`${B}/meus-projetos`}>Meus pedidos</Link>: lá você envia fotos e o setor certo já recebe.</p>
      {erro && <div className="erro">{erro}</div>}
      <div><button onClick={() => setNovo({ assunto: '', descricao: '' })}>Outra dúvida ou pedido</button></div>
      {ativos.length > 0 && <section className="rst-grupo"><h2>Em andamento</h2><ul className="rst-chamados-lista">{ativos.map(linha)}</ul></section>}
      {antigos.length > 0 && <Secao titulo="Encerradas" resumo={`${antigos.length}`}><ul className="rst-chamados-lista">{antigos.map(linha)}</ul></Secao>}
      {lista.length === 0 && <p className="vazio">Você não tem solicitações.</p>}
      {det && <Modal titulo={det.assunto} onFechar={() => setDet(null)}>
        <p className="muted">Solicitação {det.codigo} · {SITUACAO_CHAMADO[det.status] ?? det.status}{det.prazo_resolucao && !['ENCERRADO', 'CANCELADO'].includes(det.status) ? ` · solução até ${dataBR(det.prazo_resolucao)}` : ''}</p>
        <ul className="rst-conversa">
          <li className="cliente"><span className="muted">Você · {dataHora(det.eventos?.[0]?.data)}</span><p>{det.descricao}</p></li>
          {det.eventos.filter((e: any) => e.tipo !== 'ABERTURA').map((e: any, i: number) => <li key={i} className={e.tipo === 'INTERACAO' ? 'cliente' : ''}>
            <span className="muted">{e.tipo === 'INTERACAO' ? 'Você' : (e.responsavel || 'Loja')} · {dataHora(e.data)}</span><p>{e.resumo}</p></li>)}
        </ul>
        {!['ENCERRADO', 'CANCELADO'].includes(det.status) && <div className="form"><label className="span4">Sua mensagem<textarea value={texto} onChange={e => setTexto(e.target.value)} /></label></div>}
        {erro && <div className="erro">{erro}</div>}
        <div className="botoes">
          {det.status === 'RESOLVIDO' && <><button onClick={() => agir('solucao', { aceita: false, observacao: texto })} disabled={texto.trim().length < 5}>Não resolveu</button>
            <button className="primario" onClick={() => agir('solucao', { aceita: true })}>Está resolvido</button></>}
          {!['ENCERRADO', 'CANCELADO', 'RESOLVIDO'].includes(det.status) && <button className="primario" disabled={texto.trim().length < 2} onClick={() => agir('mensagens', { texto })}>Enviar</button>}
        </div>
      </Modal>}
      {novo && <Modal titulo="Fale com a loja" onFechar={() => setNovo(null)} estreito>
        <div className="form">
          <label className="span4">Assunto<input value={novo.assunto} onChange={e => setNovo({ ...novo, assunto: e.target.value })} /></label>
          <label className="span4">Mensagem<textarea rows={4} value={novo.descricao} onChange={e => setNovo({ ...novo, descricao: e.target.value })} /></label>
        </div>
        {erro && <div className="erro">{erro}</div>}
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/chamados', { body: { assunto: novo.assunto, descricao: novo.descricao, prioridade: 'MEDIA' } }), setErro, () => { setNovo(null); recarregar() })}>Enviar</button></div>
      </Modal>}
    </div>
  )
}

// claude-2 — Engenharia de Sistemas (04/12/2026): vocabulário, rótulos e peças comuns das telas do setor de sistemas.
import { useEffect, useRef, useState } from 'react'
import { api, baixar, dataBR } from '../api'

export const B = '/ti'

export const SITUACAO: Record<string, string> = {
  // demanda
  ABERTA: 'Aberta', AGUARDANDO_GESTOR: 'Aguardando gestor da área', AGUARDANDO_TRIAGEM: 'Aguardando triagem',
  EM_TRIAGEM: 'Em triagem', AGUARDANDO_APROVACAO: 'Aguardando o gestor de TI', AGUARDANDO_INFORMACOES: 'Aguardando informações', DEVOLVIDA: 'Devolvida', EM_ESTUDO: 'Em estudo técnico',
  EM_BACKLOG: 'No backlog', EM_EXECUCAO: 'Em execução', EM_HOMOLOGACAO: 'Em homologação', IMPLANTADA: 'Implantada',
  CONCLUIDA: 'Concluída', DUPLICADA: 'Duplicada', REJEITADA: 'Rejeitada', TRANSFORMADA: 'Transformada', CANCELADA: 'Cancelada',
  // projeto
  PROPOSTO: 'Proposto', EM_ANDAMENTO: 'Em andamento', PUBLICADO: 'Publicado', ENCERRADO: 'Encerrado', SUSPENSO: 'Suspenso',
  CANCELADO: 'Cancelado',
  // item
  BACKLOG: 'Backlog', PRONTO_PARA_FAZER: 'Pronto para fazer', EM_DESENVOLVIMENTO: 'Em desenvolvimento', EM_REVISAO: 'Em revisão',
  EM_TESTES: 'Em testes', PRONTO_PARA_PUBLICAR: 'Pronto para publicar',
  // sprint, requisito, revisão, artigo, mudança
  PLANEJADA: 'Planejada', ENCERRADA: 'Encerrada', RASCUNHO: 'Rascunho', APROVADO: 'Aprovado', IMPLEMENTADO: 'Implementado',
  VALIDADO: 'Validado', DESCARTADO: 'Descartado', PENDENTE: 'Pendente', APROVADA: 'Aprovada',
  ALTERACOES_SOLICITADAS: 'Alterações pedidas', ARQUIVADO: 'Arquivado', SOLICITADA: 'Solicitada',
}
export const PRIORIDADE: Record<string, string> = { EXTRA_ALTO: 'Extra alto', ALTO: 'Alto', MEDIO: 'Médio', BAIXO: 'Baixo' }
export const CRITICIDADE: Record<string, string> = { CRITICA: 'Crítica', ALTA: 'Alta', MEDIA: 'Média', BAIXA: 'Baixa' }
export const URGENCIA: Record<string, string> = { IMEDIATA: 'Imediata', ALTA: 'Alta', PLANEJADA: 'Pode ser planejada', BAIXA: 'Baixa' }
export const AJUDA_CRITICIDADE: Record<string, string> = {
  CRITICA: 'Para a operação ou traz risco legal, financeiro ou de segurança', ALTA: 'Atrapalha muito um setor inteiro',
  MEDIA: 'Atrapalha, mas há um jeito de contornar', BAIXA: 'Incômodo pequeno ou melhoria desejável',
}
export const AJUDA_URGENCIA: Record<string, string> = {
  IMEDIATA: 'Precisa de ação agora', ALTA: 'Nos próximos dias', PLANEJADA: 'Pode entrar no planejamento', BAIXA: 'Sem pressa',
}
export const TIPOS_ITEM: Record<string, string> = {
  HISTORIA: 'História', TAREFA: 'Tarefa', SUBTAREFA: 'Subtarefa', BUG: 'Bug', DEFEITO: 'Defeito', DIVIDA_TECNICA: 'Dívida técnica',
  ESTUDO: 'Estudo técnico', INCIDENTE: 'Incidente',
}
export const ETAPAS_DEV: Record<string, string> = {
  DISCUSSAO: '1. Discussão do problema', IMAGINAR: '2. Imaginar e discutir', CRIAR: '3. Criar', TESTAR: '4. Testar',
  COMPARTILHAR: '5. Compartilhar',
}
export const DECISOES: Record<string, string> = {
  APROVADA_PLANEJAMENTO: 'Aprovar para planejamento', APROVADA_ESTUDO: 'Aprovar para estudo técnico',
  AGUARDANDO_INFORMACOES: 'Pedir informações', DEVOLVIDA: 'Devolver para complementar', DUPLICADA: 'Marcar como duplicada',
  REJEITADA: 'Rejeitar', TRANSFORMADA: 'Transformar em outro tipo', VINCULADA: 'Vincular a projeto existente',
}
export const PAPEIS_PROJETO: Record<string, string> = {
  PO: 'Product Owner', SCRUM_MASTER: 'Scrum Master', DEV: 'Desenvolvedor', QA: 'QA / testes', TECH_LEAD: 'Tech Lead',
  ANALISTA: 'Analista',
}
export const CERIMONIAS: Record<string, string> = {
  PLANEJAMENTO: 'Planejamento da sprint', DAILY: 'Daily (15 min)', REVISAO: 'Revisão da sprint', RETROSPECTIVA: 'Retrospectiva',
}
export const MODULOS_ERP: Record<string, string> = {
  COMERCIAL: 'Comercial e vendas', SERVICOS: 'Serviços e contratos', COMPRAS: 'Compras', ESTOQUE: 'Estoque e logística',
  PRODUCAO: 'Produção e qualidade', PROJETOS: 'Projetos e obras', EXPANSAO: 'Marketing, showroom e inovação',
  FINANCEIRO: 'Financeiro', CONTABIL: 'Contabilidade', FISCAL: 'Fiscal', RH: 'Pessoas (RH e ponto)', BI: 'Análise e BI',
  TI: 'Engenharia de Sistemas', OUTRO: 'Outro / fora do ERP',
}
export const SLA_ROTULO: Record<string, string> = {
  CUMPRIDO: 'Cumprido', VIOLADO: 'Violado', PAUSADO: 'Pausado', VENCIDO: 'Vencido', EM_RISCO: 'Em risco', NO_PRAZO: 'No prazo',
}
export const PONTOS = [1, 2, 3, 5, 8, 13, 21]

export type Pessoa = { id: number; nome: string }

export const Situacao = ({ s }: { s?: string | null }) =>
  s ? <span className={`status ti-${s}`}>{SITUACAO[s] ?? s.replace(/_/g, ' ').toLowerCase()}</span> : <>—</>

export const Prioridade = ({ p }: { p?: string | null }) =>
  p ? <span className={`ti-prio ti-prio-${p}`}>{PRIORIDADE[p] ?? p}</span> : <span className="muted">Sem classificação</span>

export const Sla = ({ s, rotulo }: { s?: string | null; rotulo?: string }) =>
  s ? <span className={`ti-sla ti-sla-${s}`}>{rotulo ? `${rotulo}: ` : ''}{SLA_ROTULO[s] ?? s}</span> : null

export const quando = (s?: string | null) => (s ? `${dataBR(s)} ${String(s).slice(11, 16)}` : '—')

export function usePessoas() {
  const [p, setP] = useState<Pessoa[]>([])
  useEffect(() => { api<Pessoa[]>(`${B}/pessoas`).then(setP).catch(() => setP([])) }, [])
  return p
}

export function Historico({ h }: { h?: any[] }) {
  if (!h?.length) return <div className="vazio">Sem movimentações.</div>
  return <div className="tabela"><table><thead><tr><th>Quando</th><th>De</th><th>Para</th><th>Quem</th><th>Comentário</th></tr></thead><tbody>
    {h.map((x, k) => <tr key={k}><td>{quando(x.em)}</td><td>{x.de ? SITUACAO[x.de] ?? x.de : '—'}</td>
      <td>{SITUACAO[x.para] ?? x.para}</td><td>{x.usuario ?? '—'}</td><td style={{ whiteSpace: 'pre-wrap' }}>{x.comentario ?? ''}</td></tr>)}
  </tbody></table></div>
}

/** Conversa: comentários (os internos só o setor vê e escreve). */
export function Conversa({ lista, podeInterno, onEnviar }: {
  lista?: any[]; podeInterno: boolean; onEnviar?: (texto: string, interno: boolean) => Promise<void>
}) {
  const [texto, setTexto] = useState('')
  const [interno, setInterno] = useState(false)
  const [ocupado, setOcupado] = useState(false)
  const enviar = async () => {
    if (!onEnviar) return
    setOcupado(true)
    try { await onEnviar(texto.trim(), interno); setTexto('') } finally { setOcupado(false) }
  }
  return <div className="ti-conversa">
    {!lista?.length && <div className="vazio">Nenhum comentário ainda.</div>}
    {lista?.map(c => <div key={c.id} className={`ti-comentario${c.interno ? ' interno' : ''}`}>
      <div className="muted">{c.usuario ?? '—'} · {quando(c.em)}{c.interno && ' · interno do setor'}</div>
      <div style={{ whiteSpace: 'pre-wrap' }}>{c.texto}</div></div>)}
    {onEnviar && <div className="form">
      <label className="span2">Comentário<textarea rows={2} value={texto} onChange={e => setTexto(e.target.value)} maxLength={8000} /></label>
      {podeInterno && <label className="check"><input type="checkbox" checked={interno} onChange={e => setInterno(e.target.checked)} />
        Interno (só o setor de sistemas vê)</label>}
      <div className="botoes"><button disabled={ocupado || texto.trim().length < 2} onClick={enviar}>Comentar</button></div>
    </div>}
  </div>
}

/** Anexos de demanda, item ou artigo (até 10 MB cada). */
export function Anexos({ entidade, id, lista, podeEnviar, onMudou }: {
  entidade: 'DEMANDA' | 'ITEM' | 'ARTIGO'; id: number; lista?: any[]; podeEnviar: boolean; onMudou: () => void
}) {
  const campo = useRef<HTMLInputElement>(null)
  const [erro, setErro] = useState('')
  const enviar = async (arq?: File) => {
    if (!arq) return
    setErro('')
    const form = new FormData()
    form.append('arquivo', arq)
    try { await api(`${B}/anexos/${entidade}/${id}`, { method: 'POST', form }); onMudou() } catch (e: any) { setErro(e.message) }
    if (campo.current) campo.current.value = ''
  }
  return <div>
    {erro && <div className="erro">{erro}</div>}
    {!lista?.length ? <div className="vazio">Sem anexos.</div> : <ul className="ti-anexos">
      {lista.map(a => <li key={a.id}><button className="link" onClick={() => baixar(`${B}/anexos/${a.id}/arquivo`, { nome: a.nome })}>{a.nome}</button>
        <span className="muted"> · {Math.max(1, Math.round(a.tamanho / 1024))} KB · {a.por ?? '—'} · {dataBR(a.enviado_em)}</span></li>)}
    </ul>}
    {podeEnviar && <label className="botao-arquivo">Anexar arquivo
      <input ref={campo} type="file" onChange={e => enviar(e.target.files?.[0])} /></label>}
  </div>
}

/** Ação assíncrona com mensagem de erro e de sucesso. */
export function useAcao(recarregar: () => void) {
  const [erro, setErro] = useState('')
  const [aviso, setAviso] = useState('')
  const executar = async (fn: () => Promise<unknown>, ok = '') => {
    setErro(''); setAviso('')
    try { await fn(); if (ok) setAviso(ok); recarregar(); return true } catch (e: any) { setErro(e.message); return false }
  }
  const Mensagens = () => <>{erro && <div className="erro">{erro}</div>}{aviso && <div className="ok">{aviso}</div>}</>
  return { executar, erro, setErro, Mensagens }
}

export const Kpi = ({ rotulo, valor, alerta, detalhe }: { rotulo: string; valor: React.ReactNode; alerta?: boolean; detalhe?: string }) =>
  <div className={`card kpi${alerta ? ' alerta' : ''}`}><div className="rotulo">{rotulo}</div><div className="valor">{valor ?? '—'}</div>
    {detalhe && <div className="variacao">{detalhe}</div>}</div>

export const pct = (v?: number | null) => (v == null ? '—' : `${v.toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%`)
export const dec = (v?: number | null, casas = 1) => (v == null ? '—' : v.toLocaleString('pt-BR', { maximumFractionDigits: casas }))
export const idOuNulo = (v: any) => (v === '' || v == null ? null : Number(v))
export const textoOuNulo = (v: any) => (typeof v === 'string' && v.trim() ? v.trim() : null)

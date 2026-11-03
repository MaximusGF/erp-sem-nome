// Estoque e WMS (lane C) — Atlas ERP-0063 a ERP-0079
import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje, num } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { avisar, confirmar, pedirTexto } from '../components/Dialogo'

// ---- componentes comuns ------------------------------------------------------------------

export async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: (r: any) => void) {
  try { setErro(''); const r = await f(); depois?.(r) } catch (e: any) { setErro(e.message) }
}

const VERDES = ['ARMAZENADA', 'CONFERIDA', 'ATENDIDA', 'APROVADO', 'APROVADA', 'LIBERADO', 'LIBERADA', 'SEPARADA', 'FECHADA',
  'EXPEDIDA', 'ENTREGUE', 'RECEBIDA', 'CONTADO', 'AJUSTADO', 'APLICADA', 'EM_ESTOQUE', 'OK', 'REQUISITADA', 'CONSUMIDA',
  'VIGENTE', 'CONFORME', 'ENCERRADA', 'CONCLUIDA', 'HOMOLOGADO', 'ATINGIDO', 'ATIVO',
  'EM_ANDAMENTO', 'CONFIRMADA', 'LANCADA', 'BAIXADO', 'FATURADA', 'ACEITA', 'MITIGADO', 'ENCERRADO',
  'INCORPORADA', 'EFETIVADA', 'LOCALIZADO', 'BAIXADA', 'EM_USO']
const VERMELHOS = ['CANCELADA', 'CANCELADO', 'ESTORNADA', 'REJEITADO', 'REJEITADA', 'BLOQUEADO', 'QUARENTENA', 'DIVERGENTE',
  'EXPIRADA', 'RECEBIDA_COM_DIVERGENCIA', 'NOK', 'BAIXADO', 'DESCARTADA',
  'REPROVADA', 'REPROVADO', 'NAO_CONFORME', 'NAO_ATINGIDO', 'SUSPENSO', 'RETIDA', 'VENCIDO', 'CRITICA',
  'RECUSADA', 'ESTORNADO', 'VENCIDA', 'LOCAL_DIVERGENTE', 'NAO_LOCALIZADO', 'NAO_CADASTRADO', 'AVARIADO']

export const Situacao = ({ s }: { s?: string | null }) => s
  ? <span className={`status ${VERDES.includes(s) ? 'FATURADO' : VERMELHOS.includes(s) ? 'CANCELADO' : 'ABERTO'}`}>{s.replace(/_/g, ' ')}</span>
  : null

export const n = (v: any) => (v === '' || v === null || v === undefined ? null : Number(v))

export function Abas({ abas, ativa, onTrocar }: { abas: [string, string][]; ativa: string; onTrocar: (a: string) => void }) {
  return <div className="abas">{abas.map(([k, r]) => <button key={k} type="button" className={ativa === k ? 'ativa' : ''} onClick={() => onTrocar(k)}>{r}</button>)}</div>
}

export function Sel({ itens, value, onChange, vazio = '', rotulo }: { itens: any[]; value: any; onChange: (v: string) => void; vazio?: string; rotulo: (i: any) => string }) {
  return <select value={value ?? ''} onChange={e => onChange(e.target.value)}><option value="">{vazio}</option>
    {itens.map(i => <option key={i.id ?? i.produto_id} value={i.id ?? i.produto_id}>{rotulo(i)}</option>)}</select>
}

export function useCad() {
  const [produtos, setProdutos] = useState<any[]>([])
  const [locais, setLocais] = useState<any[]>([])
  const [parceiros, setParceiros] = useState<any[]>([])
  const [usuarios, setUsuarios] = useState<any[]>([])
  const [contas, setContas] = useState<any[]>([])
  useEffect(() => {
    api('/cadastros/produtos?ativo=true').then((ps: any[]) => setProdutos(ps.filter(p => p.controla_estoque !== false))).catch(() => undefined)
    api('/estoque/locais').then(setLocais).catch(() => undefined)
    api('/cadastros/parceiros?ativo=true').then(setParceiros).catch(() => undefined)
    api('/usuarios').then(setUsuarios).catch(() => undefined)
    api('/contabil/contas?analiticas=true').then(setContas).catch(() => undefined)
  }, [])
  return { produtos, locais, parceiros, usuarios, contas, rotProduto: (p: any) => `${p.codigo} - ${p.descricao}`,
    rotLocal: (l: any) => `${l.codigo} - ${l.descricao}`, rotConta: (c: any) => `${c.codigo} - ${c.descricao}`,
    nomeUsuario: (id: number | null) => usuarios.find(u => u.id === id)?.nome ?? (id ? `#${id}` : '—') }
}

export function Eventos({ eventos }: { eventos?: any[] }) {
  if (!eventos?.length) return null
  return <><h2>Trilha</h2><div className="tabela"><table><thead><tr><th>Quando</th><th>Ação</th><th>Descrição</th></tr></thead>
    <tbody>{eventos.map(e => <tr key={e.id}><td>{dataBR(e.data_hora)} {String(e.data_hora).slice(11, 16)}</td><td>{e.acao}</td><td>{e.descricao}</td></tr>)}</tbody></table></div></>
}

export type Coluna = { campo: string; rotulo: string; tipo?: 'produto' | 'numero' | 'data' | 'texto' | 'lote' | 'endereco' | 'series' | 'usuario' | 'check'; opcoes?: string[]; itens?: any[]; rotulo_item?: (i: any) => string }

/** Grade editável de linhas (itens de documento). */
export function Grade({ linhas, setLinhas, colunas, cad, lotes = [], enderecos = [], nova }: {
  linhas: any[]; setLinhas: (l: any[]) => void; colunas: Coluna[]; cad: ReturnType<typeof useCad>; lotes?: any[]; enderecos?: any[]; nova: any
}) {
  const muda = (i: number, campo: string, v: any) => setLinhas(linhas.map((l, j) => (j === i ? { ...l, [campo]: v } : l)))
  return (
    <div className="tabela"><table>
      <thead><tr>{colunas.map(c => <th key={c.campo}>{c.rotulo}</th>)}<th /></tr></thead>
      <tbody>{linhas.map((l, i) => <tr key={i}>{colunas.map(c => <td key={c.campo}>
        {c.itens ? <Sel itens={c.itens} value={l[c.campo]} rotulo={c.rotulo_item ?? (x => x.nome)} onChange={v => muda(i, c.campo, v)} />
          : c.opcoes ? <select value={l[c.campo] ?? ''} onChange={e => muda(i, c.campo, e.target.value)}>{c.opcoes.map(o => <option key={o}>{o}</option>)}</select>
          : c.tipo === 'usuario' ? <Sel itens={cad.usuarios} value={l[c.campo]} rotulo={u => u.nome} onChange={v => muda(i, c.campo, v)} />
          : c.tipo === 'check' ? <input type="checkbox" checked={!!l[c.campo]} onChange={e => muda(i, c.campo, e.target.checked)} />
          : c.tipo === 'produto' ? <Sel itens={cad.produtos} value={l[c.campo]} rotulo={cad.rotProduto} onChange={v => muda(i, c.campo, v)} />
          : c.tipo === 'lote' ? <Sel itens={lotes.filter(x => !l.produto_id || x.produto_id === Number(l.produto_id))} value={l[c.campo]} rotulo={x => `${x.numero}${x.data_validade ? ' · ' + dataBR(x.data_validade) : ''}`} onChange={v => muda(i, c.campo, v)} />
          : c.tipo === 'endereco' ? <Sel itens={enderecos} value={l[c.campo]} vazio="(sugestão)" rotulo={x => x.codigo} onChange={v => muda(i, c.campo, v)} />
          : c.tipo === 'series' ? <textarea rows={1} placeholder="uma por linha" value={l[c.campo] ?? ''} onChange={e => muda(i, c.campo, e.target.value)} />
          : <input type={c.tipo === 'numero' ? 'number' : c.tipo === 'data' ? 'date' : 'text'} step="any" value={l[c.campo] ?? ''} onChange={e => muda(i, c.campo, e.target.value)} />}
      </td>)}<td><button type="button" className="pequeno perigo" onClick={() => setLinhas(linhas.filter((_, j) => j !== i))}>×</button></td></tr>)}</tbody>
    </table><div className="botoes"><button type="button" className="pequeno" onClick={() => setLinhas([...linhas, { ...nova }])}>+ Linha</button></div></div>
  )
}

export function useLista(url: string) {
  const [lista, setLista] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(url).then(setLista).catch(e => setErro(e.message)) }, [url])
  useEffect(carregar, [carregar])
  return { lista, carregar, erro, setErro }
}

export async function pedirMotivo(texto: string): Promise<string | null> {
  const m = await pedirTexto(texto)
  return m && m.trim().length >= 3 ? m.trim() : null
}

// ---- ERP-0063 Painel de estoque ------------------------------------------------------------

export function PainelEstoque() {
  const [d, setD] = useState<any>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api('/estoque/painel').then(setD).catch(e => setErro(e.message)) }, [])
  const fmt = (k: any) => (k.quantidade === null ? '—' : k.indicador.includes('valor') || k.indicador.includes('Valor') ? brl(k.quantidade) : num(k.quantidade, k.indicador.includes('%') ? 1 : 0))
  return (
    <>
      <div className="topo"><h1>Painel de estoque</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {d && <>
        <div className="cards">
          <div className="card kpi"><div className="rotulo">Saldo físico</div><div className="valor">{num(d.saldo_fisico, 0)}</div></div>
          <div className="card kpi"><div className="rotulo">Disponível</div><div className="valor">{num(d.saldo_disponivel, 0)}</div></div>
          <div className="card kpi"><div className="rotulo">Reservado</div><div className="valor">{num(d.saldo_reservado, 0)}</div></div>
          <div className={`card kpi${d.saldo_bloqueado > 0 ? ' alerta' : ''}`}><div className="rotulo">Bloqueado</div><div className="valor">{num(d.saldo_bloqueado, 0)}</div></div>
          <div className="card kpi"><div className="rotulo">Valor do estoque</div><div className="valor">{brl(d.valor_estoque)}</div></div>
          <div className={`card kpi${d.itens_abaixo_minimo ? ' alerta' : ''}`}><div className="rotulo">Itens abaixo do mínimo</div><div className="valor">{d.itens_abaixo_minimo}</div></div>
          <div className={`card kpi${d.itens_vencendo ? ' alerta' : ''}`}><div className="rotulo">Lotes vencendo</div><div className="valor">{d.itens_vencendo}</div></div>
          <div className="card kpi"><div className="rotulo">Acuracidade de inventário</div><div className="valor">{d.acuracidade_inventario === null ? '—' : `${num(d.acuracidade_inventario, 1)}%`}</div></div>
        </div>
        <h2>Indicadores</h2>
        <div className="tabela"><table><thead><tr><th>Indicador</th><th className="num">Quantidade</th><th className="num">Comparativo</th><th>Referência</th></tr></thead>
          <tbody>{d.kpis.map((k: any) => <tr key={k.indicador}><td>{k.indicador}</td><td className="num">{fmt(k)}</td>
            <td className="num">{k.comparativo === null ? '' : k.indicador.includes('Valor') ? brl(k.comparativo) : num(k.comparativo, 0)}</td><td className="muted">{k.texto}</td></tr>)}</tbody></table></div>
        <h2>Pendências operacionais</h2>
        <div className="cards">{Object.entries(d.pendencias).map(([k, v]) => <div key={k} className="card kpi"><div className="rotulo">{k}</div><div className="valor">{String(v)}</div></div>)}</div>
      </>}
    </>
  )
}

// ---- Parâmetros e controles do produto -------------------------------------------------------

export function ParametrosEstoque() {
  const { pode } = useAuth()
  const cad = useCad()
  const [p, setP] = useState<any>(null)
  const [produtos, setProdutos] = useState<any[]>([])
  const [planos, setPlanos] = useState<any[]>([])
  const [edit, setEdit] = useState<any>(null)
  const [erro, setErro] = useState('')
  const carregar = () => { api('/estoque/parametros').then(setP).catch(e => setErro(e.message)); api('/estoque/produtos-wms').then(setProdutos); api('/estoque/planos-inspecao').then(setPlanos).catch(() => undefined) }
  useEffect(carregar, [])
  const conta = (campo: string, rotulo: string) => <label className="span2">{rotulo}<Sel itens={cad.contas} value={p[campo]} rotulo={cad.rotConta} vazio="(não contabiliza)" onChange={v => setP({ ...p, [campo]: n(v) })} /></label>
  return (
    <>
      <div className="topo"><h1>Parâmetros do estoque</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {p && <div className="card"><div className="form">
        {conta('conta_estoque_id', 'Conta de estoque')}{conta('conta_perdas_id', 'Perdas e quebras')}{conta('conta_sobras_id', 'Sobras de inventário')}
        {conta('conta_transito_id', 'Estoque em trânsito')}{conta('conta_reavaliacao_id', 'Contrapartida da reavaliação')}{conta('conta_consumo_id', 'Consumo interno (padrão)')}
        <label>Tolerância do inventário (%)<input type="number" step="0.01" value={p.tolerancia_inventario} onChange={e => setP({ ...p, tolerancia_inventario: e.target.value })} /></label>
        <label>Alerta de validade (dias)<input type="number" value={p.dias_alerta_validade} onChange={e => setP({ ...p, dias_alerta_validade: e.target.value })} /></label>
        <label>Validade padrão da reserva (dias)<input type="number" value={p.dias_reserva_padrao} onChange={e => setP({ ...p, dias_reserva_padrao: e.target.value })} /></label>
      </div>{pode('EST_PARAMETROS', 'alterar') && <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/estoque/parametros', { method: 'PUT', body: { ...p, tolerancia_inventario: Number(p.tolerancia_inventario), dias_alerta_validade: Number(p.dias_alerta_validade), dias_reserva_padrao: Number(p.dias_reserva_padrao) } }), setErro, setP)}>Salvar parâmetros</button></div>}</div>}
      <h2>Controles por produto</h2>
      <div className="tabela"><table><thead><tr><th>Produto</th><th>Lote</th><th>Validade</th><th>Série</th><th>Inspeção</th><th className="num">Volume (m³/un)</th><th className="num">Garantia (dias)</th></tr></thead>
        <tbody>{produtos.map(x => <tr key={x.produto_id} className="clicavel" onClick={() => pode('EST_PARAMETROS', 'alterar') && setEdit({ ...x })}><td>{x.codigo} - {x.descricao}</td>
          <td>{x.controla_lote ? 'sim' : ''}</td><td>{x.controla_validade ? 'sim' : ''}</td><td>{x.controla_serie ? 'sim' : ''}</td><td>{x.exige_inspecao ? 'quarentena' : ''}</td>
          <td className="num">{num(x.volume_unitario, 4)}</td><td className="num">{x.dias_garantia}</td></tr>)}</tbody></table></div>
      {edit && <Modal estreito titulo={`Controles de ${edit.codigo}`} onFechar={() => setEdit(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          {[['controla_lote', 'Controla lote'], ['controla_validade', 'Controla validade (FEFO)'], ['controla_serie', 'Controla número de série'], ['exige_inspecao', 'Inspeção de recebimento (quarentena)']].map(([c, r]) =>
            <label key={c} className="check span4"><input type="checkbox" checked={edit[c]} onChange={e => setEdit({ ...edit, [c]: e.target.checked })} /> {r}</label>)}
          <label className="span4">Plano de inspeção<Sel itens={planos} value={edit.plano_inspecao_id} rotulo={x => `${x.codigo} - ${x.descricao}`} onChange={v => setEdit({ ...edit, plano_inspecao_id: n(v) })} /></label>
          <label className="span2">Volume unitário (m³)<input type="number" step="any" value={edit.volume_unitario} onChange={e => setEdit({ ...edit, volume_unitario: e.target.value })} /></label>
          <label className="span2">Garantia (dias)<input type="number" value={edit.dias_garantia} onChange={e => setEdit({ ...edit, dias_garantia: e.target.value })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setEdit(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api(`/estoque/produtos-wms/${edit.produto_id}`, { method: 'PUT', body: { ...edit, volume_unitario: Number(edit.volume_unitario), dias_garantia: Number(edit.dias_garantia) } }), setErro, () => { setEdit(null); carregar() })}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0070 Endereçamento --------------------------------------------------------------

const TIPOS_END = ['PULMAO', 'PICKING', 'RECEBIMENTO', 'EXPEDICAO', 'QUARENTENA']

export function Enderecos() {
  const { pode } = useAuth()
  const cad = useCad()
  const [filtro, setFiltro] = useState({ local_id: '', tipo: '' })
  const { lista, carregar, erro, setErro } = useLista(`/estoque/enderecos?${new URLSearchParams(Object.entries(filtro).filter(([, v]) => v))}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [aba, setAba] = useState('id')
  const [mover, setMover] = useState<any>(null)
  const abrir = (id: number) => api(`/estoque/enderecos/${id}`).then(setSel).catch(e => setErro(e.message))
  const salvar = () => {
    const corpo = { ...form, local_id: n(form.local_id), capacidade_peso: Number(form.capacidade_peso || 0), capacidade_volume: Number(form.capacidade_volume || 0), produto_fixo_id: n(form.produto_fixo_id) }
    tentar(() => api(form.id ? `/estoque/enderecos/${form.id}` : '/estoque/enderecos', { method: form.id ? 'PUT' : 'POST', body: corpo }), setErro, r => { setForm(null); setSel(r); carregar() })
  }
  return (
    <>
      <div className="topo"><h1>Endereçamento</h1>{pode('EST_ENDERECOS', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ local_id: cad.locais[0]?.id ?? '', zona: '', rua: '', modulo: '', nivel: '', posicao: '', tipo: 'PULMAO', capacidade_peso: 0, capacidade_volume: 0, estrategia_putaway: 'LIVRE', produto_fixo_id: '', ativo: true }) }}>Novo endereço</button>}</div>
      <div className="filtros">
        <label>Local<Sel itens={cad.locais} value={filtro.local_id} vazio="Todos" rotulo={cad.rotLocal} onChange={v => setFiltro({ ...filtro, local_id: v })} /></label>
        <label>Tipo<select value={filtro.tipo} onChange={e => setFiltro({ ...filtro, tipo: e.target.value })}><option value="">Todos</option>{TIPOS_END.map(t => <option key={t}>{t}</option>)}</select></label>
      </div>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Endereço</th><th>Local</th><th>Tipo</th><th>Putaway</th><th className="num">Peso ocupado</th><th className="num">Volume ocupado</th><th className="num">Ocupação</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(e => <tr key={e.id} className={`clicavel${sel?.id === e.id ? ' selecionada' : ''}`} onClick={() => abrir(e.id)}><td>{e.codigo}</td><td>{e.local}</td><td>{e.tipo}</td><td>{e.estrategia_putaway}{e.produto_fixo ? ` · ${e.produto_fixo}` : ''}</td>
          <td className="num">{num(e.peso_ocupado, 2)}{e.capacidade_peso > 0 && ` / ${num(e.capacidade_peso, 0)}`} kg</td><td className="num">{num(e.volume_ocupado, 3)}{e.capacidade_volume > 0 && ` / ${num(e.capacidade_volume, 2)}`} m³</td>
          <td className="num">{e.ocupacao_percentual === null ? '' : `${e.ocupacao_percentual}%`}</td><td>{e.bloqueado ? <Situacao s="BLOQUEADO" /> : e.ativo ? 'ativo' : 'inativo'}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum endereço.</div>}</div>
      {sel && <>
        <h2>{sel.codigo} · {sel.local}{sel.bloqueado && ` · bloqueado: ${sel.motivo_bloqueio}`}</h2>
        <div className="botoes">
          {pode('EST_ENDERECOS', 'alterar') && <button onClick={() => { setAba('id'); setForm({ ...sel, produto_fixo_id: sel.produto_fixo_id ?? '' }) }}>Alterar</button>}
          {pode('EST_ENDERECOS', 'bloquear') && <button className={sel.bloqueado ? '' : 'perigo'} onClick={async () => { const m = sel.bloqueado ? '' : await pedirMotivo('Motivo do bloqueio:'); if (sel.bloqueado || m) tentar(() => api(`/estoque/enderecos/${sel.id}/bloqueio`, { body: { bloquear: !sel.bloqueado, motivo: m } }), setErro, r => { setSel(r); carregar() }) }}>{sel.bloqueado ? 'Desbloquear' : 'Bloquear'}</button>}
          {pode('EST_ENDERECOS', 'excluir') && <button className="perigo" onClick={async () => (await confirmar('Excluir o endereço?')) && tentar(() => api(`/estoque/enderecos/${sel.id}`, { method: 'DELETE' }), setErro, () => { setSel(null); carregar() })}>Excluir</button>}
        </div>
        <h2>Ocupação</h2>
        <div className="tabela"><table><thead><tr><th>SKU</th><th>Lote</th><th>Validade</th><th className="num">Quantidade</th><th className="num">Volume (m³)</th><th className="num">Peso (kg)</th><th /></tr></thead>
          <tbody>{sel.ocupacao.map((o: any) => <tr key={o.posicao_id}><td>{o.produto}</td><td>{o.lote}</td><td>{dataBR(o.validade)}</td><td className="num">{num(o.quantidade, 2)}</td><td className="num">{num(o.volume, 3)}</td><td className="num">{num(o.peso, 2)}</td>
            <td>{pode('EST_ENDERECOS', 'movimentar') && <button className="pequeno" onClick={() => setMover({ produto_id: o.produto_id, lote_id: o.lote_id, quantidade: o.quantidade, endereco_destino_id: '' })}>Transferir</button>}</td></tr>)}</tbody></table>
          {sel.ocupacao.length === 0 && <div className="vazio">Endereço vazio.</div>}</div>
        <Eventos eventos={sel.eventos} />
      </>}
      {mover && <Modal estreito titulo="Transferência interna" onFechar={() => setMover(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form"><label className="span2">Quantidade<input type="number" step="any" value={mover.quantidade} onChange={e => setMover({ ...mover, quantidade: e.target.value })} /></label>
          <label className="span2">Destino<Sel itens={lista.filter(e => e.local_id === sel.local_id && e.id !== sel.id)} value={mover.endereco_destino_id} vazio="(não endereçado)" rotulo={e => e.codigo} onChange={v => setMover({ ...mover, endereco_destino_id: v })} /></label></div>
        <div className="botoes"><button onClick={() => setMover(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api(`/estoque/enderecos/${sel.id}/mover`, { body: { ...mover, quantidade: Number(mover.quantidade), endereco_destino_id: n(mover.endereco_destino_id) } }), setErro, r => { setMover(null); setSel(r); carregar() })}>Transferir</button></div>
      </Modal>}
      {form && <Modal titulo={form.id ? `Endereço ${form.codigo}` : 'Novo endereço'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['ocup', 'Ocupação']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' ? <div className="form">
          <label className="span2">Depósito (local)<Sel itens={cad.locais} value={form.local_id} rotulo={cad.rotLocal} onChange={v => setForm({ ...form, local_id: v })} /></label>
          <label className="span2">Zona<input value={form.zona} onChange={e => setForm({ ...form, zona: e.target.value })} /></label>
          {[['rua', 'Rua'], ['modulo', 'Módulo'], ['nivel', 'Nível'], ['posicao', 'Posição']].map(([c, r]) => <label key={c}>{r}<input maxLength={5} value={form[c]} onChange={e => setForm({ ...form, [c]: e.target.value })} /></label>)}
          <label className="span2">Tipo de endereço<select value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })}>{TIPOS_END.map(t => <option key={t}>{t}</option>)}</select></label>
          <label className="span2">Estratégia de putaway<select value={form.estrategia_putaway} onChange={e => setForm({ ...form, estrategia_putaway: e.target.value })}>{['LIVRE', 'FIXO', 'MESMO_PRODUTO'].map(t => <option key={t}>{t}</option>)}</select></label>
          {form.estrategia_putaway === 'FIXO' && <label className="span4">Produto do endereço<Sel itens={cad.produtos} value={form.produto_fixo_id} rotulo={cad.rotProduto} onChange={v => setForm({ ...form, produto_fixo_id: v })} /></label>}
          <label className="span2">Capacidade peso (kg, 0 = livre)<input type="number" step="any" value={form.capacidade_peso} onChange={e => setForm({ ...form, capacidade_peso: e.target.value })} /></label>
          <label className="span2">Capacidade volume (m³, 0 = livre)<input type="number" step="any" value={form.capacidade_volume} onChange={e => setForm({ ...form, capacidade_volume: e.target.value })} /></label>
          <label className="check span4"><input type="checkbox" checked={form.ativo} onChange={e => setForm({ ...form, ativo: e.target.checked })} /> Ativo</label>
        </div> : <p className="muted">A ocupação (SKU, lote, quantidade e volume) é calculada pelas posições armazenadas; veja o detalhe do endereço.</p>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0068 Reservas ------------------------------------------------------------------

export function Reservas() {
  const { pode } = useAuth()
  const cad = useCad()
  const [status, setStatus] = useState('ATIVA')
  const { lista, carregar, erro, setErro } = useLista(`/estoque/reservas${status ? `?status=${status}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [aba, setAba] = useState('id')
  const abrir = (id: number) => api(`/estoque/reservas/${id}`).then(setSel)
  const salvar = () => {
    const corpo = { ...form, local_id: n(form.local_id), movimento_id: n(form.movimento_id), parceiro_id: n(form.parceiro_id), prioridade: Number(form.prioridade), data_expiracao: form.data_expiracao || null,
      itens: form.itens.map((i: any) => ({ produto_id: n(i.produto_id), quantidade: Number(i.quantidade), lote_id: n(i.lote_id), data_expiracao: i.data_expiracao || null })) }
    tentar(() => api(form.id ? `/estoque/reservas/${form.id}` : '/estoque/reservas', { method: form.id ? 'PUT' : 'POST', body: corpo }), setErro, r => { setForm(null); setSel(r); carregar() })
  }
  return (
    <>
      <div className="topo"><h1>Reservas de estoque</h1>
        {pode('EST_RESERVAS', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ origem_tipo: 'MANUAL', local_id: cad.locais[0]?.id ?? '', movimento_id: '', documento_ref: '', parceiro_id: '', prioridade: 3, data_expiracao: '', liberacao_automatica: true, parcial: false, itens: [{ produto_id: '', quantidade: '' }] }) }}>Nova reserva</button>}
        {pode('EST_RESERVAS', 'liberar') && <button onClick={() => tentar(() => api('/estoque/reservas/expirar', { body: {} }), setErro, async r => { await avisar(`${r.itens_expirados} item(ns) expirado(s)`); carregar() })}>Expirar vencidas</button>}</div>
      <div className="filtros"><label>Situação<select value={status} onChange={e => setStatus(e.target.value)}><option value="">Todas</option>{['ATIVA', 'ATENDIDA', 'LIBERADA', 'EXPIRADA'].map(s => <option key={s}>{s}</option>)}</select></label></div>
      <p className="muted">A reserva tira o saldo do disponível: nenhum outro documento consome o reservado. O faturamento do pedido de origem consome a própria reserva; a vencida com liberação automática deixa de bloquear e é expirada pela rotina.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Origem</th><th>Documento</th><th>Cliente</th><th>Local</th><th>Prioridade</th><th>Expira</th><th className="num">Reservado</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(r => <tr key={r.id} className={`clicavel${sel?.id === r.id ? ' selecionada' : ''}`} onClick={() => abrir(r.id)}><td>{r.numero}</td><td>{r.origem_tipo}</td><td>{r.documento_ref ?? (r.movimento_id ? `Pedido #${r.movimento_id}` : '')}</td><td>{r.parceiro}</td><td>{r.local}</td><td>{r.prioridade}</td><td>{dataBR(r.data_expiracao)}</td><td className="num">{num(r.saldo_reservado, 2)}</td><td><Situacao s={r.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma reserva.</div>}</div>
      {sel && <>
        <h2>Reserva {sel.numero}{sel.motivo && ` · ${sel.motivo}`}</h2>
        {sel.status === 'ATIVA' && <div className="botoes">
          {pode('EST_RESERVAS', 'alterar') && <button onClick={() => { setAba('id'); setForm({ ...sel, movimento_id: sel.movimento_id ?? '', parceiro_id: sel.parceiro_id ?? '', itens: sel.itens.map((i: any) => ({ produto_id: i.produto_id, quantidade: i.quantidade_solicitada || i.quantidade, lote_id: i.lote_id ?? '', data_expiracao: i.data_expiracao ?? '' })) }) }}>Alterar</button>}
          {pode('EST_RESERVAS', 'liberar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo da liberação do saldo:'); if (m) tentar(() => api(`/estoque/reservas/${sel.id}/liberar`, { body: { motivo: m } }), setErro, r => { setSel(r); carregar() }) }}>Liberar</button>}
        </div>}
        <div className="tabela"><table><thead><tr><th>SKU</th><th>Lote</th><th className="num">Solicitada</th><th className="num">Reservada</th><th className="num">Consumida</th><th>Expiração</th><th>Situação</th></tr></thead>
          <tbody>{sel.itens.map((i: any) => <tr key={i.id}><td>{i.produto}</td><td>{i.lote}</td><td className="num">{num(i.quantidade_solicitada, 2)}</td><td className="num">{num(i.quantidade, 2)}</td><td className="num">{num(i.quantidade_consumida, 2)}</td><td>{dataBR(i.data_expiracao)}</td><td><Situacao s={i.status} /></td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Reserva ${form.numero}` : 'Nova reserva'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['itens', 'Itens reserva']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' ? <div className="form">
          <label>Origem<select value={form.origem_tipo} onChange={e => setForm({ ...form, origem_tipo: e.target.value })}>{['MANUAL', 'PEDIDO_VENDA', 'FORMALIZACAO'].map(t => <option key={t}>{t}</option>)}</select></label>
          <label>Pedido de origem (id)<input type="number" value={form.movimento_id} onChange={e => setForm({ ...form, movimento_id: e.target.value })} /></label>
          <label className="span2">Documento<input value={form.documento_ref ?? ''} onChange={e => setForm({ ...form, documento_ref: e.target.value })} /></label>
          <label className="span2">Local de origem<Sel itens={cad.locais} value={form.local_id} rotulo={cad.rotLocal} onChange={v => setForm({ ...form, local_id: v })} /></label>
          <label className="span2">Cliente<Sel itens={cad.parceiros} value={form.parceiro_id} rotulo={p => p.nome} onChange={v => setForm({ ...form, parceiro_id: v })} /></label>
          <label>Prioridade (1 alta)<input type="number" min={1} max={5} value={form.prioridade} onChange={e => setForm({ ...form, prioridade: e.target.value })} /></label>
          <label>Data de expiração<input type="date" value={form.data_expiracao ?? ''} onChange={e => setForm({ ...form, data_expiracao: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={form.liberacao_automatica} onChange={e => setForm({ ...form, liberacao_automatica: e.target.checked })} /> Liberação automática</label>
          <label className="check"><input type="checkbox" checked={form.parcial} onChange={e => setForm({ ...form, parcial: e.target.checked })} /> Aceita reserva parcial</label>
        </div> : <Grade cad={cad} linhas={form.itens} setLinhas={l => setForm({ ...form, itens: l })} nova={{ produto_id: '', quantidade: '' }}
          colunas={[{ campo: 'produto_id', rotulo: 'SKU', tipo: 'produto' }, { campo: 'quantidade', rotulo: 'Qtd reservada', tipo: 'numero' }, { campo: 'data_expiracao', rotulo: 'Data expiração', tipo: 'data' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Reservar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0065 Entrada de materiais ------------------------------------------------------

export function EntradasMateriais() {
  const { pode } = useAuth()
  const cad = useCad()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/estoque/entradas${status ? `?status=${status}` : ''}`)
  const [pendentes, setPendentes] = useState<any[]>([])
  const [enderecos, setEnderecos] = useState<any[]>([])
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [aba, setAba] = useState('id')
  useEffect(() => { api('/estoque/entradas/pendentes').then(setPendentes).catch(() => undefined); api('/estoque/enderecos').then(setEnderecos).catch(() => undefined) }, [lista])
  const abrir = (id: number) => api(`/estoque/entradas/${id}`).then(setSel)
  const acao = (caminho: string, body?: any) => tentar(() => api(`/estoque/entradas/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r); carregar() })
  const salvar = () => {
    const corpo = { ...form, recebimento_id: n(form.recebimento_id), fornecedor_id: n(form.fornecedor_id), local_id: n(form.local_id), data: form.data || null,
      linhas: form.tipo_entrada === 'RECEBIMENTO_COMPRA' && !form.linhas.some((l: any) => l.produto_id) ? [] : form.linhas.map((l: any) => ({
        produto_id: n(l.produto_id), quantidade: Number(l.quantidade), custo_unitario: Number(l.custo_unitario || 0), lote: l.lote || null, data_validade: l.data_validade || null,
        data_fabricacao: l.data_fabricacao || null, series: l.series ? String(l.series).split(/\n|,/).filter(Boolean) : null, endereco_id: n(l.endereco_id), recebimento_item_id: n(l.recebimento_item_id) })) }
    tentar(() => api(form.id ? `/estoque/entradas/${form.id}` : '/estoque/entradas', { method: form.id ? 'PUT' : 'POST', body: corpo }), setErro, r => { setForm(null); setSel(r); carregar() })
  }
  const novo = (rec?: any) => { setAba('id'); setForm({ tipo_entrada: rec ? 'RECEBIMENTO_COMPRA' : 'AVULSA', recebimento_id: rec?.id ?? '', fornecedor_id: '', documento_origem: '', data: hoje(), local_id: rec?.local_id ?? cad.locais[0]?.id ?? '', anexos: '', observacao: '', linhas: rec ? [] : [{ produto_id: '', quantidade: '', custo_unitario: '' }] }) }
  return (
    <>
      <div className="topo"><h1>Entrada de materiais</h1>{pode('EST_ENTRADAS', 'incluir') && <button className="primario" onClick={() => novo()}>Nova entrada avulsa</button>}</div>
      {pendentes.length > 0 && <><h2>Recebimentos de compras aguardando armazenagem</h2>
        <div className="tabela"><table><thead><tr><th>Recebimento</th><th>OC</th><th>Fornecedor</th><th>NF</th><th>Data</th><th>Local</th><th /></tr></thead>
          <tbody>{pendentes.map(p => <tr key={p.id}><td>{p.numero}</td><td>{p.ordem}</td><td>{p.fornecedor}</td><td>{p.nota_fiscal}</td><td>{dataBR(p.data)}</td><td>{p.local}</td>
            <td>{pode('EST_ENTRADAS', 'incluir') && <button className="pequeno primario" onClick={() => tentar(() => api('/estoque/entradas', { body: { tipo_entrada: 'RECEBIMENTO_COMPRA', recebimento_id: p.id, linhas: [] } }), setErro, r => { setSel(r); carregar() })}>Armazenar</button>}</td></tr>)}</tbody></table></div></>}
      <div className="filtros"><label>Situação<select value={status} onChange={e => setStatus(e.target.value)}><option value="">Todas</option>{['RASCUNHO', 'EM_CONFERENCIA', 'CONFERIDA', 'ARMAZENADA', 'CANCELADA', 'ESTORNADA'].map(s => <option key={s}>{s}</option>)}</select></label></div>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Tipo</th><th>Documento origem</th><th>Fornecedor</th><th>Data</th><th>Local destino</th><th className="num">Custo aquisição</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(e => <tr key={e.id} className={`clicavel${sel?.id === e.id ? ' selecionada' : ''}`} onClick={() => abrir(e.id)}><td>{e.numero}</td><td>{e.tipo_entrada.replace(/_/g, ' ')}</td><td>{e.documento_origem}</td><td>{e.fornecedor}</td><td>{dataBR(e.data)}</td><td>{e.local}</td><td className="num">{brl(e.custo_aquisicao)}</td><td><Situacao s={e.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma entrada.</div>}</div>
      {sel && <>
        <h2>Entrada {sel.numero} · {sel.documento_origem}</h2>
        <div className="botoes">
          {sel.status === 'RASCUNHO' && pode('EST_ENTRADAS', 'alterar') && <button onClick={() => { setAba('id'); setForm({ ...sel, recebimento_id: sel.recebimento_id ?? '', fornecedor_id: sel.fornecedor_id ?? '', linhas: sel.linhas.map((l: any) => ({ ...l, series: l.series ?? '', endereco_id: l.endereco_id ?? '' })) }) }}>Alterar</button>}
          {sel.status === 'RASCUNHO' && pode('EST_ENTRADAS', 'conferir') && <button className="primario" onClick={() => acao('conferir')}>Pré-recebimento (conferência)</button>}
          {sel.status === 'CONFERIDA' && pode('EST_ENTRADAS', 'armazenar') && <button className="primario" onClick={async () => (await confirmar('Armazenar (lote, série, quarentena e endereço)?')) && acao('armazenar')}>Armazenar</button>}
          {['RASCUNHO', 'EM_CONFERENCIA', 'CONFERIDA'].includes(sel.status) && pode('EST_ENTRADAS', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
          {sel.status === 'ARMAZENADA' && sel.tipo_entrada !== 'RECEBIMENTO_COMPRA' && pode('EST_ENTRADAS', 'estornar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do estorno:'); if (m) acao('estornar', { motivo: m }) }}>Estornar</button>}
        </div>
        {sel.status === 'EM_CONFERENCIA' && <p className="aviso">Aguardando a conferência física cega {sel.conferencia_id ? `(nº interno ${sel.conferencia_id})` : ''} em Estoque → Conferência física.</p>}
        <div className="tabela"><table><thead><tr><th>SKU</th><th className="num">Qtd</th><th>Lote</th><th>Validade</th><th>Séries</th><th>Endereço</th><th className="num">Custo</th><th className="num">Valor</th></tr></thead>
          <tbody>{sel.linhas.map((l: any) => <tr key={l.id}><td>{l.produto}</td><td className="num">{num(l.quantidade, 2)}</td><td>{l.lote}</td><td>{dataBR(l.data_validade)}</td><td>{(l.series ?? '').split('\n').join(', ')}</td><td>{l.endereco}</td><td className="num">{num(l.custo_unitario, 4)}</td><td className="num">{brl(l.valor)}</td></tr>)}</tbody></table></div>
        {sel.inspecoes?.length > 0 && <p className="aviso">Quarentena: {sel.inspecoes.map((i: any) => `inspeção ${i.numero} (${i.status})`).join(', ')}.</p>}
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Entrada ${form.numero}` : 'Nova entrada'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['val', 'Valores e cálculos'], ['arq', 'Arquivos e evidências'], ['linhas', 'Linhas de entrada']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' && <div className="form">
          <label className="span2">Tipo de entrada<select value={form.tipo_entrada} onChange={e => setForm({ ...form, tipo_entrada: e.target.value })}>{['AVULSA', 'BONIFICACAO', 'DEVOLUCAO_INTERNA', 'RECEBIMENTO_COMPRA'].map(t => <option key={t}>{t}</option>)}</select></label>
          {form.tipo_entrada === 'RECEBIMENTO_COMPRA' ? <label className="span2">Recebimento<Sel itens={pendentes} value={form.recebimento_id} rotulo={p => `${p.numero} · OC ${p.ordem} · ${p.fornecedor}`} onChange={v => setForm({ ...form, recebimento_id: v })} /></label>
            : <><label className="span2">Fornecedor<Sel itens={cad.parceiros} value={form.fornecedor_id} rotulo={p => p.nome} onChange={v => setForm({ ...form, fornecedor_id: v })} /></label>
              <label className="span2">Local destino<Sel itens={cad.locais} value={form.local_id} rotulo={cad.rotLocal} onChange={v => setForm({ ...form, local_id: v })} /></label>
              <label>Data<input type="date" value={form.data ?? ''} onChange={e => setForm({ ...form, data: e.target.value })} /></label></>}
          <label className="span4">Observação<input value={form.observacao ?? ''} onChange={e => setForm({ ...form, observacao: e.target.value })} /></label>
        </div>}
        {aba === 'val' && <p className="muted">O custo de aquisição é informado por linha; na entrada de compras vem do aceite do recebimento (com frete e custos rateados). Total atual: {brl(form.linhas.reduce((s: number, l: any) => s + Number(l.quantidade || 0) * Number(l.custo_unitario || 0), 0))}.</p>}
        {aba === 'arq' && <div className="form"><label className="span4">Documento de origem *<input value={form.documento_origem ?? ''} onChange={e => setForm({ ...form, documento_origem: e.target.value })} /></label>
          <label className="span4">Anexos (referências)<input value={form.anexos ?? ''} onChange={e => setForm({ ...form, anexos: e.target.value })} /></label></div>}
        {aba === 'linhas' && (form.tipo_entrada === 'RECEBIMENTO_COMPRA' && form.linhas.length === 0
          ? <p className="muted">As linhas vêm do recebimento aceito (produto, quantidade aceita, custo e lote).</p>
          : <Grade cad={cad} linhas={form.linhas} setLinhas={l => setForm({ ...form, linhas: l })} enderecos={enderecos.filter(e => !form.local_id || e.local_id === Number(form.local_id))} nova={{ produto_id: '', quantidade: '', custo_unitario: '' }}
            colunas={[{ campo: 'produto_id', rotulo: 'SKU', tipo: 'produto' }, { campo: 'quantidade', rotulo: 'Qtd', tipo: 'numero' }, { campo: 'custo_unitario', rotulo: 'Custo', tipo: 'numero' },
              { campo: 'lote', rotulo: 'Lote' }, { campo: 'data_validade', rotulo: 'Validade', tipo: 'data' }, { campo: 'series', rotulo: 'Séries', tipo: 'series' }, { campo: 'endereco_id', rotulo: 'Local/endereço', tipo: 'endereco' }]} />)}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0066 Saída e consumo (requisição de consumo interno) ------------------------------

export function RequisicoesConsumo() {
  const { pode } = useAuth()
  const cad = useCad()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/estoque/requisicoes${status ? `?status=${status}` : ''}`)
  const [centros, setCentros] = useState<any[]>([])
  const [lotes, setLotes] = useState<any[]>([])
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [aba, setAba] = useState('id')
  useEffect(() => { api('/contabil/centros-custo').then(setCentros).catch(() => undefined); api('/estoque/lotes?status=LIBERADO').then(setLotes).catch(() => undefined) }, [])
  const abrir = (id: number) => api(`/estoque/requisicoes/${id}`).then(setSel)
  const acao = (caminho: string, body?: any) => tentar(() => api(`/estoque/requisicoes/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r); carregar() })
  const salvar = () => {
    const corpo = { ...form, local_id: n(form.local_id), centro_custo_id: n(form.centro_custo_id), conta_despesa_id: n(form.conta_despesa_id), data: form.data || null,
      linhas: form.linhas.map((l: any) => ({ produto_id: n(l.produto_id), quantidade: Number(l.quantidade), lote_id: n(l.lote_id) })) }
    tentar(() => api(form.id ? `/estoque/requisicoes/${form.id}` : '/estoque/requisicoes', { method: form.id ? 'PUT' : 'POST', body: corpo }), setErro, r => { setForm(null); setSel(r); carregar() })
  }
  return (
    <>
      <div className="topo"><h1>Saída e consumo interno</h1>{pode('EST_REQUISICOES', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ destino: '', local_id: cad.locais[0]?.id ?? '', data: hoje(), centro_custo_id: '', conta_despesa_id: '', responsavel_retirada: '', ordem_producao: '', linhas: [{ produto_id: '', quantidade: '' }] }) }}>Nova requisição</button>}</div>
      <div className="filtros"><label>Situação<select value={status} onChange={e => setStatus(e.target.value)}><option value="">Todas</option>{['RASCUNHO', 'APROVADA', 'ATENDIDA', 'CANCELADA', 'ESTORNADA'].map(s => <option key={s}>{s}</option>)}</select></label></div>
      <p className="muted">Aprovação por outro usuário reserva o saldo; o atendimento baixa pelo custo médio e lança o consumo (débito na natureza da saída, crédito no estoque).</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Data</th><th>Solicitante</th><th>Destino</th><th>Local</th><th>Ordem produção</th><th className="num">Valor</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(r => <tr key={r.id} className={`clicavel${sel?.id === r.id ? ' selecionada' : ''}`} onClick={() => abrir(r.id)}><td>{r.numero}</td><td>{dataBR(r.data)}</td><td>{cad.nomeUsuario(r.solicitante_id)}</td><td>{r.destino}</td><td>{r.local}</td><td>{r.ordem_producao}</td><td className="num">{brl(r.valor_total)}</td><td><Situacao s={r.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma requisição.</div>}</div>
      {sel && <>
        <h2>Requisição {sel.numero} · {sel.destino}{sel.reserva && ` · reserva ${sel.reserva.numero} (${sel.reserva.status})`}</h2>
        <div className="botoes">
          {sel.status === 'RASCUNHO' && pode('EST_REQUISICOES', 'alterar') && <button onClick={() => { setAba('id'); setForm({ ...sel, centro_custo_id: sel.centro_custo_id ?? '', conta_despesa_id: sel.conta_despesa_id ?? '', linhas: sel.linhas.map((l: any) => ({ produto_id: l.produto_id, quantidade: l.quantidade, lote_id: l.lote_id ?? '' })) }) }}>Alterar</button>}
          {sel.status === 'RASCUNHO' && pode('EST_REQUISICOES', 'aprovar') && <button className="primario" onClick={async () => (await confirmar('Aprovar e reservar o saldo?')) && acao('aprovar')}>Aprovar</button>}
          {sel.status === 'APROVADA' && pode('EST_REQUISICOES', 'atender') && <button className="primario" onClick={async () => { const r = await pedirTexto('Responsável pela retirada:', sel.responsavel_retirada ?? ''); if (r) acao('atender', { responsavel_retirada: r }) }}>Atender (baixar)</button>}
          {['RASCUNHO', 'APROVADA'].includes(sel.status) && pode('EST_REQUISICOES', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
          {sel.status === 'ATENDIDA' && pode('EST_REQUISICOES', 'estornar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do estorno:'); if (m) acao('estornar', { motivo: m }) }}>Estornar</button>}
        </div>
        <div className="tabela"><table><thead><tr><th>SKU</th><th>Lote</th><th className="num">Qtd</th><th className="num">Custo</th><th className="num">Valor</th></tr></thead>
          <tbody>{sel.linhas.map((l: any) => <tr key={l.id}><td>{l.produto}</td><td>{l.lote}</td><td className="num">{num(l.quantidade, 2)}</td><td className="num">{num(l.custo_unitario, 4)}</td><td className="num">{brl(l.valor)}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Requisição ${form.numero}` : 'Nova requisição de consumo'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['val', 'Valores e cálculos'], ['cont', 'Contábil e rateios'], ['linhas', 'Linhas saída']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' && <div className="form">
          <label className="span2">Destino *<input value={form.destino} onChange={e => setForm({ ...form, destino: e.target.value })} /></label>
          <label className="span2">Local de origem<Sel itens={cad.locais} value={form.local_id} rotulo={cad.rotLocal} onChange={v => setForm({ ...form, local_id: v })} /></label>
          <label>Data<input type="date" value={form.data ?? ''} onChange={e => setForm({ ...form, data: e.target.value })} /></label>
          <label>Ordem de produção<input value={form.ordem_producao ?? ''} onChange={e => setForm({ ...form, ordem_producao: e.target.value })} /></label>
          <label className="span2">Responsável pela retirada<input value={form.responsavel_retirada ?? ''} onChange={e => setForm({ ...form, responsavel_retirada: e.target.value })} /></label>
        </div>}
        {aba === 'val' && <div className="form"><label className="span4">Centro de custo<Sel itens={centros} value={form.centro_custo_id} rotulo={c => `${c.codigo} - ${c.descricao}`} onChange={v => setForm({ ...form, centro_custo_id: v })} /></label></div>}
        {aba === 'cont' && <div className="form"><label className="span4">Natureza da saída (conta de despesa)<Sel itens={cad.contas} value={form.conta_despesa_id} vazio="(padrão dos parâmetros)" rotulo={cad.rotConta} onChange={v => setForm({ ...form, conta_despesa_id: v })} /></label></div>}
        {aba === 'linhas' && <Grade cad={cad} lotes={lotes} linhas={form.linhas} setLinhas={l => setForm({ ...form, linhas: l })} nova={{ produto_id: '', quantidade: '' }}
          colunas={[{ campo: 'produto_id', rotulo: 'SKU', tipo: 'produto' }, { campo: 'quantidade', rotulo: 'Qtd', tipo: 'numero' }, { campo: 'lote_id', rotulo: 'Lote', tipo: 'lote' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0069 Conferência física ---------------------------------------------------------

export function ConferenciasFisicas() {
  const { pode } = useAuth()
  const [status, setStatus] = useState('EM_CONFERENCIA')
  const { lista, carregar, erro, setErro } = useLista(`/estoque/conferencias${status ? `?status=${status}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [contagens, setContagens] = useState<Record<number, any>>({})
  const [aba, setAba] = useState('cont')
  const abrir = (id: number) => api(`/estoque/conferencias/${id}`).then(c => { setSel(c); setContagens({}) })
  const acao = (caminho: string, body?: any) => tentar(() => api(`/estoque/conferencias/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r); setContagens({}); carregar() })
  const enviar = () => {
    const lista_ = Object.entries(contagens).filter(([, v]) => v.quantidade !== '' && v.quantidade !== undefined)
      .map(([id, v]) => ({ item_id: Number(id), quantidade: Number(v.quantidade), lote_verificado: v.lote_verificado || null, serie_verificada: v.serie_verificada || null, dano_identificado: v.dano_identificado || null, foto: v.foto || null }))
    if (!lista_.length) { setErro('Informe ao menos uma contagem'); return }
    acao('contagens', { contagens: lista_ })
  }
  const muda = (id: number, campo: string, v: string) => setContagens({ ...contagens, [id]: { ...contagens[id], [campo]: v } })
  return (
    <>
      <div className="topo"><h1>Conferência física</h1></div>
      <div className="filtros"><label>Situação<select value={status} onChange={e => setStatus(e.target.value)}><option value="">Todas</option>{['EM_CONFERENCIA', 'CONFERIDA', 'DIVERGENTE', 'ACEITA_COM_DIVERGENCIA', 'CANCELADA'].map(s => <option key={s}>{s}</option>)}</select></label></div>
      <p className="muted">Contagem cega: o conferente não vê a quantidade do documento. Diferença exige recontagem por outro conferente; duas contagens iguais confirmam. A divergência é aceita com justificativa por outro usuário.</p>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Documento recebimento</th><th>Tipo</th><th className="num">Itens</th><th>Responsável</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(c => <tr key={c.id} className={`clicavel${sel?.id === c.id ? ' selecionada' : ''}`} onClick={() => abrir(c.id)}><td>{c.numero}</td><td>{c.documento_ref}</td><td>{c.documento_tipo}</td><td className="num">{c.itens.length}</td><td>{c.responsavel_id ?? ''}</td><td><Situacao s={c.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma conferência.</div>}</div>
      {sel && <>
        <h2>Conferência {sel.numero} · {sel.documento_ref}{sel.cega && ' · contagem cega'}</h2>
        <Abas abas={[['cont', 'Identificação e contagens'], ['fis', 'Fiscal e tributário'], ['arq', 'Arquivos e evidências']]} ativa={aba} onTrocar={setAba} />
        {aba === 'cont' && <div className="tabela"><table><thead><tr><th>SKU</th><th className="num">Qtd documental</th><th className="num">Qtd contada</th><th className="num">Diferença</th><th>Contagens</th><th>Situação</th>{sel.cega && <><th>Contar</th><th>Lote verificado</th><th>Série verificada</th><th>Dano identificado</th><th>Foto</th></>}</tr></thead>
          <tbody>{sel.itens.map((i: any) => <tr key={i.id}><td>{i.produto}</td><td className="num">{i.qtd_documental === null ? '•••' : num(i.qtd_documental, 2)}</td><td className="num">{i.qtd_contada === null ? '' : num(i.qtd_contada, 2)}</td>
            <td className="num">{i.diferenca === null || i.diferenca === undefined ? '' : num(i.diferenca, 2)}</td><td>{i.numero_contagens}</td><td><Situacao s={i.status} /></td>
            {sel.cega && ['PENDENTE', 'RECONTAGEM'].includes(i.status) ? <><td><input type="number" step="any" style={{ width: 90 }} value={contagens[i.id]?.quantidade ?? ''} onChange={e => muda(i.id, 'quantidade', e.target.value)} /></td>
              <td><input style={{ width: 90 }} value={contagens[i.id]?.lote_verificado ?? ''} onChange={e => muda(i.id, 'lote_verificado', e.target.value)} /></td>
              <td><input style={{ width: 110 }} value={contagens[i.id]?.serie_verificada ?? ''} onChange={e => muda(i.id, 'serie_verificada', e.target.value)} /></td>
              <td><input value={contagens[i.id]?.dano_identificado ?? ''} onChange={e => muda(i.id, 'dano_identificado', e.target.value)} /></td>
              <td><input placeholder="arquivo/URL" value={contagens[i.id]?.foto ?? ''} onChange={e => muda(i.id, 'foto', e.target.value)} /></td></> : sel.cega ? <td colSpan={5} /> : null}</tr>)}</tbody></table>
          {!sel.cega && sel.itens.some((i: any) => i.contagens.length) && <><h2>Contagens</h2><div className="tabela"><table><thead><tr><th>SKU</th><th>Operador</th><th className="num">Qtd</th><th>Data</th><th>Foto</th></tr></thead>
            <tbody>{sel.itens.flatMap((i: any) => i.contagens.map((c: any) => <tr key={c.id}><td>{i.produto}</td><td>{c.operador_id}</td><td className="num">{num(c.quantidade, 2)}</td><td>{dataBR(c.data)}</td><td>{c.foto}</td></tr>))}</tbody></table></div></>}</div>}
        {aba === 'fis' && <p className="muted">Responsável pela conferência: {sel.responsavel_id ? `usuário ${sel.responsavel_id}` : 'definido na finalização'}.</p>}
        {aba === 'arq' && <div className="form"><label className="span4">Comprovante / anexo<input defaultValue={sel.comprovante ?? ''} onBlur={e => pode('EST_CONFERENCIAS', 'contar') && tentar(() => api(`/estoque/conferencias/${sel.id}`, { method: 'PUT', body: { comprovante: e.target.value || null } }), setErro, setSel)} /></label>
          {sel.justificativa && <p className="span4">Justificativa: {sel.justificativa}</p>}</div>}
        <div className="botoes">
          {sel.status === 'EM_CONFERENCIA' && pode('EST_CONFERENCIAS', 'contar') && <button onClick={enviar}>Registrar contagens</button>}
          {sel.status === 'EM_CONFERENCIA' && pode('EST_CONFERENCIAS', 'finalizar') && <button className="primario" onClick={async () => (await confirmar('Finalizar a conferência?')) && acao('finalizar')}>Finalizar</button>}
          {sel.status === 'DIVERGENTE' && pode('EST_CONFERENCIAS', 'aceitar') && <button className="perigo" onClick={async () => { const j = await pedirTexto('Justificativa (mín. 10 caracteres) para aceitar a divergência:'); if (j) acao('aceitar', { justificativa: j }) }}>Aceitar divergência</button>}
        </div>
        <Eventos eventos={sel.eventos} />
      </>}
    </>
  )
}

// ---- ERP-0071 Picking ---------------------------------------------------------------------

export function Separacoes() {
  const { pode } = useAuth()
  const cad = useCad()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/estoque/separacoes${status ? `?status=${status}` : ''}`)
  const [reservas, setReservas] = useState<any[]>([])
  const [lotes, setLotes] = useState<any[]>([])
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [coletas, setColetas] = useState<Record<number, any>>({})
  const [aba, setAba] = useState('id')
  useEffect(() => { api('/estoque/reservas?status=ATIVA').then(setReservas).catch(() => undefined); api('/estoque/lotes?status=LIBERADO').then(setLotes).catch(() => undefined) }, [lista])
  const abrir = (id: number) => api(`/estoque/separacoes/${id}`).then(s => { setSel(s); setColetas({}) })
  const acao = (caminho: string, body?: any) => tentar(() => api(`/estoque/separacoes/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r); setColetas({}); carregar() })
  const salvar = () => tentar(() => api('/estoque/separacoes', { body: { ...form, movimento_id: n(form.movimento_id), reserva_id: n(form.reserva_id), local_id: n(form.local_id), operador_id: n(form.operador_id), prioridade: Number(form.prioridade),
    linhas: form.linhas.filter((l: any) => l.produto_id).map((l: any) => ({ produto_id: n(l.produto_id), quantidade: Number(l.quantidade) })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  const registrar = () => acao('coletas', { coletas: Object.entries(coletas).map(([id, c]) => ({ linha_id: Number(id), quantidade_separada: Number(c.quantidade_separada ?? 0), lote_coletado_id: n(c.lote_coletado_id), motivo_falta: c.motivo_falta || null })) })
  return (
    <>
      <div className="topo"><h1>Picking (separação)</h1>{pode('EST_SEPARACAO', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ origem_tipo: 'PEDIDO_VENDA', movimento_id: '', reserva_id: '', documento_ref: '', local_id: cad.locais[0]?.id ?? '', prioridade: 3, operador_id: '', linhas: [{ produto_id: '', quantidade: '' }] }) }}>Nova ordem de separação</button>}</div>
      <div className="filtros"><label>Situação<select value={status} onChange={e => setStatus(e.target.value)}><option value="">Todas</option>{['ABERTA', 'EM_SEPARACAO', 'SEPARADA', 'EXPEDIDA', 'CANCELADA'].map(s => <option key={s}>{s}</option>)}</select></label></div>
      <p className="muted">A ordem reserva o saldo e sugere posição e lote por FEFO (vence primeiro, sai primeiro). Coletar lote de validade posterior ao sugerido é recusado; lote bloqueado ou vencido não é separado.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Ordem</th><th>Pedido origem</th><th>Cliente</th><th>Prioridade</th><th>Operador</th><th className="num">Alvo</th><th className="num">Coletada</th><th className="num">Tempo (min)</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(s => <tr key={s.id} className={`clicavel${sel?.id === s.id ? ' selecionada' : ''}`} onClick={() => abrir(s.id)}><td>{s.numero}</td><td>{s.documento_ref}</td><td>{s.parceiro}</td><td>{s.prioridade}</td><td>{cad.nomeUsuario(s.operador_id)}</td><td className="num">{num(s.quantidade_alvo, 2)}</td><td className="num">{num(s.quantidade_coletada, 2)}</td><td className="num">{s.tempo_coleta ?? ''}</td><td><Situacao s={s.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma ordem.</div>}</div>
      {sel && <>
        <h2>Separação {sel.numero} · {sel.documento_ref} · {sel.local}</h2>
        <div className="botoes">
          {sel.status === 'ABERTA' && pode('EST_SEPARACAO', 'separar') && <button className="primario" onClick={() => acao('iniciar')}>Iniciar coleta</button>}
          {sel.status === 'EM_SEPARACAO' && pode('EST_SEPARACAO', 'separar') && <><button onClick={registrar}>Registrar coleta</button><button className="primario" onClick={async () => (await confirmar('Concluir a separação (volumes vão para a doca)?')) && acao('concluir')}>Concluir</button></>}
          {['ABERTA', 'EM_SEPARACAO'].includes(sel.status) && pode('EST_SEPARACAO', 'alterar') && <button onClick={async () => { const p = await pedirTexto('Nova prioridade (1 a 5):', String(sel.prioridade)); if (p) tentar(() => api(`/estoque/separacoes/${sel.id}`, { method: 'PUT', body: { prioridade: Number(p), operador_id: sel.operador_id } }), setErro, r => { setSel(r); carregar() }) }}>Prioridade</button>}
          {['ABERTA', 'EM_SEPARACAO'].includes(sel.status) && pode('EST_SEPARACAO', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <div className="tabela"><table><thead><tr><th>Produto</th><th>Posição</th><th>Lote (FEFO)</th><th>Validade</th><th className="num">Qtd solicitada</th><th className="num">Qtd separada</th>{sel.status === 'EM_SEPARACAO' && <><th>Coletar</th><th>Lote coletado</th><th>Motivo da falta</th></>}</tr></thead>
          <tbody>{sel.linhas.map((l: any) => <tr key={l.id}><td>{l.produto}</td><td>{l.posicao_coletada ?? l.posicao}</td><td>{l.lote_coletado ?? l.lote}</td><td>{dataBR(l.validade)}</td><td className="num">{num(l.quantidade_solicitada, 2)}</td><td className="num">{num(l.quantidade_separada, 2)}</td>
            {sel.status === 'EM_SEPARACAO' && <><td><input type="number" step="any" style={{ width: 90 }} value={coletas[l.id]?.quantidade_separada ?? ''} onChange={e => setColetas({ ...coletas, [l.id]: { ...coletas[l.id], quantidade_separada: e.target.value } })} /></td>
              <td><Sel itens={lotes.filter(x => x.produto_id === l.produto_id)} value={coletas[l.id]?.lote_coletado_id ?? ''} vazio="(sugerido)" rotulo={x => x.numero} onChange={v => setColetas({ ...coletas, [l.id]: { ...coletas[l.id], lote_coletado_id: v } })} /></td>
              <td><input value={coletas[l.id]?.motivo_falta ?? ''} onChange={e => setColetas({ ...coletas, [l.id]: { ...coletas[l.id], motivo_falta: e.target.value } })} /></td></>}</tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo="Nova ordem de separação" onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['linhas', 'Linhas picking']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' ? <div className="form">
          <label>Origem<select value={form.origem_tipo} onChange={e => setForm({ ...form, origem_tipo: e.target.value })}>{['PEDIDO_VENDA', 'RESERVA', 'MANUAL'].map(t => <option key={t}>{t}</option>)}</select></label>
          {form.origem_tipo === 'PEDIDO_VENDA' && <label>Pedido origem (id)<input type="number" value={form.movimento_id} onChange={e => setForm({ ...form, movimento_id: e.target.value })} /></label>}
          {form.origem_tipo === 'RESERVA' && <label className="span2">Reserva<Sel itens={reservas} value={form.reserva_id} rotulo={r => `${r.numero} · ${r.documento_ref ?? r.origem_tipo}`} onChange={v => setForm({ ...form, reserva_id: v })} /></label>}
          <label className="span2">Local<Sel itens={cad.locais} value={form.local_id} rotulo={cad.rotLocal} onChange={v => setForm({ ...form, local_id: v })} /></label>
          <label className="span2">Documento<input value={form.documento_ref} onChange={e => setForm({ ...form, documento_ref: e.target.value })} /></label>
          <label>Prioridade<input type="number" min={1} max={5} value={form.prioridade} onChange={e => setForm({ ...form, prioridade: e.target.value })} /></label>
          <label className="span2">Operador<Sel itens={cad.usuarios} value={form.operador_id} rotulo={u => u.nome} onChange={v => setForm({ ...form, operador_id: v })} /></label>
        </div> : form.origem_tipo === 'MANUAL' ? <Grade cad={cad} linhas={form.linhas} setLinhas={l => setForm({ ...form, linhas: l })} nova={{ produto_id: '', quantidade: '' }}
          colunas={[{ campo: 'produto_id', rotulo: 'Produto', tipo: 'produto' }, { campo: 'quantidade', rotulo: 'Qtd solicitada', tipo: 'numero' }]} /> : <p className="muted">As linhas vêm do pedido ou da reserva, com sugestão FEFO de posição e lote.</p>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Gerar ordem</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0072 Packing e expedição ---------------------------------------------------------

export function Expedicoes() {
  const { pode } = useAuth()
  const cad = useCad()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/estoque/expedicoes${status ? `?status=${status}` : ''}`)
  const [separadas, setSeparadas] = useState<any[]>([])
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [aba, setAba] = useState('id')
  useEffect(() => { api('/estoque/separacoes?status=SEPARADA').then(setSeparadas).catch(() => undefined) }, [lista])
  const [rotas, setRotas] = useState<any[]>([])  // claude-1 — fechamento: rotas da logística
  useEffect(() => { api<any[]>('/logistica/rotas').then(setRotas).catch(() => undefined) }, [])
  const abrir = (id: number) => api(`/estoque/expedicoes/${id}`).then(setSel)
  const acao = (caminho: string, body?: any) => tentar(() => api(`/estoque/expedicoes/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r); carregar() })
  const sepForm = separadas.find(s => s.id === Number(form?.separacao_id)) ?? sel?.separacao
  const salvar = () => {
    const corpo = { separacao_id: n(form.separacao_id), embalagem: form.embalagem || null, transportadora_id: n(form.transportadora_id), rota_id: n(form.rota_id), peso_liquido: Number(form.peso_liquido || 0),
      volumes: form.volumes.map((v: any) => ({ id_volume: v.id_volume || null, tipo_caixa: v.tipo_caixa, peso: Number(v.peso), altura: Number(v.altura), largura: Number(v.largura), comprimento: Number(v.comprimento),
        itens: [{ produto_id: n(v.produto_id), quantidade: Number(v.quantidade), series: v.series ? String(v.series).split(/\n|,/).filter(Boolean) : null }] })) }
    tentar(() => api(form.id ? `/estoque/expedicoes/${form.id}` : '/estoque/expedicoes', { method: form.id ? 'PUT' : 'POST', body: corpo }), setErro, r => { setForm(null); setSel(r); carregar() })
  }
  const prodsSep = (sepForm?.linhas ?? []).map((l: any) => ({ id: l.produto_id, codigo: '', descricao: l.produto })).filter((p: any, i: number, a: any[]) => a.findIndex(x => x.id === p.id) === i)
  return (
    <>
      <div className="topo"><h1>Packing e expedição</h1>{pode('EST_EXPEDICAO', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ separacao_id: separadas[0]?.id ?? '', embalagem: '', transportadora_id: '', peso_liquido: '', volumes: [] }) }}>Novo packing</button>}</div>
      <div className="filtros"><label>Situação<select value={status} onChange={e => setStatus(e.target.value)}><option value="">Todas</option>{['EM_PACKING', 'FECHADA', 'EXPEDIDA', 'ENTREGUE', 'CANCELADA'].map(s => <option key={s}>{s}</option>)}</select></label></div>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Pedido origem</th><th>Cliente</th><th>Romaneio</th><th className="num">Volumes</th><th className="num">Peso bruto</th><th className="num">Cubagem (m³)</th><th>Transportadora</th><th>Rastreio</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(e => <tr key={e.id} className={`clicavel${sel?.id === e.id ? ' selecionada' : ''}`} onClick={() => abrir(e.id)}><td>{e.numero}</td><td>{e.pedido_origem}</td><td>{e.cliente}</td><td>{e.romaneio}</td><td className="num">{e.volumes.length}</td><td className="num">{num(e.peso_bruto, 2)}</td><td className="num">{num(e.cubagem, 3)}</td><td>{e.transportadora}</td><td>{e.codigo_rastreio}</td><td><Situacao s={e.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma expedição.</div>}</div>
      {sel && <>
        <h2>Expedição {sel.numero} · separação {sel.separacao_numero}{sel.etiqueta_transporte && ` · etiqueta ${sel.etiqueta_transporte}`}</h2>
        <div className="botoes">
          {sel.status === 'EM_PACKING' && pode('EST_EXPEDICAO', 'alterar') && <button onClick={() => { setAba('vol'); setForm({ ...sel, transportadora_id: sel.transportadora_id ?? '', volumes: sel.volumes.map((v: any) => ({ ...v, produto_id: v.itens[0]?.produto_id, quantidade: v.itens[0]?.quantidade, series: v.itens[0]?.series ?? '' })) }) }}>Volumes</button>}
          {sel.status === 'EM_PACKING' && pode('EST_EXPEDICAO', 'fechar') && <button className="primario" onClick={async () => { const c = await pedirTexto('Comprovante da conferência do packing:'); if (c) acao('fechar', { comprovante_conferencia: c }) }}>Fechar packing</button>}
          {sel.status === 'FECHADA' && pode('EST_EXPEDICAO', 'expedir') && <button className="primario" onClick={() => setForm({ despachar: true, transportadora_id: sel.transportadora_id ?? '', codigo_rastreio: '' })}>Despachar</button>}
          {sel.status === 'EXPEDIDA' && pode('EST_EXPEDICAO', 'expedir') && <><button onClick={async () => { const d = await pedirTexto('Ocorrência de transporte (descrição):'); if (d) acao('ocorrencias', { tipo: 'EM_TRANSITO', descricao: d }) }}>Ocorrência</button>
            <button className="primario" onClick={async () => { const r = await pedirTexto('Recebedor:'); const c = r && (await pedirTexto('Comprovante de entrega (POD):')); if (r && c) acao('entrega', { recebedor: r, comprovante_entrega: c }) }}>Confirmar entrega</button></>}
          {['EM_PACKING', 'FECHADA'].includes(sel.status) && pode('EST_EXPEDICAO', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <div className="tabela"><table><thead><tr><th>ID volume</th><th>Tipo caixa</th><th className="num">Peso</th><th>Dimensões</th><th>Conteúdo</th></tr></thead>
          <tbody>{sel.volumes.map((v: any) => <tr key={v.id}><td>{v.id_volume}</td><td>{v.tipo_caixa}</td><td className="num">{num(v.peso, 2)}</td><td>{v.dimensoes}</td><td>{v.itens.map((i: any) => `${i.produto} × ${num(i.quantidade, 2)}${i.series ? ` [${i.series.split('\n').join(', ')}]` : ''}`).join('; ')}</td></tr>)}</tbody></table>
          {sel.volumes.length === 0 && <div className="vazio">Sem volumes.</div>}</div>
        {sel.ocorrencias.length > 0 && <><h2>Rastreamento</h2><div className="tabela"><table><thead><tr><th>Data</th><th>Tipo</th><th>Descrição</th></tr></thead>
          <tbody>{sel.ocorrencias.map((o: any) => <tr key={o.id}><td>{dataBR(o.data)}</td><td>{o.tipo}</td><td>{o.descricao}</td></tr>)}</tbody></table></div></>}
        <Eventos eventos={sel.eventos} />
      </>}
      {form?.despachar && <Modal estreito titulo="Despachar" onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form"><label className="span4">Transportadora<Sel itens={cad.parceiros} value={form.transportadora_id} rotulo={p => p.nome} onChange={v => setForm({ ...form, transportadora_id: v })} /></label>
          <label className="span4">Código de rastreio<input value={form.codigo_rastreio} onChange={e => setForm({ ...form, codigo_rastreio: e.target.value })} /></label></div>
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api(`/estoque/expedicoes/${sel.id}/despachar`, { body: { transportadora_id: n(form.transportadora_id), codigo_rastreio: form.codigo_rastreio || null } }), setErro, r => { setForm(null); setSel(r); carregar() })}>Despachar</button></div>
      </Modal>}
      {form && !form.despachar && <Modal largo titulo={form.id ? `Packing ${form.numero}` : 'Novo packing'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['fis', 'Fiscal e tributário'], ['vol', 'Volumes']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' && <div className="form">
          <label className="span2">Separação (pedido origem)<Sel itens={form.id ? [sel.separacao] : separadas} value={form.separacao_id} rotulo={s => `${s.numero} · ${s.documento_ref ?? ''}`} onChange={v => setForm({ ...form, separacao_id: v })} /></label>
          <label className="span2">Embalagem<input value={form.embalagem ?? ''} onChange={e => setForm({ ...form, embalagem: e.target.value })} /></label>
          <label className="span2">Transportadora<Sel itens={cad.parceiros} value={form.transportadora_id} rotulo={p => p.nome} onChange={v => setForm({ ...form, transportadora_id: v })} /></label>
          <label className="span2">Rota<Sel itens={rotas.filter(r => r.ativa && !r.filial_destino_id)} value={form.rota_id ?? ''} rotulo={r => `${r.codigo} · ${r.uf_destino ?? ''} · ${r.prazo_dias} dia(s) · ${r.transportadora}`} onChange={v => setForm({ ...form, rota_id: v })} /></label>
          <label>Peso líquido (kg)<input type="number" step="any" value={form.peso_liquido} onChange={e => setForm({ ...form, peso_liquido: e.target.value })} /></label>
        </div>}
        {aba === 'fis' && <p className="muted">O comprovante de conferência é exigido ao fechar o packing; romaneio e etiqueta são gerados no fechamento. A NF-e de saída é emitida pelo faturamento do pedido.</p>}
        {aba === 'vol' && <Grade cad={{ ...cad, produtos: prodsSep, rotProduto: (p: any) => p.descricao }} linhas={form.volumes} setLinhas={l => setForm({ ...form, volumes: l })} nova={{ tipo_caixa: 'Caixa', peso: '', altura: '', largura: '', comprimento: '', produto_id: '', quantidade: '' }}
          colunas={[{ campo: 'id_volume', rotulo: 'ID volume' }, { campo: 'tipo_caixa', rotulo: 'Tipo caixa' }, { campo: 'peso', rotulo: 'Peso', tipo: 'numero' }, { campo: 'altura', rotulo: 'Alt. cm', tipo: 'numero' }, { campo: 'largura', rotulo: 'Larg. cm', tipo: 'numero' },
            { campo: 'comprimento', rotulo: 'Comp. cm', tipo: 'numero' }, { campo: 'produto_id', rotulo: 'Produto', tipo: 'produto' }, { campo: 'quantidade', rotulo: 'Qtd', tipo: 'numero' }, { campo: 'series', rotulo: 'Séries', tipo: 'series' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0073 Inventário rotativo ------------------------------------------------------------

export function Inventarios() {
  const { pode } = useAuth()
  const cad = useCad()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/estoque/inventarios${status ? `?status=${status}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [contagens, setContagens] = useState<Record<number, string>>({})
  const [aba, setAba] = useState('id')
  const abrir = (id: number) => api(`/estoque/inventarios/${id}`).then(i => { setSel(i); setContagens({}) })
  const acao = (caminho: string, body?: any) => tentar(() => api(`/estoque/inventarios/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r.inventario ?? r); setContagens({}); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/estoque/inventarios/${form.id}` : '/estoque/inventarios', { method: form.id ? 'PUT' : 'POST', body: { ...form, local_id: n(form.local_id), data: form.data || null,
    tolerancia_percentual: form.tolerancia_percentual === '' ? null : Number(form.tolerancia_percentual), areas_incluidas: form.areas ? form.areas.split(',').map((a: string) => a.trim()).filter(Boolean) : null, produtos: form.produtos.length ? form.produtos.map(Number) : null } }), setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Inventário rotativo</h1>{pode('EST_INVENTARIO', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ tipo: 'ROTATIVO', plano_contagem: '', data: hoje(), local_id: cad.locais[0]?.id ?? '', areas: '', produtos: [], tolerancia_percentual: '' }) }}>Novo inventário</button>}</div>
      <div className="filtros"><label>Situação<select value={status} onChange={e => setStatus(e.target.value)}><option value="">Todas</option>{['ABERTO', 'EM_CONTAGEM', 'EM_RECONTAGEM', 'CONTADO', 'AJUSTADO', 'CANCELADO'].map(s => <option key={s}>{s}</option>)}</select></label></div>
      <p className="muted">Contagem cega sobre a quantidade congelada no início. Divergência acima da tolerância vai para recontagem por outro operador (a segunda contagem prevalece); o ajuste é aprovado por outro usuário.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Tipo</th><th>Plano de contagem</th><th>Data</th><th>Local</th><th>Áreas</th><th className="num">Itens</th><th className="num">Recontagem</th><th className="num">Acuracidade</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(i => <tr key={i.id} className={`clicavel${sel?.id === i.id ? ' selecionada' : ''}`} onClick={() => abrir(i.id)}><td>{i.numero}</td><td>{i.tipo}</td><td>{i.plano_contagem}</td><td>{dataBR(i.data)}</td><td>{i.local}</td><td>{i.areas_incluidas}</td><td className="num">{i.itens.length}</td><td className="num">{i.itens_recontagem}</td><td className="num">{i.acuracidade === null ? '' : `${num(i.acuracidade, 1)}%`}</td><td><Situacao s={i.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum inventário.</div>}</div>
      {sel && <>
        <h2>Inventário {sel.numero} · {sel.plano_contagem} · tolerância {num(sel.tolerancia_percentual, 2)}%</h2>
        <div className="botoes">
          {sel.status === 'ABERTO' && pode('EST_INVENTARIO', 'alterar') && <button onClick={() => { setAba('id'); setForm({ ...sel, areas: sel.areas_incluidas ?? '', produtos: (sel.produtos_incluidos ?? '').split(',').filter(Boolean) }) }}>Alterar</button>}
          {sel.status === 'ABERTO' && pode('EST_INVENTARIO', 'contar') && <button className="primario" onClick={() => acao('iniciar')}>Iniciar contagem (congelar)</button>}
          {['EM_CONTAGEM', 'EM_RECONTAGEM'].includes(sel.status) && pode('EST_INVENTARIO', 'contar') && <button onClick={() => acao('contagens', { contagens: Object.entries(contagens).filter(([, v]) => v !== '').map(([id, v]) => ({ item_id: Number(id), quantidade: Number(v) })) })}>Registrar contagens</button>}
          {['EM_CONTAGEM', 'EM_RECONTAGEM'].includes(sel.status) && pode('EST_INVENTARIO', 'encerrar') && <button className="primario" onClick={async () => (await confirmar('Encerrar esta contagem?')) && acao('encerrar-contagem')}>Encerrar contagem</button>}
          {sel.status === 'CONTADO' && !sel.ajuste_id && pode('EST_INVENTARIO', 'encerrar') && <button className="primario" onClick={() => acao('ajuste', {})}>Gerar ajuste</button>}
          {!['AJUSTADO', 'CANCELADO'].includes(sel.status) && pode('EST_INVENTARIO', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        {sel.ajuste_id && <p className="aviso">Ajuste gerado (nº interno {sel.ajuste_id}): aprove em Estoque → Ajuste de inventário.</p>}
        <div className="tabela"><table><thead><tr><th>Endereço</th><th>SKU</th><th>Lote</th><th className="num">Qtd sistema</th><th className="num">1ª contagem</th><th className="num">2ª contagem</th><th className="num">Qtd final</th><th className="num">Diferença</th><th className="num">Divergência %</th>{sel.cega && <th>Contar</th>}</tr></thead>
          <tbody>{sel.itens.map((i: any) => <tr key={i.id} className={i.requer_recontagem ? 'alerta' : ''}><td>{i.endereco ?? '(não endereçado)'}</td><td>{i.produto}</td><td>{i.lote}</td>
            <td className="num">{i.qtd_sistema === null ? '•••' : num(i.qtd_sistema, 2)}</td><td className="num">{i.contagem_1 === null ? '' : num(i.contagem_1, 2)}</td><td className="num">{i.contagem_2 === null ? '' : num(i.contagem_2, 2)}</td>
            <td className="num">{i.qtd_final === null ? '' : num(i.qtd_final, 2)}</td><td className="num">{i.diferenca === null || i.diferenca === undefined ? '' : num(i.diferenca, 2)}</td><td className="num">{i.divergencia_percentual === null || i.divergencia_percentual === undefined ? '' : num(i.divergencia_percentual, 2)}</td>
            {sel.cega && <td>{(sel.status === 'EM_CONTAGEM' || i.requer_recontagem) && <input type="number" step="any" style={{ width: 90 }} value={contagens[i.id] ?? ''} onChange={e => setContagens({ ...contagens, [i.id]: e.target.value })} />}</td>}</tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Inventário ${form.numero}` : 'Novo inventário'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['itens', 'Itens contagem']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' ? <div className="form">
          <label>Tipo<select value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })}><option>ROTATIVO</option><option>GERAL</option></select></label>
          <label className="span3">Plano de contagem *<input value={form.plano_contagem} onChange={e => setForm({ ...form, plano_contagem: e.target.value })} /></label>
          <label>Data<input type="date" value={form.data ?? ''} onChange={e => setForm({ ...form, data: e.target.value })} /></label>
          <label className="span2">Local<Sel itens={cad.locais} value={form.local_id} rotulo={cad.rotLocal} onChange={v => setForm({ ...form, local_id: v })} /></label>
          <label>Tolerância (%)<input type="number" step="0.01" placeholder="parâmetro" value={form.tolerancia_percentual ?? ''} onChange={e => setForm({ ...form, tolerancia_percentual: e.target.value })} /></label>
          <label className="span4">Áreas incluídas (zonas, separadas por vírgula)<input value={form.areas} onChange={e => setForm({ ...form, areas: e.target.value })} /></label>
        </div> : <div className="form"><label className="span4">SKUs (rotativo)<select multiple size={10} value={form.produtos.map(String)} onChange={e => setForm({ ...form, produtos: Array.from(e.target.selectedOptions).map(o => o.value) })}>
          {cad.produtos.map(p => <option key={p.id} value={p.id}>{cad.rotProduto(p)}</option>)}</select></label>
          <p className="span4 muted">Os itens (endereço, SKU, lote e quantidade do sistema) são congelados ao iniciar a contagem.</p></div>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0074 Ajuste de inventário ----------------------------------------------------------

export function AjustesInventario() {
  const { pode } = useAuth()
  const cad = useCad()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/estoque/ajustes${status ? `?status=${status}` : ''}`)
  const [lotes, setLotes] = useState<any[]>([])
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [aba, setAba] = useState('id')
  useEffect(() => { api('/estoque/lotes').then(setLotes).catch(() => undefined) }, [])
  const abrir = (id: number) => api(`/estoque/ajustes/${id}`).then(setSel)
  const acao = (caminho: string, body?: any) => tentar(() => api(`/estoque/ajustes/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/estoque/ajustes/${form.id}` : '/estoque/ajustes', { method: form.id ? 'PUT' : 'POST', body: { local_id: n(form.local_id), competencia_contabil: form.competencia_contabil || null, motivo: form.motivo,
    itens: form.itens.map((i: any) => ({ produto_id: n(i.produto_id), lote_id: n(i.lote_id), qtd_aceita: Number(i.qtd_aceita), conta_contabil_id: n(i.conta_contabil_id) })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Ajuste de inventário</h1>{pode('EST_AJUSTES', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ local_id: cad.locais[0]?.id ?? '', competencia_contabil: hoje(), motivo: '', itens: [{ produto_id: '', qtd_aceita: '' }] }) }}>Novo ajuste</button>}</div>
      <div className="filtros"><label>Situação<select value={status} onChange={e => setStatus(e.target.value)}><option value="">Todas</option>{['RASCUNHO', 'EM_APROVACAO', 'APROVADO', 'REJEITADO'].map(s => <option key={s}>{s}</option>)}</select></label></div>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Contagem origem</th><th>Local</th><th>Competência</th><th>Motivo</th><th>Solicitante</th><th>Aprovador</th><th className="num">Custo impactado</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(a => <tr key={a.id} className={`clicavel${sel?.id === a.id ? ' selecionada' : ''}`} onClick={() => abrir(a.id)}><td>{a.numero}</td><td>{a.contagem_origem ?? 'manual'}</td><td>{a.local}</td><td>{dataBR(a.competencia_contabil)}</td><td>{a.motivo}</td><td>{cad.nomeUsuario(a.solicitante_id)}</td><td>{a.aprovador_id ? cad.nomeUsuario(a.aprovador_id) : ''}</td><td className="num">{brl(a.valor_total)}</td><td><Situacao s={a.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum ajuste.</div>}</div>
      {sel && <>
        <h2>Ajuste {sel.numero}{sel.parecer && ` · parecer: ${sel.parecer}`}</h2>
        <div className="botoes">
          {sel.status === 'RASCUNHO' && !sel.inventario_id && pode('EST_AJUSTES', 'alterar') && <button onClick={() => { setAba('id'); setForm({ ...sel, itens: sel.itens.map((i: any) => ({ produto_id: i.produto_id, lote_id: i.lote_id ?? '', qtd_aceita: i.qtd_aceita, conta_contabil_id: i.conta_contabil_id ?? '' })) }) }}>Alterar</button>}
          {sel.status === 'RASCUNHO' && pode('EST_AJUSTES', 'incluir') && <button className="primario" onClick={() => acao('submeter')}>Enviar para aprovação</button>}
          {sel.status === 'EM_APROVACAO' && pode('EST_AJUSTES', 'aprovar') && <><button className="primario" onClick={async () => (await confirmar('Aprovar o ajuste (movimenta estoque e contabiliza)?')) && acao('decidir', { aprovar: true })}>Aprovar</button>
            <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo da rejeição:'); if (m) acao('decidir', { aprovar: false, parecer: m }) }}>Rejeitar</button></>}
        </div>
        <div className="tabela"><table><thead><tr><th>Produto</th><th>Lote</th><th>Endereço</th><th className="num">Qtd sistema</th><th className="num">Qtd aceita</th><th className="num">Variação</th><th className="num">Custo</th><th className="num">Valor</th><th>Conta contábil</th></tr></thead>
          <tbody>{sel.itens.map((i: any) => <tr key={i.id}><td>{i.produto}</td><td>{i.lote}</td><td>{i.endereco}</td><td className="num">{num(i.qtd_sistema, 2)}</td><td className="num">{num(i.qtd_aceita, 2)}</td><td className="num">{num(i.diferenca, 2)}</td><td className="num">{num(i.custo_unitario, 4)}</td><td className="num">{brl(i.valor)}</td><td>{cad.contas.find(c => c.id === i.conta_contabil_id)?.codigo ?? 'parâmetro'}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Ajuste ${form.numero}` : 'Novo ajuste'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['val', 'Valores e cálculos'], ['cont', 'Contábil e rateios'], ['proc', 'Processo e aprovação'], ['itens', 'Ajustes']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' && <div className="form"><label className="span2">Local<Sel itens={cad.locais} value={form.local_id} rotulo={cad.rotLocal} onChange={v => setForm({ ...form, local_id: v })} /></label></div>}
        {aba === 'val' && <p className="muted">Quantidade do sistema, diferença e custo impactado (custo médio) são calculados no servidor ao salvar.</p>}
        {aba === 'cont' && <div className="form"><label>Competência contábil<input type="date" value={form.competencia_contabil ?? ''} onChange={e => setForm({ ...form, competencia_contabil: e.target.value })} /></label></div>}
        {aba === 'proc' && <div className="form"><label className="span4">Motivo do ajuste *<input value={form.motivo} onChange={e => setForm({ ...form, motivo: e.target.value })} /></label><p className="span4 muted">O aprovador deve ser outro usuário.</p></div>}
        {aba === 'itens' && <Grade cad={cad} lotes={lotes} linhas={form.itens} setLinhas={l => setForm({ ...form, itens: l })} nova={{ produto_id: '', qtd_aceita: '' }}
          colunas={[{ campo: 'produto_id', rotulo: 'Produto', tipo: 'produto' }, { campo: 'lote_id', rotulo: 'Lote', tipo: 'lote' }, { campo: 'qtd_aceita', rotulo: 'Qtd aceita', tipo: 'numero' }, { campo: 'conta_contabil_id', rotulo: 'Conta (id)', tipo: 'numero' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0075 Lotes e rastreabilidade ------------------------------------------------------

export function Lotes() {
  const { pode } = useAuth()
  const cad = useCad()
  const [filtro, setFiltro] = useState({ q: '', status: '', vencendo_em_dias: '' })
  const { lista, carregar, erro, setErro } = useLista(`/estoque/lotes?${new URLSearchParams(Object.entries(filtro).filter(([, v]) => v))}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [aba, setAba] = useState('id')
  const [reverso, setReverso] = useState<any[] | null>(null)
  const [cliente, setCliente] = useState('')
  const abrir = (id: number) => api(`/estoque/lotes/${id}`).then(setSel)
  const salvar = () => tentar(() => api(form.id ? `/estoque/lotes/${form.id}` : '/estoque/lotes', { method: form.id ? 'PUT' : 'POST', body: { ...form, produto_id: n(form.produto_id), fornecedor_id: n(form.fornecedor_id), data_fabricacao: form.data_fabricacao || null, data_validade: form.data_validade || null } }), setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Lotes e rastreabilidade</h1>{pode('EST_LOTES', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ produto_id: '', numero: '', data_fabricacao: '', data_validade: '', fornecedor_id: '', nf_origem: '', documento_origem: '', controle_qualidade: false }) }}>Novo lote</button>}</div>
      <div className="filtros">
        <input placeholder="Lote…" value={filtro.q} onChange={e => setFiltro({ ...filtro, q: e.target.value })} />
        <label>Situação<select value={filtro.status} onChange={e => setFiltro({ ...filtro, status: e.target.value })}><option value="">Todas</option>{['LIBERADO', 'QUARENTENA', 'BLOQUEADO', 'REJEITADO'].map(s => <option key={s}>{s}</option>)}</select></label>
        <label>Vencendo em (dias)<input type="number" value={filtro.vencendo_em_dias} onChange={e => setFiltro({ ...filtro, vencendo_em_dias: e.target.value })} /></label>
        <label>Rastrear cliente<Sel itens={cad.parceiros} value={cliente} rotulo={p => p.nome} onChange={v => { setCliente(v); if (v) api(`/estoque/rastreabilidade?parceiro_id=${v}`).then(setReverso).catch(e => setErro(e.message)) }} /></label>
      </div>
      {erro && !form && <div className="erro">{erro}</div>}
      {reverso && <><h2>Rastreio para trás (lotes entregues ao cliente)</h2><div className="tabela"><table><thead><tr><th>Lote</th><th>Produto</th><th className="num">Qtd</th><th>Validade</th><th>Fornecedor</th><th>NF origem</th><th>Situação</th></tr></thead>
        <tbody>{reverso.map(r => <tr key={r.lote_id}><td>{r.lote}</td><td>{r.produto}</td><td className="num">{num(r.quantidade, 2)}</td><td>{dataBR(r.validade)}</td><td>{r.fornecedor}</td><td>{r.nf_origem}</td><td><Situacao s={r.status} /></td></tr>)}</tbody></table>
        {reverso.length === 0 && <div className="vazio">Nenhum lote entregue a este cliente.</div>}</div></>}
      <div className="tabela"><table><thead><tr><th>Lote</th><th>SKU</th><th>Fabricação</th><th>Validade</th><th>Fornecedor</th><th>NF origem</th><th className="num">Saldo</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(l => <tr key={l.id} className={`clicavel${sel?.id === l.id ? ' selecionada' : ''}${l.bloqueio ? ' alerta' : ''}`} onClick={() => abrir(l.id)}><td>{l.numero}</td><td>{l.produto}</td><td>{dataBR(l.data_fabricacao)}</td><td>{dataBR(l.data_validade)}</td><td>{l.fornecedor}</td><td>{l.nf_origem}</td><td className="num">{num(l.quantidade, 2)}</td><td><Situacao s={l.status} />{l.bloqueio && l.status === 'LIBERADO' && ' vencido'}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum lote.</div>}</div>
      {sel && <>
        <h2>Lote {sel.numero} · {sel.produto}{sel.motivo_bloqueio && ` · ${sel.motivo_bloqueio}`}</h2>
        <div className="botoes">
          {pode('EST_LOTES', 'alterar') && <button onClick={() => { setAba('id'); setForm({ ...sel, fornecedor_id: sel.fornecedor_id ?? '', data_fabricacao: sel.data_fabricacao ?? '', data_validade: sel.data_validade ?? '' }) }}>Alterar</button>}
          {pode('EST_LOTES', 'bloquear') && ['LIBERADO', 'BLOQUEADO'].includes(sel.status) && <button className={sel.status === 'LIBERADO' ? 'perigo' : ''} onClick={async () => { const m = sel.status === 'LIBERADO' ? await pedirMotivo('Motivo do bloqueio:') : 'Liberação'; if (m) tentar(() => api(`/estoque/lotes/${sel.id}/situacao`, { body: { status: sel.status === 'LIBERADO' ? 'BLOQUEADO' : 'LIBERADO', motivo: m } }), setErro, r => { setSel(r); carregar() }) }}>{sel.status === 'LIBERADO' ? 'Bloquear' : 'Liberar'}</button>}
        </div>
        <p className="muted">Origem: {sel.rastreio.origem.fornecedor ?? '—'} · NF {sel.rastreio.origem.nf_origem ?? '—'} · {sel.rastreio.origem.documento_origem ?? ''}{sel.rastreio.series.length > 0 && ` · séries: ${sel.rastreio.series.join(', ')}`}</p>
        <h2>Localização atual</h2>
        <div className="tabela"><table><thead><tr><th>Local</th><th>Endereço</th><th className="num">Quantidade</th></tr></thead><tbody>{sel.localizacao_atual.map((x: any, i: number) => <tr key={i}><td>{x.local}</td><td>{x.endereco}</td><td className="num">{num(x.quantidade, 2)}</td></tr>)}</tbody></table></div>
        <h2>Destinos (rastreio para frente)</h2>
        <div className="tabela"><table><thead><tr><th>Documento</th><th>Cliente/destino</th><th className="num">Quantidade</th></tr></thead><tbody>{sel.rastreio.destinos.map((d: any, i: number) => <tr key={i}><td>{d.documento ?? `${d.documento_tipo} ${d.documento_id ?? ''}`}</td><td>{d.parceiro}</td><td className="num">{num(d.quantidade, 2)}</td></tr>)}</tbody></table>
          {sel.rastreio.destinos.length === 0 && <div className="vazio">Sem saídas.</div>}</div>
        <h2>Movimentos do lote</h2>
        <div className="tabela"><table><thead><tr><th>Data</th><th>Origem / destino</th><th>Endereço</th><th className="num">Quantidade</th><th>Documento</th></tr></thead>
          <tbody>{sel.rastreio.movimentos.map((m: any) => <tr key={m.id} style={m.estornado ? { opacity: 0.6 } : undefined}><td>{dataBR(m.data)}</td><td>{m.sentido === 'E' ? 'Entrada' : 'Saída'}{m.parceiro ? ` · ${m.parceiro}` : ''}</td><td>{m.endereco}</td><td className="num">{num(m.quantidade, 2)}</td><td>{m.documento}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal titulo={form.id ? `Lote ${form.numero}` : 'Novo lote'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['proc', 'Processo e aprovação']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' ? <div className="form">
          <label className="span2">SKU<Sel itens={cad.produtos} value={form.produto_id} rotulo={cad.rotProduto} onChange={v => setForm({ ...form, produto_id: v })} /></label>
          <label className="span2">Lote<input value={form.numero} onChange={e => setForm({ ...form, numero: e.target.value })} /></label>
          <label>Fabricação<input type="date" value={form.data_fabricacao} onChange={e => setForm({ ...form, data_fabricacao: e.target.value })} /></label>
          <label>Validade<input type="date" value={form.data_validade} onChange={e => setForm({ ...form, data_validade: e.target.value })} /></label>
          <label className="span2">Fornecedor origem<Sel itens={cad.parceiros} value={form.fornecedor_id} rotulo={p => p.nome} onChange={v => setForm({ ...form, fornecedor_id: v })} /></label>
          <label>NF origem<input value={form.nf_origem ?? ''} onChange={e => setForm({ ...form, nf_origem: e.target.value })} /></label>
          <label className="span3">Documento origem<input value={form.documento_origem ?? ''} onChange={e => setForm({ ...form, documento_origem: e.target.value })} /></label>
          <label className="check span4"><input type="checkbox" checked={form.controle_qualidade} onChange={e => setForm({ ...form, controle_qualidade: e.target.checked })} /> Controle de qualidade</label>
        </div> : <p className="muted">Bloqueio e liberação são ações do lote; quarentena e rejeição são decididas na inspeção de qualidade.</p>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0076 Números de série -----------------------------------------------------------------

export function NumerosSerie() {
  const { pode } = useAuth()
  const cad = useCad()
  const [filtro, setFiltro] = useState({ q: '', situacao: '' })
  const { lista, carregar, erro, setErro } = useLista(`/estoque/series?${new URLSearchParams(Object.entries(filtro).filter(([, v]) => v))}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [aba, setAba] = useState('id')
  const abrir = (id: number) => api(`/estoque/series/${id}`).then(setSel)
  const salvar = () => tentar(() => api(form.id ? `/estoque/series/${form.id}` : '/estoque/series', { method: form.id ? 'PUT' : 'POST', body: { ...form, produto_id: n(form.produto_id), fornecedor_id: n(form.fornecedor_id), lote_id: n(form.lote_id), local_id: n(form.local_id), garantia_inicio: form.garantia_inicio || null, garantia_fim: form.garantia_fim || null } }), setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Números de série</h1>{pode('EST_SERIES', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ produto_id: '', numero: '', fornecedor_id: '', nf_compra: '', garantia_inicio: '', garantia_fim: '', local_id: '' }) }}>Nova série</button>}</div>
      <div className="filtros"><input placeholder="Número…" value={filtro.q} onChange={e => setFiltro({ ...filtro, q: e.target.value })} />
        <label>Situação<select value={filtro.situacao} onChange={e => setFiltro({ ...filtro, situacao: e.target.value })}><option value="">Todas</option>{['EM_ESTOQUE', 'EXPEDIDO', 'CONSUMIDO', 'DEVOLVIDO', 'BLOQUEADO', 'BAIXADO'].map(s => <option key={s}>{s}</option>)}</select></label></div>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Número</th><th>SKU</th><th>Lote</th><th>Fornecedor</th><th>NF compra</th><th>Cliente destino</th><th>Garantia</th><th>Local</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(s => <tr key={s.id} className={`clicavel${sel?.id === s.id ? ' selecionada' : ''}`} onClick={() => abrir(s.id)}><td>{s.numero}</td><td>{s.produto}</td><td>{s.lote}</td><td>{s.fornecedor}</td><td>{s.nf_compra}</td><td>{s.cliente}</td><td>{s.garantia_fim ? `${dataBR(s.garantia_inicio)} a ${dataBR(s.garantia_fim)}${s.em_garantia ? '' : ' (vencida)'}` : ''}</td><td>{s.local}</td><td><Situacao s={s.situacao} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma série.</div>}</div>
      {sel && <>
        <h2>Série {sel.numero} · {sel.produto}</h2>
        <div className="botoes">
          {pode('EST_SERIES', 'alterar') && <button onClick={() => { setAba('id'); setForm({ ...sel, fornecedor_id: sel.fornecedor_id ?? '', lote_id: sel.lote_id ?? '', local_id: sel.local_id ?? '', garantia_inicio: sel.garantia_inicio ?? '', garantia_fim: sel.garantia_fim ?? '' }) }}>Alterar</button>}
          {pode('EST_SERIES', 'bloquear') && <select value="" onChange={async e => { const s = e.target.value; const m = s && (await pedirMotivo(`Motivo (${s}):`)); if (m) tentar(() => api(`/estoque/series/${sel.id}/situacao`, { body: { situacao: s, motivo: m } }), setErro, r => { setSel(r); carregar() }) }}>
            <option value="">Mudar situação…</option>{['EM_ESTOQUE', 'BLOQUEADO', 'BAIXADO', 'DEVOLVIDO'].map(s => <option key={s}>{s}</option>)}</select>}
        </div>
        <div className="tabela"><table><thead><tr><th>Evento</th><th>Documento</th><th>Data</th><th>Local</th></tr></thead>
          <tbody>{sel.eventos.map((e: any) => <tr key={e.id}><td>{e.evento}</td><td>{e.documento}</td><td>{dataBR(e.data)}</td><td>{e.local}</td></tr>)}</tbody></table></div>
      </>}
      {form && <Modal titulo={form.id ? `Série ${form.numero}` : 'Nova série'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['proc', 'Processo e aprovação']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' ? <div className="form">
          <label className="span2">SKU<Sel itens={cad.produtos} value={form.produto_id} rotulo={cad.rotProduto} onChange={v => setForm({ ...form, produto_id: v })} /></label>
          <label className="span2">Número de série<input value={form.numero} onChange={e => setForm({ ...form, numero: e.target.value })} /></label>
          <label className="span2">Fornecedor<Sel itens={cad.parceiros} value={form.fornecedor_id} rotulo={p => p.nome} onChange={v => setForm({ ...form, fornecedor_id: v })} /></label>
          <label>NF compra<input value={form.nf_compra ?? ''} onChange={e => setForm({ ...form, nf_compra: e.target.value })} /></label>
          <label>Lote vinculado (id)<input type="number" value={form.lote_id ?? ''} onChange={e => setForm({ ...form, lote_id: e.target.value })} /></label>
          <label>Garantia início<input type="date" value={form.garantia_inicio} onChange={e => setForm({ ...form, garantia_inicio: e.target.value })} /></label>
          <label>Garantia fim<input type="date" value={form.garantia_fim} onChange={e => setForm({ ...form, garantia_fim: e.target.value })} /></label>
          <label className="span2">Local<Sel itens={cad.locais} value={form.local_id} rotulo={cad.rotLocal} onChange={v => setForm({ ...form, local_id: v })} /></label>
        </div> : <p className="muted">A situação muda pelas ações (bloquear, baixar, devolver) e pelos documentos (entrada, expedição), sempre com evento na trilha da série.</p>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0077 Qualidade de recebimento ---------------------------------------------------------

export function QualidadeRecebimento() {
  const { pode } = useAuth()
  const [status, setStatus] = useState('PENDENTE,EM_ANALISE')
  const { lista, carregar, erro, setErro } = useLista(`/estoque/inspecoes${status ? `?status=${status}` : ''}`)
  const [planos, setPlanos] = useState<any[]>([])
  const [lotes, setLotes] = useState<any[]>([])
  const [sel, setSel] = useState<any>(null)
  const [medidas, setMedidas] = useState<Record<string, string>>({})
  const [form, setForm] = useState<any>(null)
  const carregarPlanos = () => api('/estoque/planos-inspecao').then(setPlanos).catch(() => undefined)
  useEffect(() => { carregarPlanos(); api('/estoque/lotes?status=LIBERADO').then(setLotes).catch(() => undefined) }, [])
  const abrir = (id: number) => api(`/estoque/inspecoes/${id}`).then(i => { setSel(i); setMedidas(Object.fromEntries(i.ensaios.map((e: any) => [e.criterio, e.valor_medido ?? '']))) })
  const acao = (caminho: string, body: any) => tentar(() => api(`/estoque/inspecoes/${sel.id}/${caminho}`, { body }), setErro, r => { setSel(r); carregar() })
  const decidir = async (decisao: string) => { const j = decisao === 'LIBERAR' ? null : await pedirTexto('Justificativa (mín. 10 caracteres):'); if (decisao === 'LIBERAR' || j) acao('decidir', { decisao, justificativa: j }) }
  return (
    <>
      <div className="topo"><h1>Qualidade de recebimento</h1>
        {pode('EST_QUALIDADE', 'incluir') && <><button onClick={() => { setForm({ plano: true, codigo: '', descricao: '', amostra_percentual: 10, ativo: true, criterios: [{ criterio: '', unidade: '', minimo: '', maximo: '' }] }) }}>Novo plano</button>
          <button className="primario" onClick={() => setForm({ lote_id: '', plano_id: '', amostra: '' })}>Inspecionar lote</button></>}</div>
      <div className="filtros"><label>Situação<select value={status} onChange={e => setStatus(e.target.value)}><option value="PENDENTE,EM_ANALISE">Em aberto</option><option value="">Todas</option>{['LIBERADA', 'LIBERADA_COM_DESVIO', 'REJEITADA'].map(s => <option key={s}>{s}</option>)}</select></label></div>
      <p className="muted">Lote em inspeção fica em quarentena (fora do disponível). Liberar exige ensaios aprovados; liberar com desvio exige justificativa; rejeitar mantém o lote bloqueado para devolução.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Plano inspeção</th><th>Recebimento</th><th>Lote</th><th>Produto</th><th className="num">Amostra</th><th>Resultado</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(i => <tr key={i.id} className={`clicavel${sel?.id === i.id ? ' selecionada' : ''}`} onClick={() => abrir(i.id)}><td>{i.numero}</td><td>{i.plano}</td><td>{i.recebimento_ref}</td><td>{i.lote} <Situacao s={i.lote_status} /></td><td>{i.produto}</td><td className="num">{num(i.amostra, 2)}</td><td>{i.resultado_medicao}</td><td><Situacao s={i.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma inspeção.</div>}</div>
      {sel && <>
        <h2>Inspeção {sel.numero} · lote {sel.lote}{sel.nao_conformidade && ` · ${sel.nao_conformidade}`}</h2>
        <div className="tabela"><table><thead><tr><th>Critério</th><th>Tolerância</th><th>Valor medido</th><th>Resultado</th></tr></thead>
          <tbody>{(sel.ensaios.length ? sel.ensaios : [{ id: 0, criterio: '' }]).map((e: any) => <tr key={e.id}><td>{e.criterio || <input placeholder="critério" onBlur={ev => ev.target.value && setMedidas({ ...medidas, [ev.target.value.toUpperCase()]: '' })} />}</td>
            <td>{e.minimo ?? '—'} a {e.maximo ?? '—'}</td><td>{['PENDENTE', 'EM_ANALISE'].includes(sel.status) && e.criterio ? <input type="number" step="any" value={medidas[e.criterio] ?? ''} onChange={ev => setMedidas({ ...medidas, [e.criterio]: ev.target.value })} /> : e.valor_medido}</td><td><Situacao s={e.resultado} /></td></tr>)}</tbody></table></div>
        {['PENDENTE', 'EM_ANALISE'].includes(sel.status) && <div className="botoes">
          {pode('EST_QUALIDADE', 'inspecionar') && <button onClick={() => acao('resultado', { ensaios: Object.entries(medidas).filter(([, v]) => v !== '').map(([criterio, v]) => ({ criterio, valor_medido: Number(v) })) })}>Registrar resultado</button>}
          {sel.status === 'EM_ANALISE' && pode('EST_QUALIDADE', 'decidir') && <><button className="primario" onClick={() => decidir('LIBERAR')}>Liberar</button><button onClick={() => decidir('LIBERAR_COM_DESVIO')}>Liberar com desvio</button><button className="perigo" onClick={() => decidir('REJEITAR')}>Rejeitar</button></>}
        </div>}
        <Eventos eventos={sel.eventos} />
      </>}
      <h2>Planos de inspeção</h2>
      <div className="tabela"><table><thead><tr><th>Código</th><th>Descrição</th><th className="num">Amostra %</th><th>Critérios</th></tr></thead>
        <tbody>{planos.map(p => <tr key={p.id} className="clicavel" onClick={() => pode('EST_QUALIDADE', 'alterar') && setForm({ ...p, plano: true })}><td>{p.codigo}</td><td>{p.descricao}</td><td className="num">{num(p.amostra_percentual, 1)}</td><td>{p.criterios.map((c: any) => `${c.criterio} (${c.minimo ?? '—'} a ${c.maximo ?? '—'} ${c.unidade ?? ''})`).join('; ')}</td></tr>)}</tbody></table></div>
      {form?.plano && <Modal largo titulo={form.id ? `Plano ${form.codigo}` : 'Novo plano de inspeção'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form"><label>Código<input value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label><label className="span2">Descrição<input value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
          <label>Amostra (%)<input type="number" value={form.amostra_percentual} onChange={e => setForm({ ...form, amostra_percentual: e.target.value })} /></label></div>
        <Grade cad={useCadVazio} linhas={form.criterios} setLinhas={l => setForm({ ...form, criterios: l })} nova={{ criterio: '', unidade: '', minimo: '', maximo: '' }}
          colunas={[{ campo: 'criterio', rotulo: 'Critério' }, { campo: 'unidade', rotulo: 'Unidade' }, { campo: 'minimo', rotulo: 'Mínimo', tipo: 'numero' }, { campo: 'maximo', rotulo: 'Máximo', tipo: 'numero' }]} />
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api(form.id ? `/estoque/planos-inspecao/${form.id}` : '/estoque/planos-inspecao', { method: form.id ? 'PUT' : 'POST', body: { codigo: form.codigo, descricao: form.descricao, amostra_percentual: Number(form.amostra_percentual), ativo: form.ativo ?? true,
          criterios: form.criterios.map((c: any) => ({ criterio: c.criterio, unidade: c.unidade || null, minimo: n(c.minimo), maximo: n(c.maximo) })) } }), setErro, () => { setForm(null); carregarPlanos() })}>Salvar</button></div>
      </Modal>}
      {form && !form.plano && <Modal estreito titulo="Inspecionar lote (quarentena)" onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form"><label className="span4">Lote<Sel itens={lotes} value={form.lote_id} rotulo={l => `${l.numero} · ${l.produto}`} onChange={v => setForm({ ...form, lote_id: v })} /></label>
          <label className="span4">Plano de inspeção<Sel itens={planos} value={form.plano_id} rotulo={p => `${p.codigo} - ${p.descricao}`} onChange={v => setForm({ ...form, plano_id: v })} /></label>
          <label className="span4">Amostra<input type="number" step="any" placeholder="pelo plano" value={form.amostra} onChange={e => setForm({ ...form, amostra: e.target.value })} /></label></div>
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api('/estoque/inspecoes', { body: { lote_id: n(form.lote_id), plano_id: n(form.plano_id), amostra: n(form.amostra) } }), setErro, r => { setForm(null); setSel(r); carregar() })}>Colocar em quarentena</button></div>
      </Modal>}
    </>
  )
}

const useCadVazio = { produtos: [], locais: [], parceiros: [], usuarios: [], contas: [], rotProduto: () => '', rotLocal: () => '', rotConta: () => '', nomeUsuario: () => '' } as unknown as ReturnType<typeof useCad>

// ---- ERP-0078 Reposição e MRP --------------------------------------------------------------------

export function Reposicao() {
  const { pode } = useAuth()
  const cad = useCad()
  const { lista, carregar, erro, setErro } = useLista('/estoque/reposicao/parametros')
  const [sugestoes, setSugestoes] = useState<any[]>([])
  const [marcadas, setMarcadas] = useState<number[]>([])
  const [form, setForm] = useState<any>(null)
  const [aba, setAba] = useState('id')
  const carregarSug = () => api('/estoque/reposicao/sugestoes').then(setSugestoes).catch(() => undefined)
  useEffect(() => { carregarSug() }, [])
  const salvar = () => tentar(() => api(form.id ? `/estoque/reposicao/parametros/${form.id}` : '/estoque/reposicao/parametros', { method: form.id ? 'PUT' : 'POST', body: { produto_id: n(form.produto_id), local_id: n(form.local_id), estoque_minimo: Number(form.estoque_minimo), estoque_maximo: Number(form.estoque_maximo), estoque_seguranca: Number(form.estoque_seguranca || 0), ponto_pedido: n(form.ponto_pedido), lead_time_dias: Number(form.lead_time_dias || 0), ativo: form.ativo ?? true } }), setErro, () => { setForm(null); carregar() })
  return (
    <>
      <div className="topo"><h1>Reposição e MRP</h1>
        {pode('EST_REPOSICAO', 'incluir') && <button onClick={() => { setAba('id'); setForm({ produto_id: '', local_id: cad.locais[0]?.id ?? '', estoque_minimo: '', estoque_maximo: '', estoque_seguranca: '', ponto_pedido: '', lead_time_dias: 7, ativo: true }) }}>Nova política</button>}
        {pode('EST_REPOSICAO', 'calcular') && <button className="primario" onClick={() => tentar(() => api('/estoque/reposicao/calcular', { body: {} }), setErro, r => { setSugestoes(r); setMarcadas([]); carregar() })}>Calcular sugestões</button>}</div>
      <p className="muted">Ponto de pedido = informado ou segurança + consumo médio diário (90 dias) × lead time. Quando disponível + pedido pendente (OCs abertas e requisições de reposição) fica no ponto, sugere comprar até o máximo; as sugestões viram requisição de compra.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>SKU</th><th>Local</th><th className="num">Mínimo</th><th className="num">Máximo</th><th className="num">Segurança</th><th className="num">Ponto pedido</th><th className="num">Lead time</th><th className="num">Demanda prevista</th><th className="num">Disponível</th><th className="num">Pedido pendente</th><th className="num">Sugestão compra</th></tr></thead>
        <tbody>{lista.map(p => <tr key={p.id} className={`clicavel${p.sugestao_compra > 0 ? ' alerta' : ''}`} onClick={() => pode('EST_REPOSICAO', 'alterar') && setForm({ ...p, ponto_pedido: p.ponto_pedido ?? '' })}><td>{p.produto}</td><td>{p.local}</td><td className="num">{num(p.estoque_minimo, 2)}</td><td className="num">{num(p.estoque_maximo, 2)}</td><td className="num">{num(p.estoque_seguranca, 2)}</td>
          <td className="num">{num(p.ponto_efetivo, 2)}{p.ponto_pedido === null && '*'}</td><td className="num">{p.lead_time_dias} d</td><td className="num">{num(p.demanda_prevista, 2)}</td><td className="num">{num(p.disponivel, 2)}</td><td className="num">{num(p.pedido_pendente, 2)}</td><td className="num">{num(p.sugestao_compra, 2)}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma política.</div>}</div>
      <h2>Sugestões</h2>
      <div className="botoes">{pode('EST_REPOSICAO', 'requisitar') && <button className="primario" disabled={!marcadas.length} onClick={() => tentar(() => api('/estoque/reposicao/requisicao', { body: { sugestoes: marcadas } }), setErro, async r => { await avisar(`Requisição de compra ${r.numero} gerada (rascunho)`); setMarcadas([]); carregarSug(); carregar() })}>Gerar requisição de compra</button>}</div>
      <div className="tabela"><table><thead><tr><th /><th>Produto</th><th>Local</th><th>Data</th><th className="num">Disponível</th><th className="num">Pendente</th><th className="num">Necessidade</th><th className="num">Qtd sugerida</th><th>Situação</th><th /></tr></thead>
        <tbody>{sugestoes.map(s => <tr key={s.id}><td>{s.status === 'PENDENTE' && <input type="checkbox" checked={marcadas.includes(s.id)} onChange={e => setMarcadas(e.target.checked ? [...marcadas, s.id] : marcadas.filter(x => x !== s.id))} />}</td>
          <td>{s.produto}</td><td>{s.local}</td><td>{dataBR(s.data)}</td><td className="num">{num(s.disponivel, 2)}</td><td className="num">{num(s.pendente, 2)}</td><td className="num">{num(s.necessidade, 2)}</td><td className="num">{num(s.qtd_sugerida, 2)}</td><td><Situacao s={s.status} />{s.requisicao_id && ` · req. #${s.requisicao_id}`}</td>
          <td>{s.status === 'PENDENTE' && pode('EST_REPOSICAO', 'requisitar') && <button className="pequeno perigo" onClick={async () => { const m = await pedirMotivo('Motivo do descarte:'); if (m) tentar(() => api(`/estoque/reposicao/sugestoes/${s.id}/descartar`, { body: { motivo: m } }), setErro, carregarSug) }}>Descartar</button>}</td></tr>)}</tbody></table>
        {sugestoes.length === 0 && <div className="vazio">Sem sugestões.</div>}</div>
      {form && <Modal titulo={form.id ? 'Política de reposição' : 'Nova política de reposição'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['sug', 'Sugestões']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' ? <div className="form">
          <label className="span2">SKU<Sel itens={cad.produtos} value={form.produto_id} rotulo={cad.rotProduto} onChange={v => setForm({ ...form, produto_id: v })} /></label>
          <label className="span2">Local<Sel itens={cad.locais} value={form.local_id} rotulo={cad.rotLocal} onChange={v => setForm({ ...form, local_id: v })} /></label>
          {[['estoque_minimo', 'Estoque mínimo'], ['estoque_maximo', 'Estoque máximo'], ['estoque_seguranca', 'Estoque segurança'], ['ponto_pedido', 'Ponto pedido (vazio = calculado)'], ['lead_time_dias', 'Lead time (dias)']].map(([c, r]) =>
            <label key={c}>{r}<input type="number" step="any" value={form[c] ?? ''} onChange={e => setForm({ ...form, [c]: e.target.value })} /></label>)}
          <label className="check"><input type="checkbox" checked={form.ativo ?? true} onChange={e => setForm({ ...form, ativo: e.target.checked })} /> Ativa</label>
        </div> : <p className="muted">Demanda prevista, pedido pendente e sugestão de compra são calculados pelo servidor; use "Calcular sugestões".</p>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0079 Valorização de estoque ------------------------------------------------------------

export function Valorizacao() {
  const { pode } = useAuth()
  const cad = useCad()
  const [sel, setSel] = useState({ produto_id: '', local_id: '' })
  const [v, setV] = useState<any>(null)
  const { lista, carregar, erro, setErro } = useLista('/estoque/reavaliacoes')
  const [form, setForm] = useState<any>(null)
  const [aba, setAba] = useState('id')
  useEffect(() => { if (!sel.local_id && cad.locais[0]) setSel(s => ({ ...s, local_id: String(cad.locais[0].id) })) }, [cad.locais, sel.local_id])
  const consultar = useCallback(() => { if (sel.produto_id && sel.local_id) api(`/estoque/valorizacao?produto_id=${sel.produto_id}&local_id=${sel.local_id}`).then(setV).catch(e => setErro(e.message)) }, [sel, setErro])
  useEffect(consultar, [consultar])
  const decidir = async (r: any, aprovar: boolean) => { const p = aprovar ? null : await pedirMotivo('Motivo da rejeição:'); if (aprovar || p) tentar(() => api(`/estoque/reavaliacoes/${r.id}/decidir`, { body: { aprovar, parecer: p } }), setErro, () => { carregar(); consultar() }) }
  return (
    <>
      <div className="topo"><h1>Valorização de estoque</h1>{pode('EST_VALORIZACAO', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ produto_id: sel.produto_id, local_id: sel.local_id, custo_recalculado: '', conta_contrapartida_id: '', competencia: hoje(), motivo: '' }) }}>Reavaliar custo</button>}</div>
      <div className="filtros">
        <label>Item<Sel itens={cad.produtos} value={sel.produto_id} rotulo={cad.rotProduto} onChange={x => setSel({ ...sel, produto_id: x })} /></label>
        <label>Local<Sel itens={cad.locais} value={sel.local_id} rotulo={cad.rotLocal} onChange={x => setSel({ ...sel, local_id: x })} /></label>
      </div>
      {erro && !form && <div className="erro">{erro}</div>}
      {v && <>
        <div className="cards">{v.metodos.map((m: any) => <div key={m.metodo} className={`card kpi${m.oficial ? ' fechado' : ''}`}><div className="rotulo">{m.metodo.replace(/_/g, ' ')}{m.oficial ? ' (oficial)' : ''}</div><div className="valor">{brl(m.valor)}</div></div>)}
          <div className="card kpi"><div className="rotulo">Custo médio · saldo</div><div className="valor">{num(v.custo_medio, 4)} · {num(v.quantidade, 2)}</div></div></div>
        <h2>Camadas de custo (PEPS)</h2>
        <div className="tabela"><table><thead><tr><th>Documento</th><th>Data</th><th className="num">Qtd</th><th className="num">Custo unitário</th><th className="num">Saldo</th></tr></thead>
          <tbody>{v.camadas.map((c: any, i: number) => <tr key={i}><td>{c.documento}</td><td>{dataBR(c.data)}</td><td className="num">{num(c.qtd, 2)}</td><td className="num">{num(c.custo_unitario, 4)}</td><td className="num">{num(c.saldo, 2)}</td></tr>)}</tbody></table></div>
      </>}
      <h2>Reavaliações</h2>
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Item</th><th>Local</th><th>Método</th><th className="num">Custo anterior</th><th className="num">Custo recalculado</th><th className="num">Diferença</th><th>Competência</th><th>Motivo</th><th>Situação</th><th /></tr></thead>
        <tbody>{lista.map(r => <tr key={r.id}><td>{r.numero}</td><td>{r.produto}</td><td>{r.local}</td><td>{r.metodo_custeio}</td><td className="num">{num(r.custo_medio_anterior, 4)}</td><td className="num">{num(r.custo_recalculado, 4)}</td><td className="num">{brl(r.valor_diferenca)}</td><td>{dataBR(r.competencia)}</td><td>{r.motivo}</td><td><Situacao s={r.status} /></td>
          <td>{r.status === 'EM_APROVACAO' && pode('EST_VALORIZACAO', 'aprovar') && <><button className="pequeno primario" onClick={async () => (await confirmar('Aplicar a reavaliação (custo e contábil)?')) && decidir(r, true)}>Aprovar</button> <button className="pequeno perigo" onClick={() => decidir(r, false)}>Rejeitar</button></>}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma reavaliação.</div>}</div>
      {form && <Modal titulo="Reavaliação de custo" onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['val', 'Valores e cálculos'], ['cont', 'Contábil e rateios']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' && <div className="form">
          <label className="span2">Item<Sel itens={cad.produtos} value={form.produto_id} rotulo={cad.rotProduto} onChange={x => setForm({ ...form, produto_id: x })} /></label>
          <label className="span2">Local<Sel itens={cad.locais} value={form.local_id} rotulo={cad.rotLocal} onChange={x => setForm({ ...form, local_id: x })} /></label>
          <label className="span2">Método de custeio<input value="MÉDIO PONDERADO MÓVEL" readOnly /></label>
          <label className="span4">Motivo (laudo, mercado, obsolescência) *<input value={form.motivo} onChange={e => setForm({ ...form, motivo: e.target.value })} /></label>
        </div>}
        {aba === 'val' && <div className="form"><label className="span2">Custo recalculado *<input type="number" step="any" value={form.custo_recalculado} onChange={e => setForm({ ...form, custo_recalculado: e.target.value })} /></label>
          <p className="span2 muted">Custo médio anterior: {v ? num(v.custo_medio, 4) : '—'}; diferença = saldo × (novo − anterior).</p></div>}
        {aba === 'cont' && <div className="form"><label className="span4">Conta contrapartida<Sel itens={cad.contas} value={form.conta_contrapartida_id} vazio="(parâmetro)" rotulo={cad.rotConta} onChange={x => setForm({ ...form, conta_contrapartida_id: x })} /></label>
          <label>Competência<input type="date" value={form.competencia} onChange={e => setForm({ ...form, competencia: e.target.value })} /></label></div>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api('/estoque/reavaliacoes', { body: { produto_id: n(form.produto_id), local_id: n(form.local_id), custo_recalculado: Number(form.custo_recalculado), conta_contrapartida_id: n(form.conta_contrapartida_id), competencia: form.competencia || null, motivo: form.motivo } }), setErro, () => { setForm(null); carregar() })}>Enviar para aprovação</button></div>
      </Modal>}
    </>
  )
}

// ---- Transferência entre filiais (caderno) ----------------------------------------------------

export function TransferenciasFiliais() {
  const { pode } = useAuth()
  const cad = useCad()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/estoque/transferencias${status ? `?status=${status}` : ''}`)
  const [filiais, setFiliais] = useState<any[]>([])
  const [locaisDestino, setLocaisDestino] = useState<any[]>([])
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  useEffect(() => { api('/filiais').then(setFiliais).catch(() => undefined) }, [])
  const [rotas, setRotas] = useState<any[]>([])  // claude-1 — fechamento: rotas da logística entre filiais
  useEffect(() => { api<any[]>('/logistica/rotas').then(setRotas).catch(() => undefined) }, [])
  useEffect(() => { if (form?.filial_destino_id) api('/estoque/locais', {}).then(() => undefined).catch(() => undefined) }, [form?.filial_destino_id])
  const abrir = (id: number) => api(`/estoque/transferencias/${id}`).then(setSel)
  const acao = (caminho: string, body?: any) => tentar(() => api(`/estoque/transferencias/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/estoque/transferencias/${form.id}` : '/estoque/transferencias', { method: form.id ? 'PUT' : 'POST', body: { local_origem_id: n(form.local_origem_id), filial_destino_id: n(form.filial_destino_id), local_destino_id: n(form.local_destino_id), transportadora_id: n(form.transportadora_id), rota_id: n(form.rota_id), motivo: form.motivo || null,
    itens: form.itens.map((i: any) => ({ produto_id: n(i.produto_id), quantidade: Number(i.quantidade), lote_id: n(i.lote_id) })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Transferência entre filiais</h1>{pode('EST_TRANSFERENCIAS', 'incluir') && <button className="primario" onClick={() => setForm({ local_origem_id: cad.locais[0]?.id ?? '', filial_destino_id: '', local_destino_id: '', transportadora_id: '', motivo: '', itens: [{ produto_id: '', quantidade: '' }] })}>Nova transferência</button>}</div>
      <div className="filtros"><label>Situação<select value={status} onChange={e => setStatus(e.target.value)}><option value="">Todas</option>{['SOLICITADA', 'AUTORIZADA', 'EM_TRANSITO', 'RECEBIDA', 'RECEBIDA_COM_DIVERGENCIA', 'CANCELADA'].map(s => <option key={s}>{s}</option>)}</select></label></div>
      <p className="muted">Solicitação → autorização por outro usuário → expedição (baixa na origem, valor em trânsito no contábil) → conferência cega no destino → recebimento (entrada pela quantidade conferida; a falta vai para perdas).</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Origem</th><th>Destino</th><th>Envio</th><th>Recebimento</th><th className="num">Em trânsito</th><th className="num">Divergência</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(t => <tr key={t.id} className={`clicavel${sel?.id === t.id ? ' selecionada' : ''}`} onClick={() => abrir(t.id)}><td>{t.numero}</td><td>{t.local_origem}</td><td>{t.local_destino}</td><td>{dataBR(t.data_envio)}</td><td>{dataBR(t.data_recebimento)}</td><td className="num">{brl(t.valor_transito)}</td><td className="num">{brl(t.valor_divergencia)}</td><td><Situacao s={t.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma transferência.</div>}</div>
      {sel && <>
        <h2>Transferência {sel.numero}{sel.conferencia && ` · conferência ${sel.conferencia.numero} (${sel.conferencia.status})`}</h2>
        <div className="botoes">
          {sel.status === 'SOLICITADA' && pode('EST_TRANSFERENCIAS', 'alterar') && <button onClick={() => setForm({ ...sel, transportadora_id: sel.transportadora_id ?? '', itens: sel.itens.map((i: any) => ({ produto_id: i.produto_id, quantidade: i.quantidade, lote_id: i.lote_id ?? '' })) })}>Alterar</button>}
          {sel.status === 'SOLICITADA' && pode('EST_TRANSFERENCIAS', 'autorizar') && <button className="primario" onClick={() => acao('autorizar')}>Autorizar</button>}
          {sel.status === 'AUTORIZADA' && pode('EST_TRANSFERENCIAS', 'expedir') && <button className="primario" onClick={async () => (await confirmar('Expedir (baixa na origem)?')) && acao('expedir')}>Expedir</button>}
          {sel.status === 'EM_TRANSITO' && pode('EST_TRANSFERENCIAS', 'receber') && <button className="primario" onClick={() => acao('receber')}>Receber no destino</button>}
          {['SOLICITADA', 'AUTORIZADA'].includes(sel.status) && pode('EST_TRANSFERENCIAS', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <div className="tabela"><table><thead><tr><th>SKU</th><th>Lote</th><th className="num">Enviada</th><th className="num">Recebida</th><th className="num">Custo</th></tr></thead>
          <tbody>{sel.itens.map((i: any) => <tr key={i.id}><td>{i.produto}</td><td>{i.lote}</td><td className="num">{num(i.quantidade, 2)}</td><td className="num">{i.quantidade_recebida === null ? '' : num(i.quantidade_recebida, 2)}</td><td className="num">{num(i.custo_unitario, 4)}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Transferência ${form.numero}` : 'Nova transferência'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span2">Local de origem<Sel itens={cad.locais} value={form.local_origem_id} rotulo={cad.rotLocal} onChange={v => setForm({ ...form, local_origem_id: v })} /></label>
          <label className="span2">Filial de destino<Sel itens={filiais} value={form.filial_destino_id} rotulo={f => `${f.codigo} - ${f.nome_fantasia ?? f.razao_social}`} onChange={v => { setForm({ ...form, filial_destino_id: v, local_destino_id: '' }); api('/estoque/locais').then(() => undefined); setLocaisDestino([]) }} /></label>
          <label className="span2">Local de destino (id)<input type="number" value={form.local_destino_id} onChange={e => setForm({ ...form, local_destino_id: e.target.value })} list="locais-destino" /><datalist id="locais-destino">{locaisDestino.map(l => <option key={l.id} value={l.id}>{l.descricao}</option>)}</datalist></label>
          <label className="span2">Transportadora<Sel itens={cad.parceiros} value={form.transportadora_id} rotulo={p => p.nome} onChange={v => setForm({ ...form, transportadora_id: v })} /></label>
          <label className="span2">Rota<Sel itens={rotas.filter(r => r.ativa && r.filial_destino_id === Number(form.filial_destino_id))} value={form.rota_id ?? ''} rotulo={r => `${r.codigo} · ${r.prazo_dias} dia(s) · ${r.transportadora}`} onChange={v => setForm({ ...form, rota_id: v })} /></label>
          <label className="span4">Motivo<input value={form.motivo ?? ''} onChange={e => setForm({ ...form, motivo: e.target.value })} /></label>
        </div>
        <Grade cad={cad} linhas={form.itens} setLinhas={l => setForm({ ...form, itens: l })} nova={{ produto_id: '', quantidade: '' }} colunas={[{ campo: 'produto_id', rotulo: 'SKU', tipo: 'produto' }, { campo: 'quantidade', rotulo: 'Quantidade', tipo: 'numero' }]} />
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Solicitar</button></div>
      </Modal>}
    </>
  )
}

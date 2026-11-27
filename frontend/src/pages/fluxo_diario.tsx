// claude-2 — Fluxo de caixa diário: a mesa do diretor financeiro sobre o financeiro do ERP (substitui a planilha diária).
// Grade categorias (naturezas) × empresas; cada número é título, pagamento a lançar ou transferência de verdade.
import { useCallback, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api, brl, dataBR, hoje } from '../api'
import Modal from '../components/Modal'

const F = '/financeiro/fluxo-diario'
const SITUACAO: Record<string, [string, string]> = {  // rótulo e classe de .status
  PENDENTE: ['Em aberto', ''], AUTORIZADO: ['Autorizado', 'APROVADO'], PAGO: ['Pago', 'BAIXADO'],
  ADIADO: ['Adiado', 'ABERTO'], CANCELADO: ['Retirado', 'CANCELADO'],
}

type Item = { id: number; tipo: string; situacao: string; atrasado: boolean; coligada_id: number; filial_id: number
  natureza_id: number | null; titulo_id: number | null; parceiro: string | null; parceiro_id: number | null
  conta_bancaria_id: number | null; conta_destino_id: number | null; modalidade: string | null; descricao: string
  documento: string | null; vencimento: string | null; valor: number; observacao: string | null; adiado_para: string | null }

function Situacao({ i }: { i: Item }) {
  const [rotulo, cls] = SITUACAO[i.situacao] ?? [i.situacao, '']
  return <><span className={`status ${cls}`}>{rotulo}</span>{i.atrasado && <span className="status CANCELADO" style={{ marginLeft: 4 }}>Atrasado</span>}</>
}

export default function FluxoDiario() {
  const [busca, setBusca] = useSearchParams()
  const data = busca.get('data') || hoje()
  const [aba, setAba] = useState<'dia' | 'historico'>('dia')
  const [v, setV] = useState<any>(null)
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const [celula, setCelula] = useState<{ coligada: number; natureza: number | null } | null>(null)
  const [janela, setJanela] = useState<null | 'avulso' | 'transferencia' | 'copiar' | 'fechar'>(null)
  const [msgs, setMsgs] = useState<any[]>([])
  const [texto, setTexto] = useState('')

  const carregar = useCallback(async () => {
    try {
      setV(await api(`${F}/dias/${data}`)); setErro('')
      setMsgs(await api(`${F}/dias/${data}/mensagens`))
    } catch (e: any) { setErro(e.message) }
  }, [data])
  useEffect(() => { carregar() }, [carregar])

  const exec = async (f: () => Promise<unknown>, msg?: string) => {
    setErro(''); setOk('')
    try { await f(); if (msg) setOk(msg); await carregar(); return true } catch (e: any) { setErro(e.message); return false }
  }
  const aprova = (coligada: number) => !!v?.empresas.find((e: any) => e.id === coligada)?.acoes.includes('aprovar')
  const aprovaTudo = !!v?.empresas.length && v.empresas.every((e: any) => e.acoes.includes('aprovar'))
  const inclui = !!v?.empresas.some((e: any) => e.acoes.includes('incluir') || e.acoes.includes('aprovar'))
  const aberto = v?.existe && v?.estado === 'ABERTO'
  const itens: Item[] = v?.itens ?? []
  const contaNome = (id: number | null) => v?.contas.find((c: any) => c.id === id)?.descricao ?? '—'
  const empresaNome = (id: number) => v?.empresas.find((e: any) => e.id === id)?.nome ?? id

  // grade: só categorias que têm item no dia (as demais ficam fora para a grade caber)
  const pagaveis = itens.filter(i => i.tipo !== 'TRANSFERENCIA')
  const linhas = useMemo(() => {
    const usadas = new Set(pagaveis.map(i => i.natureza_id))
    const cats = (v?.categorias ?? []).filter((c: any) => usadas.has(c.id))
    return usadas.has(null) ? [...cats, { id: null, codigo: '', descricao: 'Sem categoria' }] : cats
  }, [v])  // eslint-disable-line react-hooks/exhaustive-deps
  const soma = (f: (i: Item) => boolean) => pagaveis.filter(f).reduce((s, i) => s + i.valor, 0)
  const vivos = (i: Item) => i.situacao === 'PENDENTE' || i.situacao === 'AUTORIZADO'

  const enviar = async (e: React.FormEvent) => {
    e.preventDefault()
    if (await exec(() => api(`${F}/dias/${data}/mensagens`, { body: { texto } }))) setTexto('')
  }

  return <>
    <div className="topo">
      <div><h1>Fluxo de caixa diário</h1>
        <p className="muted" style={{ margin: '4px 0 0' }}>A decisão do dia vira baixa, lançamento ou transferência no financeiro; o fechamento guarda o histórico.</p></div>
      <div className="botoes" style={{ marginTop: 0 }}>
        <label className="campo" style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>Dia
          <input type="date" value={data} onChange={e => setBusca({ data: e.target.value })} /></label>
        {inclui && (!v?.existe || aberto) && <button onClick={() => exec(() => api(`${F}/dias/${data}/abrir`, { method: 'POST' }),
          v?.existe ? 'Títulos do dia atualizados.' : 'Dia montado com os títulos a pagar.')}>{v?.existe ? 'Atualizar títulos' : 'Montar o dia'}</button>}
        {aberto && inclui && <button onClick={() => setJanela('avulso')}>+ Pagamento não lançado</button>}
        {aberto && aprovaTudo && <button onClick={() => setJanela('transferencia')}>Transferência</button>}
        {aberto && inclui && <button onClick={() => setJanela('copiar')}>Copiar de outro dia</button>}
        {aberto && aprovaTudo && <button className="primario" onClick={() => setJanela('fechar')}>Fechar o dia</button>}
      </div>
    </div>
    <div className="abas" role="tablist">
      <button className={aba === 'dia' ? 'ativa' : ''} onClick={() => setAba('dia')}>Dia {dataBR(data)}</button>
      <button className={aba === 'historico' ? 'ativa' : ''} onClick={() => setAba('historico')}>Histórico</button>
    </div>
    {erro && <div className="erro">{erro}</div>}
    {ok && <div className="ok">{ok}</div>}

    {aba === 'historico' ? <Historico abrir={d => { setBusca({ data: d }); setAba('dia') }} /> : !v ? null : !v.existe ? (
      <div className="card vazio orientacao">O fluxo de {dataBR(data)} ainda não foi montado. {inclui ? 'Use “Montar o dia” para trazer os títulos a pagar que vencem até hoje.' : 'Peça à equipe do financeiro para montá-lo.'}</div>
    ) : <>
      {v.estado === 'FECHADO' && <div className="info">Dia fechado por {v.fechado_por} em {dataBR(v.fechado_em)}. {v.observacao}</div>}
      <div className="cards">
        <div className="card kpi"><div className="rotulo">A decidir</div><div className="valor">{brl(soma(i => i.situacao === 'PENDENTE'))}</div></div>
        <div className="card kpi"><div className="rotulo">Autorizado para hoje</div><div className="valor">{brl(soma(i => i.situacao === 'AUTORIZADO'))}</div></div>
        <div className="card kpi"><div className="rotulo">Pago no dia</div><div className="valor">{brl(soma(i => i.situacao === 'PAGO'))}</div></div>
        <div className={`card kpi${pagaveis.some(i => i.atrasado) ? ' alerta' : ''}`}><div className="rotulo">Atrasados</div>
          <div className="valor">{pagaveis.filter(i => i.atrasado).length}</div></div>
      </div>

      <div className="fluxo-layout">
        <div className="fluxo-principal">
          <div className="tabela"><table className="fluxo-grade">
            <thead><tr><th>Categoria</th>{v.empresas.map((e: any) => <th key={e.id} className="num">{e.nome}</th>)}<th className="num">Total</th></tr></thead>
            <tbody>{linhas.map((c: any) => <tr key={c.id ?? 'sem'}>
              <td>{c.codigo && <span className="muted">{c.codigo} </span>}{c.descricao}</td>
              {v.empresas.map((e: any) => {
                const daqui = pagaveis.filter(i => i.coligada_id === e.id && i.natureza_id === c.id && i.situacao !== 'CANCELADO')
                if (!daqui.length) return <td key={e.id} className="num muted">—</td>
                const pago = daqui.every(i => i.situacao === 'PAGO' || i.situacao === 'ADIADO')
                const atraso = daqui.some(i => i.atrasado && vivos(i))
                return <td key={e.id} className="num"><button className={`fluxo-celula${pago ? ' paga' : ''}${atraso ? ' atrasada' : ''}`}
                  onClick={() => setCelula({ coligada: e.id, natureza: c.id })} title="Ver pagamentos">
                  {brl(daqui.filter(i => i.situacao !== 'ADIADO').reduce((s, i) => s + i.valor, 0))}<small>{daqui.length} item(ns)</small></button></td>
              })}
              <td className="num"><strong>{brl(soma(i => i.natureza_id === c.id && i.situacao !== 'CANCELADO' && i.situacao !== 'ADIADO'))}</strong></td>
            </tr>)}</tbody>
          </table>{!linhas.length && <div className="vazio">Nenhum pagamento neste dia.</div>}</div>

          {itens.some(i => i.tipo === 'TRANSFERENCIA') && <>
            <h2>Transferências do dia</h2>
            <div className="tabela"><table>
              <thead><tr><th>De</th><th>Para</th><th>Modalidade</th><th>Descrição</th><th className="num">Valor</th></tr></thead>
              <tbody>{itens.filter(i => i.tipo === 'TRANSFERENCIA').map(i => <tr key={i.id}>
                <td>{contaNome(i.conta_bancaria_id)}</td><td>{contaNome(i.conta_destino_id)}</td>
                <td>{i.modalidade === 'EMPRESTIMO' ? 'Empréstimo entre coligadas' : i.modalidade === 'CAIXA' ? 'Movimentação de caixa' : 'Mesma empresa'}</td>
                <td>{i.descricao}</td><td className="num">{brl(i.valor)}</td></tr>)}</tbody>
            </table></div></>}

          <h2>Saldos das contas</h2>
          <div className="tabela"><table>
            <thead><tr><th>Conta</th><th>Empresa</th><th className="num">Abertura do dia</th><th className="num">Agora</th><th className="num">Movimento</th></tr></thead>
            <tbody>{v.contas.map((c: any) => <tr key={c.id}><td>{c.descricao}</td><td>{empresaNome(c.coligada_id)}</td>
              <td className="num">{brl(c.abertura)}</td><td className="num">{brl(c.atual)}</td>
              <td className={`num ${c.atual - c.abertura < 0 ? 'debito' : c.atual - c.abertura > 0 ? 'credito' : ''}`}>{brl(c.atual - c.abertura)}</td></tr>)}</tbody>
          </table>{!v.contas.length && <div className="vazio">Nenhuma conta ativa nas suas empresas.</div>}</div>
        </div>

        <aside className="card fluxo-conversa" aria-label="Conversa do dia">
          <h2 className="bloco-titulo">Conversa do dia</h2>
          <div className="fluxo-mensagens">{msgs.length ? msgs.map(m => <div key={m.id} className="fluxo-msg">
            <div className="chat-autor">{m.autor} · {m.criada_em?.slice(11, 16)}</div>{m.texto}</div>)
            : <p className="muted">Combine aqui com a equipe o que entra no fluxo. Use @email para avisar alguém.</p>}</div>
          <form onSubmit={enviar} className="fluxo-enviar">
            <textarea rows={2} placeholder="Mensagem para a equipe do financeiro…" value={texto} onChange={e => setTexto(e.target.value)} />
            <button className="primario" disabled={!texto.trim()}>Enviar</button>
          </form>
        </aside>
      </div>
    </>}

    {celula && v && <Celula v={v} itens={pagaveis.filter(i => i.coligada_id === celula.coligada && i.natureza_id === celula.natureza)}
      titulo={`${empresaNome(celula.coligada)} · ${v.categorias.find((c: any) => c.id === celula.natureza)?.descricao ?? 'Sem categoria'}`}
      aprova={aprova(celula.coligada)} aberto={aberto} exec={exec} onFechar={() => setCelula(null)} />}
    {janela === 'avulso' && <Avulso v={v} data={data} exec={exec} onFechar={() => setJanela(null)} />}
    {janela === 'transferencia' && <Transferencia v={v} data={data} exec={exec} onFechar={() => setJanela(null)} />}
    {janela === 'copiar' && <Copiar data={data} exec={exec} onFechar={() => setJanela(null)} />}
    {janela === 'fechar' && <Fechar data={data} itens={itens} exec={exec} onFechar={() => setJanela(null)} />}
  </>
}

function Celula({ v, itens, titulo, aprova, aberto, exec, onFechar }: { v: any; itens: Item[]; titulo: string; aprova: boolean
  aberto: boolean; exec: (f: () => Promise<unknown>, m?: string) => Promise<boolean>; onFechar: () => void }) {
  const [adiar, setAdiar] = useState<Item | null>(null)
  const contas = (coligada: number) => v.contas.filter((c: any) => c.coligada_id === coligada || aprova)
  return <Modal gaveta titulo={titulo} onFechar={onFechar} protegido={false}>
    {itens.map(i => <div key={i.id} className="card fluxo-item">
      <div className="fluxo-item-topo"><strong>{i.parceiro ?? i.descricao}</strong><span className="num">{brl(i.valor)}</span></div>
      <div className="muted">{i.tipo === 'AVULSO' ? 'Ainda não lançado' : `Título ${i.documento ?? ''}`} · vence {dataBR(i.vencimento)} · <Situacao i={i} /></div>
      {i.parceiro && <div className="muted">{i.descricao}</div>}
      {i.observacao && <div className="muted">{i.observacao}</div>}
      {aberto && (i.situacao === 'PENDENTE' || i.situacao === 'AUTORIZADO') && <>
        <label className="campo">Sai da conta
          <select value={i.conta_bancaria_id ?? ''} onChange={e => exec(() => api(`${F}/itens/${i.id}`, { method: 'PUT', body: { conta_bancaria_id: Number(e.target.value) || null } }))}>
            <option value="">Escolha…</option>
            {contas(i.coligada_id).map((c: any) => <option key={c.id} value={c.id}>{c.descricao}{c.coligada_id !== i.coligada_id ? ' (outra empresa: vira empréstimo)' : ''}</option>)}
          </select></label>
        {aprova && <div className="botoes">
          {i.situacao === 'PENDENTE' ? <button onClick={() => exec(() => api(`${F}/itens/${i.id}/autorizar`, { method: 'POST' }), 'Autorizado para hoje.')}>Autorizar</button>
            : <button onClick={() => exec(() => api(`${F}/itens/${i.id}/desautorizar`, { method: 'POST' }))}>Desfazer autorização</button>}
          <button onClick={() => setAdiar(i)}>Adiar</button>
          <button className="perigo" onClick={() => exec(() => api(`${F}/itens/${i.id}/cancelar`, { body: { motivo: 'Retirado pelo diretor financeiro' } }), 'Retirado do dia.')}>Retirar</button>
          <button className="primario" disabled={!i.conta_bancaria_id} title={i.conta_bancaria_id ? '' : 'Escolha a conta'}
            onClick={() => exec(() => api(`${F}/itens/${i.id}/pagar`, { method: 'POST' }), i.tipo === 'AVULSO' ? 'Lançado e pago.' : 'Pago: baixa registrada.')}>Pagar</button>
        </div>}
      </>}
    </div>)}
    {!itens.length && <div className="vazio">Nenhum pagamento nesta célula.</div>}
    {adiar && <Modal estreito titulo="Adiar pagamento" onFechar={() => setAdiar(null)}>
      <AdiarForm onSalvar={async (para, motivo) => { if (await exec(() => api(`${F}/itens/${adiar.id}/adiar`, { body: { para, motivo } }), 'Adiado.')) setAdiar(null) }} />
    </Modal>}
  </Modal>
}

function AdiarForm({ onSalvar }: { onSalvar: (para: string, motivo: string) => void }) {
  const [para, setPara] = useState(hoje(1))
  const [motivo, setMotivo] = useState('')
  return <form onSubmit={e => { e.preventDefault(); onSalvar(para, motivo) }}>
    <div className="form"><label className="span2">Para o dia<input type="date" required value={para} onChange={e => setPara(e.target.value)} /></label>
      <label className="span4">Motivo<input required minLength={3} value={motivo} onChange={e => setMotivo(e.target.value)} /></label></div>
    <div className="botoes"><button className="primario">Adiar</button></div>
  </form>
}

function Avulso({ v, data, exec, onFechar }: { v: any; data: string; exec: (f: () => Promise<unknown>, m?: string) => Promise<boolean>; onFechar: () => void }) {
  const [f, setF] = useState<any>({ filial_id: v.filiais[0]?.id ?? '', natureza_id: '', parceiro_id: '', conta_bancaria_id: '', descricao: '', documento: '', valor: '', observacao: '' })
  const [fornecedores, setFornecedores] = useState<any[]>([])
  useEffect(() => { api('/cadastros/parceiros?eh_fornecedor=true').then(setFornecedores).catch(() => setFornecedores([])) }, [])
  const coligada = v.filiais.find((x: any) => x.id === Number(f.filial_id))?.coligada_id
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault()
    const n = (x: any) => (x === '' ? null : Number(x))
    if (await exec(() => api(`${F}/dias/${data}/itens`, { body: { ...f, filial_id: Number(f.filial_id), natureza_id: n(f.natureza_id),
      parceiro_id: n(f.parceiro_id), conta_bancaria_id: n(f.conta_bancaria_id), valor: Number(f.valor), documento: f.documento || null,
      observacao: f.observacao || null } }), 'Pagamento incluído no dia.')) onFechar()
  }
  return <Modal titulo="Pagamento ainda não lançado" onFechar={onFechar}>
    <p className="muted">Ao ser pago pelo diretor financeiro, vira título a pagar e baixa no financeiro. Fornecedor e categoria são necessários para pagar.</p>
    <form onSubmit={salvar}><div className="form">
      <label className="span2">Empresa / filial<select required value={f.filial_id} onChange={e => setF({ ...f, filial_id: e.target.value, conta_bancaria_id: '' })}>
        {v.filiais.map((x: any) => <option key={x.id} value={x.id}>{v.empresas.find((e: any) => e.id === x.coligada_id)?.nome} · {x.codigo} {x.nome}</option>)}</select></label>
      <label className="span2">Categoria<select value={f.natureza_id} onChange={e => setF({ ...f, natureza_id: e.target.value })}><option value="">—</option>
        {v.categorias.map((c: any) => <option key={c.id} value={c.id}>{c.codigo} {c.descricao}</option>)}</select></label>
      <label className="span2">Fornecedor<select value={f.parceiro_id} onChange={e => setF({ ...f, parceiro_id: e.target.value })}><option value="">—</option>
        {fornecedores.map((p: any) => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
      <label className="span2">Sai da conta<select value={f.conta_bancaria_id} onChange={e => setF({ ...f, conta_bancaria_id: e.target.value })}><option value="">Definir depois</option>
        {v.contas.filter((c: any) => c.coligada_id === coligada).map((c: any) => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
      <label className="span2">Descrição<input required minLength={2} value={f.descricao} onChange={e => setF({ ...f, descricao: e.target.value })} /></label>
      <label>Documento<input value={f.documento} onChange={e => setF({ ...f, documento: e.target.value })} /></label>
      <label>Valor (R$)<input type="number" min="0.01" step="0.01" required value={f.valor} onChange={e => setF({ ...f, valor: e.target.value })} /></label>
      <label className="span4">Observação<input value={f.observacao} onChange={e => setF({ ...f, observacao: e.target.value })} /></label>
    </div><div className="botoes"><button type="button" onClick={onFechar}>Cancelar</button><button className="primario">Incluir no dia</button></div></form>
  </Modal>
}

function Transferencia({ v, data, exec, onFechar }: { v: any; data: string; exec: (f: () => Promise<unknown>, m?: string) => Promise<boolean>; onFechar: () => void }) {
  // claude-2: o tipo vem primeiro — entre contas da mesma empresa ou entre empresas do grupo (coligadas)
  const empresas = v.empresas.filter((e: any) => e.acoes.includes('aprovar'))
  const [f, setF] = useState<any>({ tipo: 'CONTAS', empresa_origem: empresas[0]?.id ?? '', empresa_destino: '',
    conta_origem_id: '', conta_destino_id: '', valor: '', modalidade: 'CAIXA', historico: '' })
  const entre = f.tipo === 'EMPRESAS'
  const destinoEmpresa = entre ? Number(f.empresa_destino) : Number(f.empresa_origem)
  const contasDe = (empresa: number) => v.contas.filter((c: any) => c.coligada_id === empresa)
  const origens = contasDe(Number(f.empresa_origem))
  const destinos = contasDe(destinoEmpresa).filter((c: any) => c.id !== Number(f.conta_origem_id))
  const nomeEmpresa = (id: number) => v.empresas.find((e: any) => e.id === id)?.nome
  const muda = (campos: any) => setF((x: any) => ({ ...x, ...campos }))
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault()
    if (await exec(() => api(`${F}/dias/${data}/transferencias`, { body: { conta_origem_id: Number(f.conta_origem_id),
      conta_destino_id: Number(f.conta_destino_id), valor: Number(f.valor), modalidade: entre ? f.modalidade : null,
      historico: f.historico || null } }), 'Transferência registrada.')) onFechar()
  }
  return <Modal titulo="Transferência" onFechar={onFechar}>
    <form onSubmit={salvar}>
      <fieldset className="preferencia"><legend>Tipo de transferência</legend>
        <div className="segmentado">
          <label className={!entre ? 'marcado' : ''}><input type="radio" name="tipo" checked={!entre}
            onChange={() => muda({ tipo: 'CONTAS', empresa_destino: '', conta_destino_id: '' })} />Entre contas da mesma empresa</label>
          <label className={entre ? 'marcado' : ''}><input type="radio" name="tipo" checked={entre}
            onChange={() => muda({ tipo: 'EMPRESAS', empresa_destino: empresas.find((e: any) => e.id !== Number(f.empresa_origem))?.id ?? '', conta_destino_id: '' })}
            disabled={empresas.length < 2} />Entre empresas do grupo (coligadas)</label>
        </div>
        {empresas.length < 2 && <small>Transferência entre empresas exige permissão de aprovação no fluxo diário em pelo menos duas empresas.</small>}
      </fieldset>
      <div className="form">
        <label className="span2">{entre ? 'Empresa de origem' : 'Empresa'}<select required value={f.empresa_origem}
          onChange={e => muda({ empresa_origem: e.target.value, conta_origem_id: '', ...(entre ? {} : { conta_destino_id: '' }) })}>
          {empresas.map((e: any) => <option key={e.id} value={e.id}>{e.nome}</option>)}</select></label>
        <label className="span2">Sai da conta<select required value={f.conta_origem_id} onChange={e => muda({ conta_origem_id: e.target.value })}>
          <option value="">Escolha…</option>{origens.map((c: any) => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select>
          {!origens.length && <small className="muted">{nomeEmpresa(Number(f.empresa_origem))} não tem conta ativa.</small>}</label>
        {entre && <label className="span2">Empresa de destino<select required value={f.empresa_destino}
          onChange={e => muda({ empresa_destino: e.target.value, conta_destino_id: '' })}><option value="">Escolha…</option>
          {empresas.filter((e: any) => e.id !== Number(f.empresa_origem)).map((e: any) => <option key={e.id} value={e.id}>{e.nome}</option>)}</select></label>}
        <label className="span2">Entra na conta<select required value={f.conta_destino_id} onChange={e => muda({ conta_destino_id: e.target.value })}>
          <option value="">Escolha…</option>{destinos.map((c: any) => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select>
          {destinoEmpresa > 0 && !destinos.length && <small className="muted">{nomeEmpresa(destinoEmpresa)} não tem outra conta ativa.</small>}</label>
        <label>Valor (R$)<input type="number" min="0.01" step="0.01" required value={f.valor} onChange={e => muda({ valor: e.target.value })} /></label>
        <label className="span3">Histórico<input value={f.historico} onChange={e => muda({ historico: e.target.value })} /></label>
        {entre && <fieldset className="preferencia span4"><legend>O que está sendo feito?</legend>
          <div className="segmentado">
            <label className={f.modalidade === 'CAIXA' ? 'marcado' : ''}><input type="radio" name="mod" checked={f.modalidade === 'CAIXA'} onChange={() => muda({ modalidade: 'CAIXA' })} />Movimentação de caixa</label>
            <label className={f.modalidade === 'EMPRESTIMO' ? 'marcado' : ''}><input type="radio" name="mod" checked={f.modalidade === 'EMPRESTIMO'} onChange={() => muda({ modalidade: 'EMPRESTIMO' })} />Empréstimo entre coligadas</label>
          </div>
          <small>{f.modalidade === 'CAIXA' ? 'Só move o dinheiro: cada empresa lança contra a conta de transferências entre coligadas, sem dívida entre elas.'
            : 'Além do dinheiro, nasce o a receber na empresa que empresta e o a pagar na que recebe (mútuo), eliminados na consolidação.'}</small>
        </fieldset>}
      </div>
      <div className="botoes"><button type="button" onClick={onFechar}>Cancelar</button><button className="primario">Transferir</button></div>
    </form>
  </Modal>
}

function Copiar({ data, exec, onFechar }: { data: string; exec: (f: () => Promise<unknown>, m?: string) => Promise<boolean>; onFechar: () => void }) {
  const [origem, setOrigem] = useState(() => { const d = new Date(data + 'T12:00'); d.setDate(d.getDate() - 1); return d.toISOString().slice(0, 10) })
  return <Modal estreito titulo="Copiar de outro dia" onFechar={onFechar}>
    <p className="muted">Traz os pagamentos não lançados daquele dia como sugestão. Os títulos já entram sozinhos.</p>
    <form onSubmit={async e => { e.preventDefault(); if (await exec(() => api(`${F}/dias/${data}/copiar`, { body: { origem } }), 'Pagamentos copiados.')) onFechar() }}>
      <div className="form"><label className="span2">Dia de origem<input type="date" required value={origem} onChange={e => setOrigem(e.target.value)} /></label></div>
      <div className="botoes"><button type="button" onClick={onFechar}>Cancelar</button><button className="primario">Copiar</button></div>
    </form>
  </Modal>
}

function Fechar({ data, itens, exec, onFechar }: { data: string; itens: Item[]; exec: (f: () => Promise<unknown>, m?: string) => Promise<boolean>; onFechar: () => void }) {
  const [obs, setObs] = useState('')
  const autorizados = itens.filter(i => i.situacao === 'AUTORIZADO').length
  const pagos = itens.filter(i => i.situacao === 'PAGO' && i.tipo !== 'TRANSFERENCIA')
  return <Modal estreito titulo={`Fechar o dia ${dataBR(data)}`} onFechar={onFechar}>
    {autorizados > 0 ? <div className="aviso">{autorizados} pagamento(s) autorizado(s) ainda sem baixa: pague ou adie antes de fechar.</div>
      : <p>{pagos.length} pagamento(s), {brl(pagos.reduce((s, i) => s + i.valor, 0))}. Depois de fechado, o dia vira histórico e não muda mais.</p>}
    <form onSubmit={async e => { e.preventDefault(); if (await exec(() => api(`${F}/dias/${data}/fechar`, { body: { observacao: obs || null } }), 'Dia fechado.')) onFechar() }}>
      <div className="form"><label className="span4">Observação do dia<textarea rows={3} value={obs} onChange={e => setObs(e.target.value)} /></label></div>
      <div className="botoes"><button type="button" onClick={onFechar}>Cancelar</button><button className="primario" disabled={autorizados > 0}>Fechar o dia</button></div>
    </form>
  </Modal>
}

function Historico({ abrir }: { abrir: (data: string) => void }) {
  const [dias, setDias] = useState<any[] | null>(null)
  useEffect(() => { api(`${F}/historico`).then(setDias).catch(() => setDias([])) }, [])
  return <div className="tabela"><table>
    <thead><tr><th>Dia</th><th>Situação</th><th className="num">Pagamentos</th><th className="num">Valor pago</th><th className="num">Transferências</th><th className="num">Em aberto</th></tr></thead>
    <tbody>{(dias ?? []).map(d => <tr key={d.data} className="clicavel" onClick={() => abrir(d.data)}>
      <td>{dataBR(d.data)}</td><td><span className={`status ${d.estado === 'FECHADO' ? 'BAIXADO' : 'ABERTO'}`}>{d.estado === 'FECHADO' ? 'Fechado' : 'Aberto'}</span></td>
      <td className="num">{d.pagamentos}</td><td className="num">{brl(d.valor_pago)}</td><td className="num">{d.transferencias}</td><td className="num">{d.pendentes}</td></tr>)}</tbody>
  </table>{dias && !dias.length && <div className="vazio">Nenhum dia registrado nos últimos 60 dias.</div>}</div>
}

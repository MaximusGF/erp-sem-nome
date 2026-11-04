import { useCallback, useEffect, useState } from 'react'
import { api, baixar, brl, hoje } from '../api'
import Modal from '../components/Modal'
import { pedirTexto } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'
import { useUfDaEmpresa } from '../empresa'

async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}
const SEV: Record<string, string> = { ALTA: 'CANCELADO', MEDIA: 'PARCIAL', BAIXA: '' }

// ---- Painel fiscal (ERP-0132) ----------------------------------------------------------

export function PainelFiscal() {
  const [ano, setAno] = useState(new Date().getFullYear())
  const [mes, setMes] = useState(new Date().getMonth() + 1)
  const [d, setD] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api(`/fiscal/painel?ano=${ano}&mes=${mes}`).then(setD).catch(e => setErro(e.message)) }, [ano, mes])
  return (
    <>
      <div className="topo"><h1>Painel fiscal</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros">
        <label className="campo">Mês<input type="number" min={1} max={12} value={mes} onChange={e => setMes(Number(e.target.value))} /></label>
        <label className="campo">Ano<input type="number" value={ano} onChange={e => setAno(Number(e.target.value))} /></label>
      </div>
      {d && <>
        <div className="cards">
          <div className="card kpi"><div className="rotulo">Faturamento</div><div className="valor">{brl(d.faturamento)}</div></div>
          <div className="card kpi"><div className="rotulo">Entradas</div><div className="valor">{brl(d.entradas)}</div></div>
          <div className="card kpi"><div className="rotulo">DIFAL + FCP</div><div className="valor">{brl(d.difal)}</div></div>
          <div className={`card kpi${d.pendencias_auditoria.ALTA ? ' alerta' : ''}`}><div className="rotulo">Pendências da auditoria</div>
            <div className="valor">{(d.pendencias_auditoria.ALTA ?? 0) + (d.pendencias_auditoria.MEDIA ?? 0)}</div></div>
        </div>
        <h2>Notas no período</h2>
        <div className="cards">{Object.entries(d.notas_por_situacao).map(([k, v]) => (
          <div key={k} className="card kpi"><div className="rotulo">{k}</div><div className="valor">{String(v)}</div></div>))}
          {Object.keys(d.notas_por_situacao).length === 0 && <div className="vazio">Nenhuma nota no período.</div>}</div>
        <h2>Apuração</h2>
        <div className="tabela"><table>
          <thead><tr><th>Imposto</th><th className="num">Débitos</th><th className="num">Créditos</th><th className="num">A recolher</th><th className="num">Saldo credor</th><th>Fechada</th></tr></thead>
          <tbody>{Object.entries(d.apuracao).map(([imp, a]: [string, any]) => (
            <tr key={imp}><td>{imp}</td><td className="num">{brl(a.debitos)}</td><td className="num">{brl(a.creditos)}</td>
              <td className="num"><strong>{brl(a.a_recolher)}</strong></td><td className="num">{brl(a.saldo_credor)}</td><td>{a.fechada ? 'sim' : 'não'}</td></tr>
          ))}</tbody>
        </table></div>
      </>}
    </>
  )
}

// ---- Simulador tributário (ERP-0144) -----------------------------------------------------

export function SimuladorTributario() {
  const [tipos, setTipos] = useState<any[]>([])
  const [produtos, setProdutos] = useState<any[]>([])
  const [parceiros, setParceiros] = useState<any[]>([])
  const [f, setF] = useState<any>({ operacao: 'SAIDA', tipo_movimento_id: null, parceiro_id: null, uf: 'SP', contribuinte: 1, consumidor_final: false })
  // começa pela UF da própria empresa (operação interna) em vez de SP fixo; a pessoa troca para simular outra UF
  const ufEmpresa = useUfDaEmpresa()
  useEffect(() => { setF((x: any) => (x.uf === 'SP' ? { ...x, uf: ufEmpresa } : x)) }, [ufEmpresa])
  const [itens, setItens] = useState<any[]>([{ produto_id: null, quantidade: 1, valor_unitario: 100 }])
  const [r, setR] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => {
    api<any[]>('/movimentos/tipos').then(ts => { const fiscais = ts.filter(t => t.calcula_impostos); setTipos(fiscais); setF((x: any) => ({ ...x, tipo_movimento_id: x.tipo_movimento_id ?? fiscais[0]?.id })) }).catch(e => setErro(e.message))
    api<any[]>('/cadastros/produtos').then(ps => { setProdutos(ps); setItens(is => is.map(i => ({ ...i, produto_id: i.produto_id ?? ps[0]?.id }))) }).catch(() => undefined)
    api<any[]>('/cadastros/parceiros').then(setParceiros).catch(() => undefined)
  }, [])
  const simular = () => tentar(async () => setR(await api('/fiscal/simulador', { body: {
    ...f, parceiro_id: f.parceiro_id || null, uf: f.parceiro_id ? null : f.uf,
    itens: itens.map(i => ({ ...i, quantidade: Number(i.quantidade), valor_unitario: Number(i.valor_unitario) })) } })), setErro)
  return (
    <>
      <div className="topo"><h1>Simulador tributário</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Mesma regra e mesmo motor da nota fiscal: o resultado é o que a nota teria. Nada é gravado.</p>
      <div className="form card">
        <label className="span1">Operação<select value={f.operacao} onChange={e => setF({ ...f, operacao: e.target.value })}><option>SAIDA</option><option>ENTRADA</option></select></label>
        <label className="span1">Tipo de movimento<select value={f.tipo_movimento_id ?? ''} onChange={e => setF({ ...f, tipo_movimento_id: Number(e.target.value) })}>
          {tipos.map(t => <option key={t.id} value={t.id}>{t.codigo} {t.descricao}</option>)}</select></label>
        <label className="span2">Parceiro (ou informe UF e perfil)<select value={f.parceiro_id ?? ''} onChange={e => setF({ ...f, parceiro_id: Number(e.target.value) || null })}>
          <option value="">Destinatário hipotético</option>{parceiros.map(p => <option key={p.id} value={p.id}>{p.nome} ({p.uf})</option>)}</select></label>
        {!f.parceiro_id && <>
          <label className="span1">UF<input value={f.uf} maxLength={2} onChange={e => setF({ ...f, uf: e.target.value.toUpperCase() })} /></label>
          <label className="span1">Contribuinte<select value={f.contribuinte} onChange={e => setF({ ...f, contribuinte: Number(e.target.value) })}>
            <option value={1}>1 — contribuinte</option><option value={2}>2 — isento</option><option value={9}>9 — não contribuinte</option></select></label>
          <label className="check"><input type="checkbox" checked={f.consumidor_final} onChange={e => setF({ ...f, consumidor_final: e.target.checked })} />Consumidor final</label>
        </>}
      </div>
      <div className="tabela" style={{ marginTop: 12 }}><table>
        <thead><tr><th>Produto</th><th className="num">Quantidade</th><th className="num">Valor unitário</th><th></th></tr></thead>
        <tbody>{itens.map((i, n) => (
          <tr key={n}><td><select value={i.produto_id ?? ''} onChange={e => setItens(is => is.map((x, k) => k === n ? { ...x, produto_id: Number(e.target.value) } : x))}>
            {produtos.map(p => <option key={p.id} value={p.id}>{p.codigo} {p.descricao}</option>)}</select></td>
            <td className="num"><input type="number" value={i.quantidade} onChange={e => setItens(is => is.map((x, k) => k === n ? { ...x, quantidade: e.target.value } : x))} /></td>
            <td className="num"><input type="number" step="0.01" value={i.valor_unitario} onChange={e => setItens(is => is.map((x, k) => k === n ? { ...x, valor_unitario: e.target.value } : x))} /></td>
            <td><button className="pequeno" onClick={() => setItens(is => is.filter((_, k) => k !== n))}>×</button></td></tr>
        ))}</tbody>
      </table></div>
      <div className="botoes">
        <button onClick={() => setItens([...itens, { produto_id: produtos[0]?.id, quantidade: 1, valor_unitario: 100 }])}>Adicionar item</button>
        <button className="primario" onClick={simular}>Simular</button>
      </div>
      {r && <>
        <p className="muted">{r.contexto.uf_origem} → {r.contexto.uf_destino} · {r.contexto.interestadual ? 'interestadual' : 'interna'} ·
          carga tributária {r.carga_tributaria_percentual}%</p>
        <div className="tabela"><table>
          <thead><tr><th>Item</th><th>Regra</th><th>CFOP</th><th>CST</th><th className="num">BC ICMS</th><th className="num">ICMS</th><th className="num">ST</th>
            <th className="num">IPI</th><th className="num">PIS</th><th className="num">COFINS</th><th className="num">DIFAL</th><th className="num">Total</th></tr></thead>
          <tbody>{r.itens.map((i: any) => (
            <tr key={i.item}><td>{i.produto}</td><td>{i.regra}</td><td>{i.cfop}</td><td>{i.cst_icms}</td><td className="num">{brl(i.bc_icms)}</td>
              <td className="num">{brl(i.valor_icms)}</td><td className="num">{brl(i.valor_icms_st)}</td><td className="num">{brl(i.valor_ipi)}</td>
              <td className="num">{brl(i.valor_pis)}</td><td className="num">{brl(i.valor_cofins)}</td><td className="num">{brl(i.valor_difal)}</td>
              <td className="num"><strong>{brl(i.valor_total)}</strong></td></tr>
          ))}</tbody>
        </table></div>
        {r.itens.flatMap((i: any) => i.avisos).map((a: string) => <div key={a} className="aviso">{a}</div>)}
      </>}
    </>
  )
}

// ---- Auditoria fiscal (ERP-0152) ---------------------------------------------------------

export function AuditoriaFiscal() {
  const [de, setDe] = useState(hoje(-30))
  const [ate, setAte] = useState(hoje())
  const [d, setD] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api(`/fiscal/auditoria?de=${de}&ate=${ate}`).then(setD).catch(e => setErro(e.message)) }, [de, ate])
  useEffect(carregar, [carregar])
  return (
    <>
      <div className="topo"><h1>Auditoria fiscal</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Confere as regras de tributação (CFOP, CST, ST, redução, sobreposição) e os documentos do período (NF-e não
        autorizada, NCM, CFOP × UF, DIFAL, entradas duplicadas, cancelamento fora do prazo) e o vencimento do certificado.
        Não altera nada.</p>
      <div className="filtros">
        <label className="campo">De<input type="date" value={de} onChange={e => setDe(e.target.value)} /></label>
        <label className="campo">Até<input type="date" value={ate} onChange={e => setAte(e.target.value)} /></label>
        {d && <div className="muted">{d.total} achado(s): {Object.entries(d.por_severidade).map(([k, v]) => `${k} ${v}`).join(' · ')}</div>}
      </div>
      {d && <div className="tabela"><table>
        <thead><tr><th>Severidade</th><th>Regra</th><th>Achado</th><th>Referência</th></tr></thead>
        <tbody>{d.achados.map((a: any, i: number) => (
          <tr key={i}><td><span className={`status ${SEV[a.severidade]}`}>{rotuloCodigo(a.severidade)}</span></td><td><code>{a.regra}</code></td>
            <td style={{ whiteSpace: 'normal' }}>{a.mensagem}</td><td>{a.link ? <a href={a.link}>{a.referencia ?? 'abrir'}</a> : a.referencia}</td></tr>
        ))}</tbody>
      </table>{d.achados.length === 0 && <div className="vazio">Nenhuma inconsistência encontrada.</div>}</div>}
    </>
  )
}

// ---- Retenções na fonte (ERP-0147) -------------------------------------------------------

const TRIBUTOS = ['IRRF', 'PCC', 'PIS', 'COFINS', 'CSLL', 'INSS', 'ISS']

export function Retencoes() {
  const [regras, setRegras] = useState<any[]>([])
  const [parceiros, setParceiros] = useState<any[]>([])
  const [naturezas, setNaturezas] = useState<any[]>([])
  const [titulos, setTitulos] = useState<any[]>([])
  const [competencia, setCompetencia] = useState(hoje().slice(0, 7))
  const [resumo, setResumo] = useState<any[]>([])
  const [regra, setRegra] = useState<any | null>(null)
  const [titulo, setTitulo] = useState<number | null>(null)
  const [sim, setSim] = useState<any | null>(null)
  const [msg, setMsg] = useState('')
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>('/fiscal/regras-retencao').then(setRegras).catch(e => setErro(e.message))
    api<any[]>(`/fiscal/retencoes?competencia=${competencia}`).then(setResumo).catch(() => undefined)
    api<any[]>('/financeiro/titulos?tipo=PAGAR&status=ABERTO').then(ts => setTitulos(ts.filter(t => !t.adiantamento && t.origem !== 'RETENCAO'))).catch(() => undefined)
  }, [competencia])
  useEffect(() => {
    carregar()
    api<any[]>('/cadastros/parceiros?eh_fornecedor=true').then(setParceiros).catch(() => undefined)
    api<any[]>('/cadastros/naturezas').then(setNaturezas).catch(() => undefined)
  }, [carregar])
  return (
    <>
      <div className="topo"><h1>Retenções na fonte</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setRegra({ tributo: 'IRRF', descricao: '', aliquota: 1.5, valor_minimo: 10,
          codigo_receita: '', natureza_id: null, orgao_parceiro_id: parceiros[0]?.id, natureza_recolhimento_id: null, dia_vencimento: 20, antecipa_dia_util: true, somente_pj: true, ativo: true })}>Nova regra</button></div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      {msg && <div className="aviso">{msg}</div>}
      <p className="muted">O título do prestador fica com o bruto; a parte retida é baixada sem caixa e vira guia a pagar ao órgão, com
        vencimento no dia configurado do mês seguinte. Abaixo do mínimo, a retenção fica registrada como dispensada.
        Alíquotas, mínimos e códigos de receita são parâmetros da empresa — confira com a legislação vigente.</p>
      <h2>Aplicar em um título a pagar</h2>
      <div className="filtros">
        <label className="campo">Título<select value={titulo ?? ''} onChange={e => { setTitulo(Number(e.target.value) || null); setSim(null) }}>
          <option value="">Escolha…</option>{titulos.map(t => <option key={t.id} value={t.id}>{t.parceiro_nome} · {t.prefixo}{t.numero}/{t.parcela} · {brl(t.valor)}</option>)}</select></label>
        <button disabled={!titulo} onClick={() => tentar(async () => setSim(await api(`/fiscal/retencoes/simular?titulo_id=${titulo}`)), setErro)}>Simular</button>
        <button className="primario" disabled={!sim} onClick={() => tentar(async () => {
          const r = await api<any>('/fiscal/retencoes/aplicar', { body: { titulo_id: titulo, data: hoje() } })
          setMsg(`Retenções aplicadas; líquido a pagar ${brl(r.saldo_liquido)}.`); setSim(null)
        }, setErro, carregar)}>Aplicar</button>
        <button disabled={!titulo} onClick={async () => { const motivo = await pedirTexto('Motivo do estorno'); if (motivo) tentar(() => api('/fiscal/retencoes/estornar', { body: { titulo_id: titulo, motivo } }), setErro, carregar) }}>Estornar retenções</button>
      </div>
      {sim && <div className="tabela"><table>
        <thead><tr><th>Tributo</th><th className="num">Base</th><th className="num">Alíquota</th><th className="num">Valor</th><th>Situação</th></tr></thead>
        <tbody>{sim.retencoes.map((l: any) => <tr key={l.regra_id}><td>{l.tributo}</td><td className="num">{brl(l.base)}</td><td className="num">{Number(l.aliquota)}%</td>
          <td className="num">{brl(l.valor)}</td><td>{l.dispensada ? 'dispensada (abaixo do mínimo)' : 'retém'}</td></tr>)}
          <tr><td><strong>Líquido</strong></td><td /><td /><td className="num"><strong>{brl(sim.liquido)}</strong></td><td>retido {brl(sim.retido)}</td></tr></tbody>
      </table></div>}
      <h2 style={{ marginTop: 16 }}>Resumo da competência</h2>
      <div className="filtros"><label className="campo">Competência<input type="month" value={competencia} onChange={e => setCompetencia(e.target.value)} /></label></div>
      <div className="tabela"><table>
        <thead><tr><th>Tributo</th><th>Código</th><th className="num">Base</th><th className="num">Retido</th><th className="num">Dispensado</th><th className="num">Documentos</th></tr></thead>
        <tbody>{resumo.map(r => <tr key={r.tributo + r.codigo_receita}><td>{r.tributo}</td><td>{r.codigo_receita ?? '—'}</td><td className="num">{brl(r.base)}</td>
          <td className="num">{brl(r.retido)}</td><td className="num">{brl(r.dispensado)}</td><td className="num">{r.documentos}</td></tr>)}</tbody>
      </table>{resumo.length === 0 && <div className="vazio">Nenhuma retenção na competência.</div>}</div>
      <h2 style={{ marginTop: 16 }}>Regras</h2>
      <div className="tabela"><table>
        <thead><tr><th>Tributo</th><th>Descrição</th><th className="num">Alíquota</th><th className="num">Mínimo</th><th>Código</th><th>Vence dia</th><th>Ativa</th><th></th></tr></thead>
        <tbody>{regras.map(r => <tr key={r.id}><td>{r.tributo}</td><td>{r.descricao}</td><td className="num">{Number(r.aliquota)}%</td><td className="num">{brl(r.valor_minimo)}</td>
          <td>{r.codigo_receita ?? '—'}</td><td>{r.dia_vencimento}</td><td>{r.ativo ? 'sim' : 'não'}</td>
          <td className="acoes"><button className="pequeno" onClick={() => setRegra(r)}>Editar</button></td></tr>)}</tbody>
      </table></div>
      {regra && (
        <Modal titulo={regra.id ? `Regra ${regra.tributo}` : 'Nova regra de retenção'} onFechar={() => setRegra(null)}>
          <div className="form">
            <label className="span1">Tributo<select value={regra.tributo} onChange={e => setRegra({ ...regra, tributo: e.target.value })}>{TRIBUTOS.map(t => <option key={t}>{t}</option>)}</select></label>
            <label className="span3">Descrição<input value={regra.descricao} onChange={e => setRegra({ ...regra, descricao: e.target.value })} /></label>
            <label className="span1">Alíquota %<input type="number" step="0.0001" value={regra.aliquota} onChange={e => setRegra({ ...regra, aliquota: Number(e.target.value) })} /></label>
            <label className="span1">Mínimo<input type="number" step="0.01" value={regra.valor_minimo} onChange={e => setRegra({ ...regra, valor_minimo: Number(e.target.value) })} /></label>
            <label className="span1">Código de receita<input value={regra.codigo_receita ?? ''} onChange={e => setRegra({ ...regra, codigo_receita: e.target.value || null })} /></label>
            <label className="span1">Vence no dia<input type="number" min={1} max={31} value={regra.dia_vencimento} onChange={e => setRegra({ ...regra, dia_vencimento: Number(e.target.value) })} /></label>
            <label className="span2">Órgão (credor da guia)<select value={regra.orgao_parceiro_id ?? ''} onChange={e => setRegra({ ...regra, orgao_parceiro_id: Number(e.target.value) })}>
              {parceiros.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
            <label className="span2">Só para a natureza (vazio = todas)<select value={regra.natureza_id ?? ''} onChange={e => setRegra({ ...regra, natureza_id: Number(e.target.value) || null })}>
              <option value="">Todas</option>{naturezas.map(n => <option key={n.id} value={n.id}>{n.codigo} {n.descricao}</option>)}</select></label>
            <label className="check"><input type="checkbox" checked={regra.somente_pj} onChange={e => setRegra({ ...regra, somente_pj: e.target.checked })} />Só pessoa jurídica</label>
            <label className="check"><input type="checkbox" checked={regra.antecipa_dia_util} onChange={e => setRegra({ ...regra, antecipa_dia_util: e.target.checked })} />Antecipa se não for dia útil</label>
            <label className="check"><input type="checkbox" checked={regra.ativo} onChange={e => setRegra({ ...regra, ativo: e.target.checked })} />Ativa</label>
          </div>
          <div className="botoes"><button className="primario" onClick={() => tentar(() => regra.id
            ? api(`/fiscal/regras-retencao/${regra.id}`, { method: 'PUT', body: regra }) : api('/fiscal/regras-retencao', { body: regra }),
          setErro, () => { setRegra(null); carregar() })}>Salvar</button></div>
        </Modal>
      )}
    </>
  )
}

// ---- Obrigações: SPED EFD ICMS/IPI, EFD-Contribuições e EFD-Reinf (ERP-0149 a 0151) ---------

export function Obrigacoes() {
  const agora = new Date()
  const [ano, setAno] = useState(agora.getFullYear())
  const [mes, setMes] = useState(agora.getMonth() + 1)
  const [codVer, setCodVer] = useState({ icms: '020', contrib: '006' })
  const [contab, setContab] = useState<any>({ nome: '', cpf: '', crc: '' })
  const [conferencia, setConferencia] = useState<any | null>(null)
  const [reinf, setReinf] = useState<any[] | null>(null)
  const [erro, setErro] = useState('')
  const corpo = (ver: string) => ({ ano, mes, cod_ver: ver, contabilista: contab.nome && contab.cpf && contab.crc ? contab : null })
  const competencia = `${ano}-${String(mes).padStart(2, '0')}`
  return (
    <>
      <div className="topo"><h1>Obrigações acessórias</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Os arquivos saem dos documentos e da apuração do ERP, com a contagem do bloco 9 conferida. Valide sempre no
        PVA da Receita antes de transmitir: versão do leiaute, inventário (bloco H), CIAP (G) e produção (K) não são gerados
        pelo ERP.</p>
      <div className="filtros">
        <label className="campo">Mês<input type="number" min={1} max={12} value={mes} onChange={e => setMes(Number(e.target.value))} /></label>
        <label className="campo">Ano<input type="number" value={ano} onChange={e => setAno(Number(e.target.value))} /></label>
        <label className="campo">Versão EFD ICMS/IPI<input value={codVer.icms} onChange={e => setCodVer({ ...codVer, icms: e.target.value })} /></label>
        <label className="campo">Versão EFD-Contribuições<input value={codVer.contrib} onChange={e => setCodVer({ ...codVer, contrib: e.target.value })} /></label>
      </div>
      <div className="form card">
        <label className="span2">Contabilista (registro 0100)<input value={contab.nome} onChange={e => setContab({ ...contab, nome: e.target.value })} /></label>
        <label className="span1">CPF<input value={contab.cpf} onChange={e => setContab({ ...contab, cpf: e.target.value.replace(/\D/g, '') })} /></label>
        <label className="span1">CRC<input value={contab.crc} onChange={e => setContab({ ...contab, crc: e.target.value })} /></label>
      </div>
      <div className="botoes" style={{ justifyContent: 'flex-start' }}>
        <button onClick={() => tentar(async () => setConferencia({ arquivo: 'EFD ICMS/IPI', ...(await api('/fiscal/sped/efd-icms-ipi?conferir=true', { body: corpo(codVer.icms) })) }), setErro)}>Conferir EFD ICMS/IPI</button>
        <button className="primario" onClick={() => tentar(() => baixar('/fiscal/sped/efd-icms-ipi', { body: corpo(codVer.icms) }), setErro)}>Baixar EFD ICMS/IPI</button>
        <button onClick={() => tentar(async () => setConferencia({ arquivo: 'EFD-Contribuições', ...(await api('/fiscal/sped/efd-contribuicoes?conferir=true', { body: corpo(codVer.contrib) })) }), setErro)}>Conferir EFD-Contribuições</button>
        <button className="primario" onClick={() => tentar(() => baixar('/fiscal/sped/efd-contribuicoes', { body: corpo(codVer.contrib) }), setErro)}>Baixar EFD-Contribuições</button>
      </div>
      {conferencia && (
        <div className={conferencia.valido ? 'ok' : 'erro'}>
          {conferencia.arquivo}: {conferencia.linhas} linhas — {conferencia.valido ? 'estrutura conferida' : conferencia.erros.join('; ')}
          <div className="muted">{Object.entries(conferencia.registros).map(([r, n]) => `${r}: ${n}`).join(' · ')}</div>
        </div>
      )}
      <h2 style={{ marginTop: 16 }}>EFD-Reinf — {competencia}</h2>
      <div className="botoes" style={{ justifyContent: 'flex-start' }}>
        <button onClick={() => tentar(async () => setReinf(await api(`/fiscal/reinf?competencia=${competencia}`)), setErro)}>Gerar eventos</button>
        <button disabled={!reinf?.length} onClick={() => tentar(() => baixar(`/fiscal/reinf/arquivo?competencia=${competencia}`), setErro)}>Baixar XML (zip)</button>
      </div>
      <p className="muted">R-2010 (INSS retido de serviços tomados) e R-4020 (IR e CSRF de pagamentos a PJ) a partir das retenções da
        competência. Assinatura e transmissão pela API da Reinf dependem do certificado da empresa.</p>
      {reinf && <div className="tabela"><table>
        <thead><tr><th>Evento</th><th>Id</th><th>Beneficiário</th><th className="num">Retido</th><th>Aviso</th></tr></thead>
        <tbody>{reinf.map(e => <tr key={e.id}><td>{e.evento}</td><td><code>{e.id}</code></td><td>{e.beneficiario}</td>
          <td className="num">{brl(e.valor_retido)}</td><td className="muted">{e.aviso ?? ''}</td></tr>)}</tbody>
      </table></div>}
    </>
  )
}

// ---- Documentos recebidos e manifestação (ERP-0134, 0139, 0140) ---------------------------

const MANIF: Record<string, string> = { CIENCIA: 'Ciência', CONFIRMADA: 'Confirmar operação', DESCONHECIDA: 'Desconhecer', NAO_REALIZADA: 'Operação não realizada' }

export function DocumentosRecebidos() {
  const [d, setD] = useState<any | null>(null)
  const [pendentes, setPendentes] = useState(true)
  const [chave, setChave] = useState('')
  const [msg, setMsg] = useState('')
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api(`/fiscal/recebidos?pendentes=${pendentes}`).then(setD).catch(e => setErro(e.message)) }, [pendentes])
  useEffect(carregar, [carregar])
  const manifestar = async (id: number, tipo: string) => {
    const justificativa = tipo === 'NAO_REALIZADA' ? await pedirTexto('Justificativa (15 a 255 caracteres)') : null
    if (tipo === 'NAO_REALIZADA' && !justificativa) return
    tentar(() => api(`/fiscal/recebidos/${id}/manifestar`, { body: { tipo, justificativa } }), setErro, carregar)
  }
  const enviarXml = (arquivo: File) => {
    const form = new FormData(); form.append('arquivo', arquivo)
    tentar(() => api('/fiscal/recebidos/xml', { form }), setErro, carregar)
  }
  return (
    <>
      <div className="topo"><h1>Documentos recebidos</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <label className="botao">Incluir XML<input type="file" accept=".xml" hidden onChange={e => e.target.files?.[0] && enviarXml(e.target.files[0])} /></label>
          <button className="primario" onClick={() => tentar(async () => { const r = await api<any>('/fiscal/recebidos/consultar', { method: 'POST' }); setMsg(`${r.cstat} ${r.motivo} — ${r.documentos} documento(s); último NSU ${r.ultimo_nsu}`) }, setErro, carregar)}>Consultar SEFAZ (DF-e)</button>
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      {msg && <div className="aviso">{msg}</div>}
      <p className="muted">Notas emitidas contra a filial: pela distribuição DF-e do Ambiente Nacional, pelo XML ou pela chave.
        Manifeste ciência para liberar o XML completo; confirmação, desconhecimento e operação não realizada são conclusivos
        (uma vez só, em até 180 dias). {d?.ultima_consulta && `Última consulta: ${new Date(d.ultima_consulta).toLocaleString('pt-BR')} — ${d.ultimo_status}`}</p>
      <div className="filtros">
        <label className="check"><input type="checkbox" checked={pendentes} onChange={e => setPendentes(e.target.checked)} />Só pendentes de manifestação</label>
        <label className="campo">Chave de acesso<input value={chave} onChange={e => setChave(e.target.value)} placeholder="44 dígitos" /></label>
        <button disabled={chave.replace(/\D/g, '').length !== 44} onClick={() => tentar(() => api('/fiscal/recebidos/chave', { body: { chave } }), setErro, () => { setChave(''); carregar() })}>Incluir chave</button>
      </div>
      {d && <div className="tabela"><table>
        <thead><tr><th>Emitente</th><th>Chave</th><th>Emissão</th><th className="num">Valor</th><th>SEFAZ</th><th>Origem</th><th>Manifestação</th><th></th></tr></thead>
        <tbody>{d.documentos.map((x: any) => (
          <tr key={x.id}><td>{x.nome_emitente ?? x.cnpj_emitente}</td><td><code style={{ fontSize: 11 }}>{x.chave}</code></td>
            <td>{x.data_emissao ?? '—'}</td><td className="num">{x.valor !== null ? brl(x.valor) : '—'}</td>
            <td><span className={`status ${x.situacao_sefaz === 'AUTORIZADA' ? 'FATURADO' : 'CANCELADO'}`}>{rotuloCodigo(x.situacao_sefaz)}</span></td>
            <td>{x.origem}{x.tem_xml ? ' · XML' : ' · resumo'}</td><td>{x.manifestacao}</td>
            <td className="acoes">
              {['NENHUMA', 'CIENCIA'].includes(x.manifestacao) && Object.entries(MANIF)
                .filter(([k]) => !(k === 'CIENCIA' && x.manifestacao === 'CIENCIA'))
                .map(([k, r]) => <button key={k} className="pequeno" onClick={() => manifestar(x.id, k)}>{r}</button>)}
              {x.tem_xml && <button className="pequeno" onClick={() => tentar(() => baixar(`/fiscal/recebidos/${x.id}/xml`), setErro)}>XML</button>}
            </td></tr>
        ))}</tbody>
      </table>{d.documentos.length === 0 && <div className="vazio">Nenhum documento.</div>}</div>}
    </>
  )
}

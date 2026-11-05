import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, brl, dataBR, hoje } from '../api'
import Modal from '../components/Modal'
import { confirmar, pedirTexto } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'

async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}
function useDado<T = any>(caminho: string | null) {
  const [dado, setDado] = useState<T | null>(null)
  const [erro, setErro] = useState('')
  const recarregar = useCallback(() => {
    if (caminho) api<T>(caminho).then(d => { setErro(''); setDado(d) }).catch(e => setErro(e.message))
  }, [caminho])
  useEffect(recarregar, [recarregar])
  return { dado, recarregar, erro }
}
const Est = ({ e }: { e: string }) => <span className={`status ${['ACEITO', 'PROCESSADO', 'ESCRITURADA', 'INTEGRADO', 'OK'].includes(e) ? 'FATURADO' : ['REJEITADO', 'REJEITADA', 'DIVERGENTE', 'PENDENTE'].includes(e) ? 'CANCELADO' : 'ABERTO'}`}>{rotuloCodigo(e)}</span>
const inicioMes = () => hoje().slice(0, 8) + '01'
const Periodo = ({ p, set }: { p: { inicio: string; fim: string }; set: (p: { inicio: string; fim: string }) => void }) => <>
  <label>De<input type="date" value={p.inicio} onChange={e => set({ ...p, inicio: e.target.value })} /></label>
  <label>Até<input type="date" value={p.fim} onChange={e => set({ ...p, fim: e.target.value })} /></label></>
const Mes = ({ m, set }: { m: { ano: number; mes: number }; set: (m: { ano: number; mes: number }) => void }) => <>
  <label>Ano<input type="number" value={m.ano} onChange={e => set({ ...m, ano: Number(e.target.value) })} /></label>
  <label>Mês<input type="number" min={1} max={12} value={m.mes} onChange={e => set({ ...m, mes: Number(e.target.value) })} /></label></>
const mesAtual = () => ({ ano: Number(hoje().slice(0, 4)), mes: Number(hoje().slice(5, 7)) })
const NATUREZAS: [string, string][] = [['01', 'Bens para revenda'], ['02', 'Bens utilizados como insumo'], ['03', 'Serviços como insumo'], ['04', 'Energia elétrica'],
  ['05', 'Aluguel de prédios'], ['06', 'Aluguel de máquinas'], ['07', 'Armazenagem e frete na venda'], ['08', 'Arrendamento mercantil'], ['09', 'Ativo (depreciação)'],
  ['10', 'Ativo (aquisição)'], ['11', 'Edificações'], ['12', 'Devolução de vendas'], ['13', 'Outras operações'], ['14', 'Transporte – subcontratação'], ['18', 'Estoque de abertura']]

// ---- EFD-Reinf ------------------------------------------------------------------------------------

export function ReinfEnvio() {
  const [comp, setComp] = useState(hoje().slice(0, 7))
  const lotes = useDado<any[]>(`/fiscal/reinf/lotes?competencia=${comp}`)
  const [opc, setOpc] = useState({ incluir_r1000: false, fechar: true, classificacao_tributaria: '99' })
  const [resp, setResp] = useState({ nome: '', cpf: '', telefone: '', email: '' })
  const [erro, setErro] = useState('')
  const [xml, setXml] = useState<string | null>(null)
  const enviar = (retificar: boolean) => tentar(() => api('/fiscal/reinf/lotes', { body: {
    competencia: comp, ...opc, retificar,
    responsavel: resp.nome || resp.cpf ? { nome: resp.nome, cpf: resp.cpf.replace(/\D/g, ''), telefone: resp.telefone.replace(/\D/g, '') || null, email: resp.email || null } : null } }), setErro, lotes.recarregar)
  return (
    <>
      <div className="topo"><h1>EFD-Reinf — envio</h1></div>
      {(erro || lotes.erro) && <div className="erro">{erro || lotes.erro}</div>}
      <p className="muted">Gera os eventos das retenções da competência (R-2010 do INSS sobre serviços tomados, R-4020 do IR/CSRF a pessoa jurídica), o fechamento
        (R-2099/R-4099) e, na primeira vez, o R-1000. Cada evento é assinado com o certificado A1 (RSA-SHA256) e vai num lote assíncrono; consulte o protocolo para
        receber os recibos. Para corrigir uma competência processada, envie a retificação: as séries são reabertas (R-2098/R-4098) e os eventos voltam com o recibo original.</p>
      <div className="card form">
        <label>Competência<input type="month" value={comp} onChange={e => setComp(e.target.value)} /></label>
        <label className="check"><input type="checkbox" checked={opc.incluir_r1000} onChange={e => setOpc({ ...opc, incluir_r1000: e.target.checked })} /> Incluir R-1000 (cadastro do contribuinte)</label>
        <label className="check"><input type="checkbox" checked={opc.fechar} onChange={e => setOpc({ ...opc, fechar: e.target.checked })} /> Fechar a competência</label>
        {opc.incluir_r1000 && <label>Classificação tributária<input value={opc.classificacao_tributaria} onChange={e => setOpc({ ...opc, classificacao_tributaria: e.target.value })} /></label>}
        <label>Responsável{opc.incluir_r1000 ? ' (obrigatório)' : ''}<input value={resp.nome} onChange={e => setResp({ ...resp, nome: e.target.value })} /></label>
        <label>CPF do responsável<input value={resp.cpf} onChange={e => setResp({ ...resp, cpf: e.target.value })} /></label>
        <label>Telefone<input value={resp.telefone} onChange={e => setResp({ ...resp, telefone: e.target.value })} /></label>
        <label>E-mail<input value={resp.email} onChange={e => setResp({ ...resp, email: e.target.value })} /></label>
        <div className="botoes span4"><button className="primario" onClick={() => enviar(false)}>Enviar lote</button>
          <button onClick={async () => (await confirmar('Reabrir a competência e enviar as retificações?')) && enviar(true)}>Enviar retificação</button></div>
      </div>
      {(lotes.dado ?? []).map(l => <div key={l.id} className="card">
        <div className="topo"><h3>Lote {l.id}{l.retificacao ? ' (retificação)' : ''} · protocolo {l.protocolo ?? '—'} · <Est e={l.estado} /></h3>
          <div className="botoes" style={{ marginTop: 0 }}>
            {l.estado === 'ENVIADO' && <button onClick={() => tentar(() => api(`/fiscal/reinf/lotes/${l.id}/consultar`, { method: 'POST' }), setErro, lotes.recarregar)}>Consultar protocolo</button>}
            <button onClick={() => tentar(async () => setXml((await api<any>(`/fiscal/reinf/lotes/${l.id}/xml`)).xml_lote), setErro)}>XML do lote</button></div></div>
        <div className="tabela"><table><thead><tr><th>Evento</th><th>Id</th><th>Referência</th><th className="num">Retido</th><th>Situação</th><th>Recibo</th><th>Ocorrências</th></tr></thead>
          <tbody>{l.eventos.map((e: any) => <tr key={e.id}><td>{e.evento}</td><td className="muted">{e.id_evento}</td><td>{e.referencia ?? '—'}{e.recibo_retificado && <div className="muted">retifica {e.recibo_retificado}</div>}</td>
            <td className="num">{brl(e.valor_retido)}</td><td><Est e={e.estado} /></td><td>{e.recibo ?? '—'}</td><td>{e.ocorrencias ?? ''}</td></tr>)}</tbody></table></div>
      </div>)}
      {lotes.dado?.length === 0 && <div className="vazio">Nenhum lote enviado nesta competência.</div>}
      {xml && <Modal titulo="XML do lote" onFechar={() => setXml(null)}><pre style={{ whiteSpace: 'pre-wrap', wordBreak: 'break-all', maxHeight: '60vh', overflow: 'auto' }}>{xml}</pre></Modal>}
    </>
  )
}

// ---- reforma tributária ---------------------------------------------------------------------------

export function Reforma() {
  const par = useDado<any>('/fiscal/reforma/parametros')
  const classes = useDado<any[]>('/fiscal/reforma/classificacoes')
  const seletivo = useDado<any[]>('/fiscal/reforma/seletivo')
  const [m, setM] = useState(mesAtual())
  const ap = useDado<any>(`/fiscal/reforma/apuracao?ano=${m.ano}&mes=${m.mes}`)
  const [erro, setErro] = useState('')
  const [p, setP] = useState<any | null>(null)
  const [c, setC] = useState<any | null>(null)
  const [s, setS] = useState<any | null>(null)
  const ano = Number(hoje().slice(0, 4))
  return (
    <>
      <div className="topo"><h1>Reforma tributária — CBS, IBS e IS</h1>
        <button onClick={() => setP({ ano, aliquota_cbs: 0.9, aliquota_ibs_uf: 0.1, aliquota_ibs_mun: 0, informar_no_xml: true, cst_padrao: '000', cclass_trib_padrao: '000001', imposto_seletivo_ativo: false, ...(par.dado?.cadastrados.find((x: any) => x.ano === ano) ?? {}) })}>Alíquotas do ano</button></div>
      {(erro || par.erro) && <div className="erro">{erro || par.erro}</div>}
      {par.dado && <div className="card"><b>Vigente em {par.dado.vigente.ano}:</b> CBS {par.dado.vigente.aliquota_cbs}% · IBS {par.dado.vigente.aliquota_ibs}% (UF {par.dado.vigente.aliquota_ibs_uf}% + município {par.dado.vigente.aliquota_ibs_mun}%)
        · grupo IBSCBS na NF-e {par.dado.vigente.informar_no_xml ? 'ligado' : 'desligado'} · Imposto Seletivo {par.dado.vigente.imposto_seletivo_ativo ? 'ativo' : 'inativo'}
        <div className="muted">Anos cadastrados: {par.dado.cadastrados.map((x: any) => x.ano).join(', ') || 'nenhum (vale o ano-teste 2026)'}</div></div>}
      <div className="topo"><h2>Classificação por NCM (CST e cClassTrib)</h2><button onClick={() => setC({ ncm_prefixo: '', cst: '200', cclass_trib: '', reducao_percentual: 60, descricao: '', vigencia_inicio: `${ano}-01-01`, vigencia_fim: '' })}>Nova</button></div>
      <div className="tabela"><table><thead><tr><th>NCM</th><th>CST</th><th>cClassTrib</th><th className="num">Redução</th><th>Descrição</th><th>Vigência</th><th></th></tr></thead>
        <tbody>{(classes.dado ?? []).map(x => <tr key={x.id}><td>{x.ncm_prefixo}</td><td>{x.cst}</td><td>{x.cclass_trib}</td><td className="num">{Number(x.reducao_percentual)}%</td><td>{x.descricao}</td>
          <td>{dataBR(x.vigencia_inicio)} a {x.vigencia_fim ? dataBR(x.vigencia_fim) : '—'}</td>
          <td><button className="pequeno" onClick={async () => (await confirmar('Excluir?')) && tentar(() => api(`/fiscal/reforma/classificacoes/${x.id}`, { method: 'DELETE' }), setErro, classes.recarregar)}>Excluir</button></td></tr>)}</tbody></table>
        {classes.dado?.length === 0 && <div className="vazio">Sem classificação: todos os itens usam o CST e o cClassTrib padrão do ano.</div>}</div>
      <div className="topo"><h2>Imposto Seletivo por NCM</h2><button onClick={() => setS({ ncm_prefixo: '', descricao: '', aliquota: '', cclass_trib: '000001', vigencia_inicio: `${ano}-01-01`, vigencia_fim: '' })}>Novo</button></div>
      <div className="tabela"><table><thead><tr><th>NCM</th><th>Descrição</th><th className="num">Alíquota</th><th>Vigência</th><th></th></tr></thead>
        <tbody>{(seletivo.dado ?? []).map(x => <tr key={x.id}><td>{x.ncm_prefixo}</td><td>{x.descricao}</td><td className="num">{Number(x.aliquota)}%</td>
          <td>{dataBR(x.vigencia_inicio)} a {x.vigencia_fim ? dataBR(x.vigencia_fim) : '—'}</td>
          <td><button className="pequeno" onClick={async () => (await confirmar('Excluir?')) && tentar(() => api(`/fiscal/reforma/seletivo/${x.id}`, { method: 'DELETE' }), setErro, seletivo.recarregar)}>Excluir</button></td></tr>)}</tbody></table></div>
      <div className="topo"><h2>Apuração do mês</h2><div className="form" style={{ display: 'flex', gap: 8 }}><Mes m={m} set={setM} /></div></div>
      {ap.dado && <div className="card">{ap.dado.aviso && <div className="aviso">{ap.dado.aviso}</div>}
        <table><thead><tr><th></th><th className="num">Base</th><th className="num">CBS</th><th className="num">IBS UF</th><th className="num">IBS município</th><th className="num">Documentos</th></tr></thead>
          <tbody>{[['Débitos (saídas)', ap.dado.debitos], ['Créditos (entradas)', ap.dado.creditos]].map(([n, d]: any) => <tr key={n}><td>{n}</td><td className="num">{brl(d.base)}</td>
            <td className="num">{brl(d.cbs)}</td><td className="num">{brl(d.ibs_uf)}</td><td className="num">{brl(d.ibs_mun)}</td><td className="num">{d.documentos}</td></tr>)}
            <tr><td><b>Saldo</b></td><td></td><td className="num"><b>{brl(ap.dado.saldo.cbs)}</b></td><td className="num"><b>{brl(ap.dado.saldo.ibs_uf)}</b></td><td className="num"><b>{brl(ap.dado.saldo.ibs_mun)}</b></td><td></td></tr></tbody></table>
        {ap.dado.imposto_seletivo > 0 && <p>Imposto Seletivo nas saídas: <b>{brl(ap.dado.imposto_seletivo)}</b></p>}</div>}
      {p && <Modal titulo={`Alíquotas de ${p.ano}`} onFechar={() => setP(null)}><div className="form">
        <label>Ano<input type="number" value={p.ano} onChange={e => setP({ ...p, ano: Number(e.target.value) })} /></label>
        <label>CBS %<input type="number" step="0.0001" value={p.aliquota_cbs} onChange={e => setP({ ...p, aliquota_cbs: e.target.value })} /></label>
        <label>IBS UF %<input type="number" step="0.0001" value={p.aliquota_ibs_uf} onChange={e => setP({ ...p, aliquota_ibs_uf: e.target.value })} /></label>
        <label>IBS município %<input type="number" step="0.0001" value={p.aliquota_ibs_mun} onChange={e => setP({ ...p, aliquota_ibs_mun: e.target.value })} /></label>
        <label>CST padrão<input value={p.cst_padrao} onChange={e => setP({ ...p, cst_padrao: e.target.value })} /></label>
        <label>cClassTrib padrão<input value={p.cclass_trib_padrao} onChange={e => setP({ ...p, cclass_trib_padrao: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={p.informar_no_xml} onChange={e => setP({ ...p, informar_no_xml: e.target.checked })} /> Grupo IBSCBS na NF-e</label>
        <label className="check"><input type="checkbox" checked={p.imposto_seletivo_ativo} onChange={e => setP({ ...p, imposto_seletivo_ativo: e.target.checked })} /> Imposto Seletivo ativo</label>
        <div className="botoes span4"><button className="primario" onClick={() => tentar(() => api('/fiscal/reforma/parametros', { method: 'PUT', body: { ...p, aliquota_cbs: Number(p.aliquota_cbs), aliquota_ibs_uf: Number(p.aliquota_ibs_uf), aliquota_ibs_mun: Number(p.aliquota_ibs_mun) } }), setErro, () => { setP(null); par.recarregar() })}>Salvar</button></div></div></Modal>}
      {c && <Modal titulo="Classificação IBS/CBS" onFechar={() => setC(null)}><div className="form">
        <label>Prefixo do NCM<input value={c.ncm_prefixo} onChange={e => setC({ ...c, ncm_prefixo: e.target.value })} /></label>
        <label>CST<select value={c.cst} onChange={e => setC({ ...c, cst: e.target.value, reducao_percentual: ['400', '410'].includes(e.target.value) ? 100 : c.reducao_percentual })}>
          {[['000', '000 tributação integral'], ['200', '200 alíquota reduzida'], ['400', '400 isenção'], ['410', '410 imunidade/não incidência'], ['510', '510 diferimento'], ['620', '620 tributação monofásica']].map(([v, n]) => <option key={v} value={v}>{n}</option>)}</select></label>
        <label>cClassTrib<input value={c.cclass_trib} onChange={e => setC({ ...c, cclass_trib: e.target.value })} /></label>
        <label>Redução %<input type="number" value={c.reducao_percentual} onChange={e => setC({ ...c, reducao_percentual: Number(e.target.value) })} /></label>
        <label className="span2">Descrição<input value={c.descricao} onChange={e => setC({ ...c, descricao: e.target.value })} /></label>
        <label>Início<input type="date" value={c.vigencia_inicio} onChange={e => setC({ ...c, vigencia_inicio: e.target.value })} /></label>
        <label>Fim<input type="date" value={c.vigencia_fim} onChange={e => setC({ ...c, vigencia_fim: e.target.value })} /></label>
        <div className="botoes span4"><button className="primario" onClick={() => tentar(() => api('/fiscal/reforma/classificacoes', { body: { ...c, vigencia_fim: c.vigencia_fim || null } }), setErro, () => { setC(null); classes.recarregar() })}>Salvar</button></div></div></Modal>}
      {s && <Modal titulo="Imposto Seletivo" onFechar={() => setS(null)}><div className="form">
        <label>Prefixo do NCM<input value={s.ncm_prefixo} onChange={e => setS({ ...s, ncm_prefixo: e.target.value })} /></label>
        <label className="span2">Descrição<input value={s.descricao} onChange={e => setS({ ...s, descricao: e.target.value })} /></label>
        <label>Alíquota %<input type="number" step="0.01" value={s.aliquota} onChange={e => setS({ ...s, aliquota: e.target.value })} /></label>
        <label>cClassTrib<input value={s.cclass_trib} onChange={e => setS({ ...s, cclass_trib: e.target.value })} /></label>
        <label>Início<input type="date" value={s.vigencia_inicio} onChange={e => setS({ ...s, vigencia_inicio: e.target.value })} /></label>
        <label>Fim<input type="date" value={s.vigencia_fim} onChange={e => setS({ ...s, vigencia_fim: e.target.value })} /></label>
        <div className="botoes span4"><button className="primario" onClick={() => tentar(() => api('/fiscal/reforma/seletivo', { body: { ...s, aliquota: Number(s.aliquota), vigencia_fim: s.vigencia_fim || null } }), setErro, () => { setS(null); seletivo.recarregar() })}>Salvar</button></div></div></Modal>}
    </>
  )
}

// ---- créditos e benefícios ------------------------------------------------------------------------

export function Creditos() {
  const [m, setM] = useState(mesAtual())
  const [p, setP] = useState({ inicio: inicioMes(), fim: hoje() })
  const cred = useDado<any>(`/fiscal/creditos?ano=${m.ano}&mes=${m.mes}`)
  const ben = useDado<any>(`/fiscal/beneficios?inicio=${p.inicio}&fim=${p.fim}`)
  return (
    <>
      <div className="topo"><h1>Créditos fiscais e benefícios</h1></div>
      {(cred.erro || ben.erro) && <div className="erro">{cred.erro || ben.erro}</div>}
      <div className="card form"><Mes m={m} set={setM} /></div>
      <h2>Créditos por origem</h2>
      {cred.dado && <>
        <div className="tabela"><table><thead><tr><th>Natureza</th><th>CFOP</th><th className="num">Documentos</th><th className="num">Operação</th><th className="num">ICMS</th><th className="num">IPI</th><th className="num">PIS</th><th className="num">COFINS</th></tr></thead>
          <tbody>{cred.dado.linhas.map((l: any) => <tr key={l.natureza}><td>{l.natureza} {l.descricao}</td><td>{l.cfops.join(', ')}</td><td className="num">{l.documentos}</td>
            <td className="num">{brl(l.valor_operacao)}</td><td className="num">{brl(l.icms)}</td><td className="num">{brl(l.ipi)}</td><td className="num">{brl(l.pis)}</td><td className="num">{brl(l.cofins)}</td></tr>)}</tbody></table>
          {cred.dado.linhas.length === 0 && <div className="vazio">Nenhuma entrada no mês.</div>}</div>
        <div className="card"><b>Conferência com a apuração:</b> {cred.dado.conferencia.map((c: any) => <span key={c.imposto} style={{ marginRight: 16 }}>{c.imposto} {brl(c.por_origem)} × {brl(c.apuracao)}
          {Math.abs(c.diferenca) > 0.01 ? <span className="status CANCELADO">dif. {brl(c.diferenca)}</span> : ' ✓'}</span>)}</div>
        {cred.dado.alertas.map((a: any, i: number) => <div key={i} className="aviso"><Link to={`/movimentos/${a.movimento_id}`}>Doc. {a.numero}</Link> item {a.item} (CFOP {a.cfop}): {a.mensagem}</div>)}
        <h3>Base de crédito de PIS/COFINS (M105/M505)</h3>
        <div className="tabela"><table><thead><tr><th>Natureza</th><th>CST PIS/COFINS</th><th className="num">Alíquotas</th><th className="num">Base</th><th className="num">Crédito PIS</th><th className="num">Crédito COFINS</th></tr></thead>
          <tbody>{cred.dado.base_pis_cofins.map((b: any, i: number) => <tr key={i}><td>{b.natureza} {b.descricao}</td><td>{b.cst_pis}/{b.cst_cofins}</td><td className="num">{Number(b.aliq_pis)}% / {Number(b.aliq_cofins)}%</td>
            <td className="num">{brl(b.base)}</td><td className="num">{brl(b.credito_pis)}</td><td className="num">{brl(b.credito_cofins)}</td></tr>)}</tbody></table></div></>}
      <h2>Benefícios fiscais fruídos (cBenef)</h2>
      <div className="card form"><Periodo p={p} set={setP} /></div>
      {ben.dado && <div className="tabela"><table><thead><tr><th>cBenef</th><th>Operação</th><th>CST</th><th className="num">Documentos</th><th className="num">Operação</th><th className="num">ICMS desonerado</th><th className="num">Redução de base</th><th className="num">Benefício</th></tr></thead>
        <tbody>{ben.dado.linhas.map((l: any) => <tr key={l.cbenef + l.operacao}><td>{l.cbenef}</td><td>{l.operacao}</td><td>{l.csts.join(', ')}</td><td className="num">{l.documentos}</td>
          <td className="num">{brl(l.valor_operacao)}</td><td className="num">{brl(l.icms_desonerado)}</td><td className="num">{brl(l.reducao_base)}</td><td className="num"><b>{brl(l.beneficio)}</b></td></tr>)}</tbody></table>
        {ben.dado.linhas.length === 0 ? <div className="vazio">Nenhuma operação com cBenef no período (o código vem da classificação fiscal do NCM).</div> : <p>Total: <b>{brl(ben.dado.total_beneficio)}</b></p>}</div>}
    </>
  )
}

// ---- conciliações e malha -------------------------------------------------------------------------

export function ConciliacaoFiscal() {
  const [p, setP] = useState({ inicio: inicioMes(), fim: hoje() })
  const [aba, setAba] = useState<'estado' | 'contabil' | 'financeiro' | 'livros'>('estado')
  const q = `inicio=${p.inicio}&fim=${p.fim}`
  const estado = useDado<any>(aba === 'estado' ? `/fiscal/conciliacao/estado?${q}` : null)
  const contabil = useDado<any>(aba === 'contabil' ? `/fiscal/conciliacao/contabil?${q}` : null)
  const financeiro = useDado<any>(aba === 'financeiro' ? `/fiscal/conciliacao/financeiro?${q}` : null)
  const livros = useDado<any>(aba === 'livros' ? `/fiscal/conciliacao/livros?ano=${p.inicio.slice(0, 4)}&mes=${Number(p.inicio.slice(5, 7))}` : null)
  const erro = estado.erro || contabil.erro || financeiro.erro || livros.erro
  const Divergencias = ({ d }: { d: any }) => <>
    <p>{d.conciliados} documento(s) conciliado(s), {d.divergencias.length} divergência(s).</p>
    <div className="tabela"><table><thead><tr><th>Documento</th><th>Parceiro</th><th className="num">Valor</th><th>Divergência</th><th>Detalhe</th></tr></thead>
      <tbody>{d.divergencias.map((x: any, i: number) => <tr key={i}><td><Link to={x.link}>{x.tipo} {x.numero ?? x.movimento_id}</Link></td><td>{x.parceiro}</td><td className="num">{brl(x.valor)}</td>
        <td><Est e={x.tipo_divergencia} /></td><td>{x.mensagem}{x.contas && x.contas.map((c: any, j: number) => <div key={j} className="muted">conta {c.conta_id} {c.natureza}: esperado {brl(c.esperado)}, lançado {brl(c.lancado)}</div>)}</td></tr>)}</tbody></table></div></>
  return (
    <>
      <div className="topo"><h1>Conciliação fiscal</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="card form"><Periodo p={p} set={setP} /></div>
      <div className="abas">{([['estado', 'Estado integrado'], ['contabil', 'Fiscal × contábil'], ['financeiro', 'Fiscal × financeiro'], ['livros', 'Livros × apuração × XML']] as const).map(([k, n]) =>
        <button key={k} className={aba === k ? 'ativa' : ''} onClick={() => setAba(k)}>{n}</button>)}</div>
      {aba === 'estado' && estado.dado && <>
        <p>{Object.entries(estado.dado.resumo).map(([k, v]) => `${k}: ${v}`).join(' · ') || 'Nenhum documento no período.'}</p>
        <div className="tabela"><table><thead><tr><th>Documento</th><th>Operação</th><th>Fiscal</th><th>Financeiro</th><th>Contábil</th><th>Apuração</th><th>Estado</th><th>Pendências</th></tr></thead>
          <tbody>{estado.dado.documentos.map((d: any) => <tr key={d.movimento_id}><td><Link to={d.link}>{d.tipo} {d.numero ?? d.movimento_id}</Link><div className="muted">{d.parceiro} · {brl(d.valor)}</div></td>
            <td>{d.operacao}</td><td>{d.fiscal}</td><td><Est e={d.financeiro} /></td><td><Est e={d.contabil} /></td><td>{d.apuracao}</td><td><Est e={d.estado} /></td><td>{d.pendencias.join('; ')}</td></tr>)}</tbody></table></div></>}
      {aba === 'contabil' && contabil.dado && <><Divergencias d={contabil.dado} />
        <h3>Por campo</h3><table><thead><tr><th>Campo</th><th className="num">Fiscal</th><th className="num">Contábil</th><th className="num">Diferença</th></tr></thead>
          <tbody>{contabil.dado.por_campo.map((c: any) => <tr key={c.campo}><td>{c.campo}</td><td className="num">{brl(c.fiscal)}</td><td className="num">{brl(c.contabil)}</td><td className="num">{brl(c.diferenca)}</td></tr>)}</tbody></table></>}
      {aba === 'financeiro' && financeiro.dado && <Divergencias d={financeiro.dado} />}
      {aba === 'livros' && livros.dado && <>
        <div className={livros.dado.ok ? 'aviso' : 'erro'}>{livros.dado.ok ? 'Livros, apuração e XML conferem.' : 'Há diferenças entre livros, apuração e XML.'}</div>
        <table><thead><tr><th>Imposto</th><th>Lado</th><th className="num">Livro</th><th className="num">Apuração</th><th className="num">Diferença</th></tr></thead>
          <tbody>{livros.dado.comparacoes.map((c: any, i: number) => <tr key={i}><td>{c.imposto}</td><td>{c.lado}</td><td className="num">{brl(c.livro)}</td><td className="num">{brl(c.apuracao)}</td><td className="num">{brl(c.diferenca)}</td></tr>)}</tbody></table>
        {livros.dado.divergencias_xml.map((d: any) => <div key={d.movimento_id} className="aviso"><Link to={d.link}>{d.tipo} {d.numero}</Link>: {d.mensagem} — {Object.entries(d.diferencas).map(([k, v]) => `${k} ${brl(v as number)}`).join(', ')}</div>)}</>}
    </>
  )
}

export function MalhaFiscal() {
  const [p, setP] = useState({ inicio: inicioMes(), fim: hoje() })
  const malha = useDado<any>(`/fiscal/malha?inicio=${p.inicio}&fim=${p.fim}`)
  return (
    <>
      <div className="topo"><h1>Malha fiscal</h1><button onClick={malha.recarregar}>Atualizar</button></div>
      {malha.erro && <div className="erro">{malha.erro}</div>}
      <p className="muted">Os cruzamentos que o fisco faz com os seus dados: NF-e emitidas contra a filial e não escrituradas, entrada de nota cancelada pelo emitente,
        retenções sem EFD-Reinf, apurações vencidas em aberto, créditos indevidos e as divergências com a contabilidade e o financeiro, além da auditoria de documentos e regras.</p>
      <div className="card form"><Periodo p={p} set={setP} /></div>
      {malha.dado && <>
        <p><b>{malha.dado.total}</b> achado(s): {Object.entries(malha.dado.por_severidade).map(([k, v]) => `${k} ${v}`).join(' · ')}</p>
        <div className="tabela"><table><thead><tr><th>Severidade</th><th>Regra</th><th>Mensagem</th><th>Referência</th><th className="num">Valor</th></tr></thead>
          <tbody>{malha.dado.achados.map((a: any, i: number) => <tr key={i} className={a.severidade === 'ALTA' ? 'alerta' : ''}><td>{a.severidade}</td><td>{a.regra}</td><td>{a.mensagem}</td>
            <td>{a.link ? <Link to={a.link}>{a.referencia ?? 'abrir'}</Link> : a.referencia}</td><td className="num">{a.valor != null ? brl(a.valor) : ''}</td></tr>)}</tbody></table>
          {malha.dado.total === 0 && <div className="vazio">Nenhum achado no período.</div>}</div></>}
    </>
  )
}

// ---- fila de XML de entrada -----------------------------------------------------------------------

export function EntradasXml() {
  const [estado, setEstado] = useState('')
  const fila = useDado<any>(`/fiscal/entradas-xml${estado ? `?estado=${estado}` : ''}`)
  const regras = useDado<any[]>('/fiscal/regras-entrada')
  const produtos = useDado<any[]>('/cadastros/produtos?ativo=true').dado ?? []
  const tipos = (useDado<any[]>('/movimentos/tipos').dado ?? []).filter(t => t.efeito_fiscal === 'ENTRADA' && t.documento_terceiro)
  const condicoes = useDado<any[]>('/cadastros/condicoes-pagamento').dado ?? []
  const naturezas = useDado<any[]>('/cadastros/naturezas').dado ?? []
  const parceiros = (useDado<any[]>('/cadastros/parceiros?eh_fornecedor=true').dado ?? [])
  const [erro, setErro] = useState('')
  const [msg, setMsg] = useState('')
  const [aberta, setAberta] = useState<any | null>(null)
  const [regra, setRegra] = useState<any | null>(null)
  const [amarra, setAmarra] = useState<Record<string, string>>({})
  const [classif, setClassif] = useState<any>({})
  const recarregar = () => { fila.recarregar(); setAberta(null) }
  const enviar = (arquivo: File) => tentar(async () => {
    const f = new FormData(); f.append('arquivo', arquivo)
    const r: any = await api('/fiscal/entradas-xml', { method: 'POST', form: f })
    setMsg(`${r.recebidas.length} recebida(s)${r.ignoradas.length ? `; ${r.ignoradas.length} ignorada(s): ${r.ignoradas.map((i: any) => `${i.arquivo ?? ''} ${i.motivo}`).join(' | ')}` : ''}`)
  }, setErro, fila.recarregar)
  const acao = (caminho: string, body?: unknown) => tentar(async () => {
    const r: any = await api(caminho, body === undefined ? { method: 'POST' } : { body })
    setAberta(r.id ? r : null)
  }, setErro, fila.recarregar)
  return (
    <>
      <div className="topo"><h1>Entrada de XML</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <label className="botao">Enviar XML ou ZIP<input type="file" accept=".xml,.zip" style={{ display: 'none' }} onChange={e => { const a = e.target.files?.[0]; if (a) enviar(a); e.target.value = '' }} /></label>
          <button onClick={() => tentar(async () => { const r: any = await api('/fiscal/entradas-xml/dfe', { method: 'POST' }); setMsg(`${r.trazidas.length} trazida(s) da DF-e${r.ignoradas.length ? `, ${r.ignoradas.length} com problema` : ''}`) }, setErro, fila.recarregar)}>Trazer da DF-e</button>
          <button onClick={() => setRegra({ descricao: '', parceiro_id: '', cfop_origem: '', tipo_movimento_id: '', natureza_id: '', condicao_id: '', natureza_base_credito: '', escriturar_automatico: false, prioridade: 0, ativo: true })}>Nova regra</button></div></div>
      {(erro || fila.erro) && <div className="erro">{erro || fila.erro}</div>}{msg && <div className="aviso">{msg}</div>}
      <div className="abas">{['', 'RECEBIDA', 'CLASSIFICADA', 'ESCRITURADA', 'REJEITADA'].map(e => <button key={e} className={estado === e ? 'ativa' : ''} onClick={() => setEstado(e)}>
        {e || 'Todas'}{e && fila.dado?.resumo[e] ? ` (${fila.dado.resumo[e]})` : ''}</button>)}</div>
      <div className="tabela"><table><thead><tr><th>Emitente</th><th>Nota</th><th>Emissão</th><th className="num">Valor</th><th>Origem</th><th>Situação</th><th>Pendências</th><th></th></tr></thead>
        <tbody>{(fila.dado?.entradas ?? []).map((e: any) => <tr key={e.id}><td>{e.emitente_nome}<div className="muted">{e.emitente_cnpj}</div></td><td>{e.numero}/{e.serie}</td><td>{dataBR(e.emissao)}</td>
          <td className="num">{brl(e.valor)}</td><td>{e.origem}</td><td><Est e={e.estado} />{e.motivo && <div className="muted">{e.motivo}</div>}</td><td>{e.pendencias.map((p: any) => p.mensagem).join('; ')}</td>
          <td>{e.movimento_id ? <Link to={`/movimentos/${e.movimento_id}`}>Movimento</Link> : <button className="pequeno" onClick={() => { setAberta(e); setClassif({ tipo_movimento_id: e.classificacao.tipo_id ?? '', condicao_id: e.classificacao.condicao_id ?? '', natureza_id: e.classificacao.natureza_id ?? '' }) }}>Tratar</button>}</td></tr>)}</tbody></table>
        {fila.dado?.entradas.length === 0 && <div className="vazio">Nenhuma entrada na fila.</div>}</div>
      <h2>Regras de entrada</h2>
      <div className="tabela"><table><thead><tr><th>Descrição</th><th>Fornecedor</th><th>CFOP do emitente</th><th>Tipo</th><th>Nat. crédito</th><th>Automática</th><th>Prioridade</th><th></th></tr></thead>
        <tbody>{(regras.dado ?? []).map(r => <tr key={r.id} className={r.ativo ? '' : 'muted'}><td>{r.descricao}</td><td>{parceiros.find(p => p.id === r.parceiro_id)?.nome ?? 'Todos'}</td><td>{r.cfop_origem ?? 'qualquer'}</td>
          <td>{tipos.find(t => t.id === r.tipo_movimento_id)?.descricao ?? r.tipo_movimento_id}</td><td>{r.natureza_base_credito ?? 'pelo CFOP'}</td><td>{r.escriturar_automatico ? 'sim' : 'não'}</td><td>{r.prioridade}</td>
          <td><button className="pequeno" onClick={() => setRegra({ ...r, parceiro_id: r.parceiro_id ?? '', cfop_origem: r.cfop_origem ?? '', natureza_id: r.natureza_id ?? '', condicao_id: r.condicao_id ?? '', natureza_base_credito: r.natureza_base_credito ?? '' })}>Editar</button>
            <button className="pequeno" onClick={async () => (await confirmar('Excluir a regra? (usada, só desativa)')) && tentar(() => api(`/fiscal/regras-entrada/${r.id}`, { method: 'DELETE' }), setErro, regras.recarregar)}>Excluir</button></td></tr>)}</tbody></table></div>
      {aberta && <Modal titulo={`NF-e ${aberta.numero} de ${aberta.emitente_nome}`} onFechar={() => setAberta(null)}>
        <p className="muted">Chave {aberta.chave} · {brl(aberta.valor)} · regra: {aberta.classificacao.regra ?? 'nenhuma'}</p>
        {aberta.classificacao.aviso && <div className="aviso">{aberta.classificacao.aviso}</div>}
        <div className="form">
          <label className="span2">Tipo de movimento<select value={classif.tipo_movimento_id} onChange={e => setClassif({ ...classif, tipo_movimento_id: e.target.value })}><option value="">—</option>{tipos.map(t => <option key={t.id} value={t.id}>{t.codigo} {t.descricao}</option>)}</select></label>
          <label>Condição<select value={classif.condicao_id} onChange={e => setClassif({ ...classif, condicao_id: e.target.value })}><option value="">—</option>{condicoes.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
          <label>Natureza<select value={classif.natureza_id} onChange={e => setClassif({ ...classif, natureza_id: e.target.value })}><option value="">—</option>{naturezas.map(n => <option key={n.id} value={n.id}>{n.codigo} {n.descricao}</option>)}</select></label>
          <div className="botoes span4"><button onClick={() => acao(`/fiscal/entradas-xml/${aberta.id}/classificar`, { tipo_movimento_id: Number(classif.tipo_movimento_id) || null, condicao_id: Number(classif.condicao_id) || null, natureza_id: Number(classif.natureza_id) || null })}>Classificar</button></div>
        </div>
        {aberta.pendencias.length > 0 && <><h3>Pendências</h3>{aberta.pendencias.map((p: any, i: number) => <div key={i} className="card">{p.mensagem}
          {p.tipo === 'PRODUTO' && <div className="form"><label className="span3">Produto do ERP<select value={amarra[p.codigo_fornecedor] ?? ''} onChange={e => setAmarra({ ...amarra, [p.codigo_fornecedor]: e.target.value })}>
            <option value="">— {p.descricao} (NCM {p.ncm}) —</option>{produtos.map(x => <option key={x.id} value={x.id}>{x.codigo} {x.descricao}</option>)}</select></label>
            <div className="botoes"><button onClick={() => acao(`/fiscal/entradas-xml/${aberta.id}/amarrar`, { codigo_fornecedor: p.codigo_fornecedor, produto_id: Number(amarra[p.codigo_fornecedor]) })} disabled={!amarra[p.codigo_fornecedor]}>Amarrar</button></div></div>}
          {p.tipo === 'FORNECEDOR' && <div><Link to="/cadastros/parceiros">Cadastrar o fornecedor</Link> e classificar de novo.</div>}</div>)}</>}
        <div className="botoes">
          {aberta.estado === 'CLASSIFICADA' && <button className="primario" onClick={() => acao(`/fiscal/entradas-xml/${aberta.id}/escriturar`)}>Escriturar</button>}
          {aberta.estado === 'REJEITADA' ? <button onClick={() => acao(`/fiscal/entradas-xml/${aberta.id}/reabrir`)}>Reabrir</button>
            : <button onClick={async () => { const m = await pedirTexto('Motivo da rejeição:'); if (m) acao(`/fiscal/entradas-xml/${aberta.id}/rejeitar`, { motivo: m }) }}>Rejeitar</button>}
          <button onClick={() => tentar(async () => { const r: any = await api(`/fiscal/entradas-xml/${aberta.id}/xml`); const w = window.open(''); w?.document.write(`<pre>${r.xml.replace(/</g, '&lt;')}</pre>`) }, setErro)}>Ver XML</button></div>
      </Modal>}
      {regra && <Modal titulo={regra.id ? 'Editar regra de entrada' : 'Nova regra de entrada'} onFechar={() => setRegra(null)}><div className="form">
        <label className="span2">Descrição<input value={regra.descricao} onChange={e => setRegra({ ...regra, descricao: e.target.value })} /></label>
        <label className="span2">Fornecedor<select value={regra.parceiro_id} onChange={e => setRegra({ ...regra, parceiro_id: e.target.value })}><option value="">Todos</option>{parceiros.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
        <label>CFOP do emitente<input value={regra.cfop_origem} placeholder="qualquer" onChange={e => setRegra({ ...regra, cfop_origem: e.target.value })} /></label>
        <label className="span2">Tipo de movimento<select value={regra.tipo_movimento_id} onChange={e => setRegra({ ...regra, tipo_movimento_id: e.target.value })}><option value="">—</option>{tipos.map(t => <option key={t.id} value={t.id}>{t.codigo} {t.descricao}</option>)}</select></label>
        <label>Condição<select value={regra.condicao_id} onChange={e => setRegra({ ...regra, condicao_id: e.target.value })}><option value="">—</option>{condicoes.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
        <label>Natureza financeira<select value={regra.natureza_id} onChange={e => setRegra({ ...regra, natureza_id: e.target.value })}><option value="">—</option>{naturezas.map(n => <option key={n.id} value={n.id}>{n.codigo} {n.descricao}</option>)}</select></label>
        <label className="span2">Natureza da base de crédito<select value={regra.natureza_base_credito} onChange={e => setRegra({ ...regra, natureza_base_credito: e.target.value })}><option value="">Pelo CFOP</option>{NATUREZAS.map(([v, n]) => <option key={v} value={v}>{v} {n}</option>)}</select></label>
        <label>Prioridade<input type="number" value={regra.prioridade} onChange={e => setRegra({ ...regra, prioridade: Number(e.target.value) })} /></label>
        <label className="check"><input type="checkbox" checked={regra.escriturar_automatico} onChange={e => setRegra({ ...regra, escriturar_automatico: e.target.checked })} /> Escriturar sozinha quando não houver pendência</label>
        <label className="check"><input type="checkbox" checked={regra.ativo} onChange={e => setRegra({ ...regra, ativo: e.target.checked })} /> Ativa</label>
        <div className="botoes span4"><button className="primario" onClick={() => tentar(() => {
          const body = { ...regra, parceiro_id: Number(regra.parceiro_id) || null, cfop_origem: regra.cfop_origem || null, tipo_movimento_id: Number(regra.tipo_movimento_id),
            natureza_id: Number(regra.natureza_id) || null, condicao_id: Number(regra.condicao_id) || null, natureza_base_credito: regra.natureza_base_credito || null }
          return regra.id ? api(`/fiscal/regras-entrada/${regra.id}`, { method: 'PUT', body }) : api('/fiscal/regras-entrada', { body })
        }, setErro, () => { setRegra(null); regras.recarregar(); recarregar() })}>Salvar</button></div></div></Modal>}
    </>
  )
}

// ---- obrigações acessórias ------------------------------------------------------------------------

const SITUACAO_CLASSE: Record<string, string> = { ENTREGUE: 'FATURADO', ENTREGUE_ATRASO: 'ABERTO', VENCIDA: 'CANCELADO', VENCE_HOJE: 'CANCELADO', A_ENTREGAR: 'ABERTO' }

export function ObrigacoesAcessorias() {
  const [p, setP] = useState({ inicio: inicioMes(), fim: new Date(Date.now() + 90 * 864e5).toISOString().slice(0, 10) })
  const lista = useDado<any[]>('/fiscal/obrigacoes-acessorias')
  const cal = useDado<any[]>(`/fiscal/obrigacoes-acessorias/calendario?inicio=${p.inicio}&fim=${p.fim}`)
  const [erro, setErro] = useState('')
  const [edit, setEdit] = useState<any | null>(null)
  const [entrega, setEntrega] = useState<any | null>(null)
  const recarregar = () => { lista.recarregar(); cal.recarregar() }
  return (
    <>
      <div className="topo"><h1>Obrigações acessórias</h1>
        <button className="primario" onClick={() => setEdit({ codigo: '', descricao: '', esfera: 'FEDERAL', periodicidade: 'MENSAL', dia_vencimento: 15, meses_apos: 1, mes_vencimento: '', ativo: true })}>Nova obrigação</button></div>
      {(erro || cal.erro) && <div className="erro">{erro || cal.erro}</div>}
      <p className="muted">O prazo cai no dia de vencimento do mês "competência + meses após" (EFD-Contribuições: dia 10, 2 meses após); a anual vence no mês informado do
        ano seguinte. Obrigação vencida sem entrega aparece na malha fiscal.</p>
      <div className="card form"><Periodo p={p} set={setP} /></div>
      <div className="tabela"><table><thead><tr><th>Prazo</th><th>Obrigação</th><th>Competência</th><th>Situação</th><th>Entrega</th><th /></tr></thead>
        <tbody>{(cal.dado ?? []).map(c => <tr key={`${c.obrigacao_id}-${c.competencia}`} className={c.situacao === 'VENCIDA' ? 'alerta' : ''}>
          <td>{dataBR(c.prazo)}{!c.entregue_em && c.dias_para_prazo >= 0 && <div className="muted">em {c.dias_para_prazo} dia(s)</div>}</td><td>{c.codigo} — {c.descricao}</td><td>{c.competencia}</td>
          <td><span className={`status ${SITUACAO_CLASSE[c.situacao]}`}>{rotuloCodigo(c.situacao)}</span></td>
          <td>{c.entregue_em ? `${dataBR(c.entregue_em)}${c.recibo ? ` · recibo ${c.recibo}` : ''}` : '—'}</td>
          <td>{!c.entregue_em && <button className="pequeno" onClick={() => setEntrega({ id: c.obrigacao_id, codigo: c.codigo, competencia: c.competencia, entregue_em: hoje(), recibo: '', observacao: '' })}>Registrar entrega</button>}</td></tr>)}</tbody></table>
        {cal.dado?.length === 0 && <div className="vazio">Nenhum prazo no período.</div>}</div>
      <h2>Cadastro</h2>
      <div className="tabela"><table><thead><tr><th>Código</th><th>Descrição</th><th>Esfera</th><th>Periodicidade</th><th>Prazo</th><th /></tr></thead>
        <tbody>{(lista.dado ?? []).map(o => <tr key={o.id} className={o.ativo ? '' : 'muted'}><td>{o.codigo}</td><td>{o.descricao}</td><td>{o.esfera}</td><td>{o.periodicidade}</td>
          <td>dia {o.dia_vencimento}{o.periodicidade === 'ANUAL' ? ` de ${o.mes_vencimento}` : `, ${o.meses_apos} mês(es) após`}</td>
          <td><button className="pequeno" onClick={() => setEdit({ ...o, mes_vencimento: o.mes_vencimento ?? '' })}>Editar</button></td></tr>)}</tbody></table></div>
      {edit && <Modal titulo={edit.id ? `Obrigação ${edit.codigo}` : 'Nova obrigação'} onFechar={() => setEdit(null)}><div className="form">
        <label>Código<input value={edit.codigo} disabled={!!edit.id} onChange={e => setEdit({ ...edit, codigo: e.target.value })} /></label>
        <label className="span3">Descrição<input value={edit.descricao} onChange={e => setEdit({ ...edit, descricao: e.target.value })} /></label>
        <label>Esfera<select value={edit.esfera} onChange={e => setEdit({ ...edit, esfera: e.target.value })}><option>FEDERAL</option><option>ESTADUAL</option><option>MUNICIPAL</option></select></label>
        <label>Periodicidade<select value={edit.periodicidade} onChange={e => setEdit({ ...edit, periodicidade: e.target.value })}><option>MENSAL</option><option>TRIMESTRAL</option><option>ANUAL</option></select></label>
        <label>Dia do prazo<input type="number" min={1} max={31} value={edit.dia_vencimento} onChange={e => setEdit({ ...edit, dia_vencimento: e.target.value })} /></label>
        {edit.periodicidade === 'ANUAL' ? <label>Mês do prazo<input type="number" min={1} max={12} value={edit.mes_vencimento} onChange={e => setEdit({ ...edit, mes_vencimento: e.target.value })} /></label>
          : <label>Meses após a competência<input type="number" min={0} max={12} value={edit.meses_apos} onChange={e => setEdit({ ...edit, meses_apos: e.target.value })} /></label>}
        <label className="check"><input type="checkbox" checked={edit.ativo} onChange={e => setEdit({ ...edit, ativo: e.target.checked })} /> Ativa</label>
        <div className="botoes span4"><button className="primario" onClick={() => tentar(() => {
          const body = { ...edit, dia_vencimento: Number(edit.dia_vencimento), meses_apos: Number(edit.meses_apos), mes_vencimento: Number(edit.mes_vencimento) || null, responsavel_id: edit.responsavel_id ?? null }
          return edit.id ? api(`/fiscal/obrigacoes-acessorias/${edit.id}`, { method: 'PUT', body }) : api('/fiscal/obrigacoes-acessorias', { body })
        }, setErro, () => { setEdit(null); recarregar() })}>Salvar</button></div></div></Modal>}
      {entrega && <Modal titulo={`Entrega ${entrega.codigo} ${entrega.competencia}`} onFechar={() => setEntrega(null)} estreito><div className="form">
        <label>Entregue em<input type="date" value={entrega.entregue_em} onChange={e => setEntrega({ ...entrega, entregue_em: e.target.value })} /></label>
        <label className="span3">Recibo<input value={entrega.recibo} onChange={e => setEntrega({ ...entrega, recibo: e.target.value })} /></label>
        <label className="span4">Observação<input value={entrega.observacao} onChange={e => setEntrega({ ...entrega, observacao: e.target.value })} /></label>
        <div className="botoes span4"><button className="primario" onClick={() => tentar(() => api(`/fiscal/obrigacoes-acessorias/${entrega.id}/entregas`, { body: {
          competencia: entrega.competencia, entregue_em: entrega.entregue_em, recibo: entrega.recibo || null, observacao: entrega.observacao || null } }), setErro, () => { setEntrega(null); recarregar() })}>Registrar</button></div></div></Modal>}
    </>
  )
}

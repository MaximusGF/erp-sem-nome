import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje, inicioMes } from '../api'
import Modal from '../components/Modal'

const anoAtual = Number(hoje().slice(0, 4))
const mesAtual = Number(hoje().slice(5, 7))

function Competencia({ valor, onChange }: { valor: { ano: number; mes: number }; onChange: (v: { ano: number; mes: number }) => void }) {
  return (
    <>
      <label>Mês<select value={valor.mes} onChange={e => onChange({ ...valor, mes: Number(e.target.value) })}>
        {Array.from({ length: 12 }, (_, i) => <option key={i + 1} value={i + 1}>{String(i + 1).padStart(2, '0')}</option>)}</select></label>
      <label>Ano<input type="number" style={{ width: 90 }} value={valor.ano} onChange={e => onChange({ ...valor, ano: Number(e.target.value) })} /></label>
    </>
  )
}

export function Livros() {
  const [filtro, setFiltro] = useState({ operacao: 'SAIDA', inicio: inicioMes(), fim: hoje() })
  const [livro, setLivro] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => {
    api(`/fiscal/livro/${filtro.operacao}?inicio=${filtro.inicio}&fim=${filtro.fim}`).then(setLivro).catch(e => setErro(e.message))
  }, [filtro])
  const cols = ['valor_contabil', 'bc_icms', 'icms', 'isentas', 'outras', 'ipi', 'icms_st']
  const nomes = ['Valor contábil', 'BC ICMS', 'ICMS', 'Isentas', 'Outras', 'IPI', 'ICMS-ST']
  return (
    <>
      <div className="topo"><h1>Livros fiscais</h1></div>
      <div className="filtros">
        <label>Livro<select value={filtro.operacao} onChange={e => setFiltro({ ...filtro, operacao: e.target.value })}>
          <option value="SAIDA">Registro de Saídas</option><option value="ENTRADA">Registro de Entradas</option></select></label>
        <label>De<input type="date" value={filtro.inicio} onChange={e => setFiltro({ ...filtro, inicio: e.target.value })} /></label>
        <label>Até<input type="date" value={filtro.fim} onChange={e => setFiltro({ ...filtro, fim: e.target.value })} /></label>
      </div>
      {erro && <div className="erro">{erro}</div>}
      {livro && (
        <>
          <div className="tabela"><table>
            <thead><tr><th>Data</th><th>Espécie</th><th>Série/Nº</th><th>Participante</th><th>UF</th><th>CFOP</th><th className="num">Alíq.</th>
              {nomes.map(n => <th key={n} className="num">{n}</th>)}</tr></thead>
            <tbody>{livro.linhas.map((l: any, i: number) => (
              <tr key={i} style={l.cancelado ? { textDecoration: 'line-through', opacity: 0.6 } : undefined}>
                <td>{dataBR(l.data)}</td><td>{l.especie}</td><td>{l.serie}/{l.numero}</td><td>{l.parceiro}</td><td>{l.uf}</td>
                <td>{l.cfop}</td><td className="num">{l.aliquota}</td>{cols.map(c => <td key={c} className="num">{brl(l[c])}</td>)}
              </tr>
            ))}</tbody>
          </table>{livro.linhas.length === 0 && <div className="vazio">Nenhum documento no período.</div>}</div>
          <h2 style={{ marginTop: 20 }}>Resumo por CFOP</h2>
          <div className="tabela"><table>
            <thead><tr><th>CFOP</th>{nomes.map(n => <th key={n} className="num">{n}</th>)}</tr></thead>
            <tbody>{livro.resumo_cfop.map((r: any) => (
              <tr key={r.cfop}><td>{r.cfop}</td>{cols.map(c => <td key={c} className="num">{brl(r[c])}</td>)}</tr>
            ))}</tbody>
          </table></div>
        </>
      )}
    </>
  )
}

export function Apuracao() {
  const [comp, setComp] = useState({ ano: anoAtual, mes: mesAtual })
  const [imposto, setImposto] = useState('ICMS')
  const [ap, setAp] = useState<any | null>(null)
  const [ajustes, setAjustes] = useState<any[]>([])
  const [novoAjuste, setNovoAjuste] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    setErro('')
    api(`/fiscal/apuracao/${imposto}?ano=${comp.ano}&mes=${comp.mes}`).then(setAp).catch(e => setErro(e.message))
    api(`/fiscal/ajustes?ano=${comp.ano}&mes=${comp.mes}`).then(a => setAjustes(a.filter((x: any) => x.imposto === imposto)))
  }, [imposto, comp])
  useEffect(() => { carregar() }, [carregar])
  const acao = async (nome: string) => {
    try { setAp(await api(`/fiscal/apuracao/${imposto}/${nome}?ano=${comp.ano}&mes=${comp.mes}`, { method: 'POST' })) }
    catch (e: any) { setErro(e.message) }
  }
  const salvarAjuste = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await api('/fiscal/ajustes', { body: { ...novoAjuste, imposto, ano: comp.ano, mes: comp.mes, valor: Number(novoAjuste.valor) } })
      setNovoAjuste(null); carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const linhas: [string, string][] = [['Débitos (saídas)', 'debitos'], ['Ajustes a débito', 'ajustes_debito'], ['Créditos (entradas)', 'creditos'],
    ['Ajustes a crédito', 'ajustes_credito'], ['Saldo credor do mês anterior', 'saldo_credor_anterior'], ['Deduções', 'deducoes'],
    ['Imposto a recolher', 'a_recolher'], ['Saldo credor a transportar', 'saldo_credor_transportar']]
  return (
    <>
      <div className="topo"><h1>Apuração de impostos</h1></div>
      <div className="filtros">
        <label>Imposto<select value={imposto} onChange={e => setImposto(e.target.value)}>
          {['ICMS', 'ICMS_ST', 'IPI', 'PIS', 'COFINS'].map(i => <option key={i}>{i}</option>)}</select></label>
        <Competencia valor={comp} onChange={setComp} />
      </div>
      {erro && <div className="erro">{erro}</div>}
      {ap && (
        <div className="card" style={{ maxWidth: 560 }}>
          {ap.avisos.map((a: string) => <div key={a} className="aviso">{a}</div>)}
          <table><tbody>{linhas.map(([rotulo, k]) => (
            <tr key={k}><td>{rotulo}</td><td className="num">{k === 'a_recolher' ? <strong>{brl(ap[k])}</strong> : brl(ap[k])}</td></tr>
          ))}</tbody></table>
          <div className="botoes">
            <span className={`status ${ap.fechada ? 'BAIXADO' : 'ABERTO'}`}>{ap.fechada ? 'FECHADA' : 'ABERTA'}</span>
            {!ap.fechada && <button onClick={() => setNovoAjuste({ tipo: 'OUTROS_CREDITOS', valor: '', descricao: '' })}>Novo ajuste</button>}
            {ap.fechada ? <button onClick={() => acao('reabrir')}>Reabrir</button>
              : <button className="primario" onClick={() => acao('fechar')}>Fechar apuração</button>}
          </div>
        </div>
      )}
      {ajustes.length > 0 && (
        <div className="tabela" style={{ marginTop: 16, maxWidth: 760 }}><table>
          <thead><tr><th>Ajuste</th><th>Descrição</th><th className="num">Valor</th><th /></tr></thead>
          <tbody>{ajustes.map(a => (
            <tr key={a.id}><td>{a.tipo}</td><td>{a.descricao}</td><td className="num">{brl(a.valor)}</td>
              <td className="acoes"><button className="pequeno perigo" onClick={() => api(`/fiscal/ajustes/${a.id}`, { method: 'DELETE' }).then(carregar).catch(e => setErro(e.message))}>Excluir</button></td></tr>
          ))}</tbody>
        </table></div>
      )}
      {novoAjuste && (
        <Modal estreito titulo={`Ajuste de ${imposto}`} onFechar={() => setNovoAjuste(null)}>
          <form onSubmit={salvarAjuste} className="form">
            <label className="span4">Tipo<select value={novoAjuste.tipo} onChange={e => setNovoAjuste({ ...novoAjuste, tipo: e.target.value })}>
              <option value="OUTROS_CREDITOS">Outros créditos</option><option value="OUTROS_DEBITOS">Outros débitos</option>
              <option value="ESTORNO_CREDITO">Estorno de crédito</option><option value="ESTORNO_DEBITO">Estorno de débito</option>
              <option value="DEDUCAO">Dedução</option></select></label>
            <label className="span4">Valor<input type="number" step="0.01" min="0.01" required value={novoAjuste.valor} onChange={e => setNovoAjuste({ ...novoAjuste, valor: e.target.value })} /></label>
            <label className="span4">Descrição<input required minLength={3} value={novoAjuste.descricao} onChange={e => setNovoAjuste({ ...novoAjuste, descricao: e.target.value })} /></label>
            <div className="span4 botoes"><button type="button" onClick={() => setNovoAjuste(null)}>Cancelar</button><button className="primario">Salvar</button></div>
          </form>
        </Modal>
      )}
    </>
  )
}

export function Difal() {
  const [comp, setComp] = useState({ ano: anoAtual, mes: mesAtual })
  const [linhas, setLinhas] = useState<any[]>([])
  useEffect(() => { api(`/fiscal/difal?ano=${comp.ano}&mes=${comp.mes}`).then(setLinhas) }, [comp])
  return (
    <>
      <div className="topo"><h1>DIFAL a recolher por UF de destino</h1></div>
      <div className="filtros"><Competencia valor={comp} onChange={setComp} /></div>
      <div className="tabela" style={{ maxWidth: 560 }}><table>
        <thead><tr><th>UF</th><th className="num">DIFAL</th><th className="num">FCP</th></tr></thead>
        <tbody>{linhas.map(l => <tr key={l.uf}><td>{l.uf}</td><td className="num">{brl(l.difal)}</td><td className="num">{brl(l.fcp)}</td></tr>)}</tbody>
      </table>{linhas.length === 0 && <div className="vazio">Sem vendas interestaduais a não contribuintes.</div>}</div>
    </>
  )
}

export function AliquotasUF() {
  const [linhas, setLinhas] = useState<any[]>([])
  const [editando, setEditando] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = () => api('/fiscal/aliquotas-uf').then(setLinhas)
  useEffect(() => { carregar() }, [])
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await api('/fiscal/aliquotas-uf', { method: 'PUT', body: { ...editando, aliquota_interna: Number(editando.aliquota_interna), fcp: Number(editando.fcp || 0) } })
      setEditando(null); carregar()
    } catch (e: any) { setErro(e.message) }
  }
  return (
    <>
      <div className="topo"><h1>Alíquotas internas de ICMS por UF</h1>
        <button className="primario" onClick={() => setEditando({ uf: '', aliquota_interna: '', fcp: 0, difal_base_dupla: true })}>Nova UF</button></div>
      <p className="muted">Alíquota modal interna de cada estado (usada nas operações internas, no ICMS-ST e no DIFAL). Confira a legislação vigente de cada UF.</p>
      <div className="tabela" style={{ maxWidth: 640 }}><table>
        <thead><tr><th>UF</th><th className="num">Alíquota interna</th><th className="num">FCP</th><th>DIFAL</th></tr></thead>
        <tbody>{linhas.map(l => (
          <tr key={l.uf} className="clicavel" onClick={() => setEditando({ ...l })}><td>{l.uf}</td><td className="num">{l.aliquota_interna}%</td>
            <td className="num">{l.fcp}%</td><td>{l.difal_base_dupla ? 'Base dupla' : 'Base única'}</td></tr>
        ))}</tbody>
      </table></div>
      {editando && (
        <Modal estreito titulo="Alíquota da UF" onFechar={() => setEditando(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={salvar} className="form">
            <label className="span2">UF<input required maxLength={2} value={editando.uf} onChange={e => setEditando({ ...editando, uf: e.target.value.toUpperCase() })} /></label>
            <label className="span2">Alíquota interna %<input type="number" step="0.01" required value={editando.aliquota_interna} onChange={e => setEditando({ ...editando, aliquota_interna: e.target.value })} /></label>
            <label className="span2">FCP %<input type="number" step="0.01" value={editando.fcp} onChange={e => setEditando({ ...editando, fcp: e.target.value })} /></label>
            <label className="span2 check"><input type="checkbox" checked={editando.difal_base_dupla} onChange={e => setEditando({ ...editando, difal_base_dupla: e.target.checked })} />DIFAL base dupla</label>
            <div className="span4 botoes"><button type="button" onClick={() => setEditando(null)}>Cancelar</button><button className="primario">Salvar</button></div>
          </form>
        </Modal>
      )}
    </>
  )
}

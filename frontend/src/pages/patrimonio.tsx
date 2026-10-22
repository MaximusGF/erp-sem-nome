import { useEffect, useState } from 'react'
import { api, brl, dataBR, hoje, MESES } from '../api'
import Cadastro from '../components/Cadastro'
import Modal from '../components/Modal'

export function Bens() {
  const [baixando, setBaixando] = useState<any | null>(null)
  const [resultado, setResultado] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [chave, setChave] = useState(0)
  const baixar = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      setResultado(await api(`/patrimonio/bens/${baixando.id}/baixar`, { body: { data: baixando.data, valor_venda: Number(baixando.valor_venda || 0), motivo: baixando.motivo } }))
      setChave(k => k + 1)
    } catch (e: any) { setErro(e.message) }
  }
  return (
    <>
      <Cadastro key={chave} titulo="Bens patrimoniais" endpoint="/patrimonio/bens" semBusca somenteLeitura={r => r.status === 'BAIXADO'}
        padrao={{ data_aquisicao: hoje(), valor_residual: 0 }}
        colunas={[{ key: 'plaqueta', label: 'Plaqueta' }, { key: 'descricao', label: 'Descrição' }, { key: 'grupo_id', label: 'Grupo' },
          { key: 'data_aquisicao', label: 'Aquisição', formato: dataBR }, { key: 'valor_aquisicao', label: 'Valor', num: true, formato: brl },
          { key: 'depreciacao_acumulada', label: 'Depr. acumulada', num: true, formato: brl },
          { key: 'valor_contabil', label: 'Valor contábil', num: true, formato: brl }, { key: 'status', label: 'Situação' }]}
        campos={[{ key: 'plaqueta', label: 'Plaqueta', obrigatorio: true, span: 1 }, { key: 'descricao', label: 'Descrição', obrigatorio: true, span: 3 },
          { key: 'grupo_id', label: 'Grupo', obrigatorio: true, fonte: { endpoint: '/patrimonio/grupos', rotulo: x => `${x.codigo} - ${x.descricao} (${x.taxa_anual}% a.a.)` } },
          { key: 'data_aquisicao', label: 'Aquisição', tipo: 'date', obrigatorio: true, span: 1 },
          { key: 'data_inicio_depreciacao', label: 'Início da depreciação', tipo: 'date', span: 1 },
          { key: 'valor_aquisicao', label: 'Valor de aquisição', tipo: 'number', obrigatorio: true, span: 1 },
          { key: 'valor_residual', label: 'Valor residual', tipo: 'number', span: 1 },
          { key: 'taxa_anual', label: 'Taxa anual % (vazio = do grupo)', tipo: 'number', span: 2 },
          { key: 'fornecedor_id', label: 'Fornecedor', fonte: { endpoint: '/cadastros/parceiros?eh_fornecedor=true', rotulo: x => x.nome } },
          { key: 'numero_nota', label: 'Nº da nota', span: 1 },
          { key: 'centro_custo_id', label: 'Centro de custo', span: 1, fonte: { endpoint: '/contabil/centros-custo', rotulo: x => `${x.codigo} - ${x.descricao}` } },
          { key: 'localizacao', label: 'Localização' }]}
        acoes={r => r.status === 'ATIVO' && <button className="pequeno" onClick={() => {
          setErro(''); setResultado(null); setBaixando({ id: r.id, plaqueta: r.plaqueta, data: hoje(), valor_venda: 0, motivo: '' })
        }}>Baixar</button>} />
      {baixando && (
        <Modal estreito titulo={`Baixa do bem ${baixando.plaqueta}`} onFechar={() => setBaixando(null)}>
          {erro && <div className="erro">{erro}</div>}
          {resultado ? (
            <>
              <p>Valor contábil: <strong>{brl(resultado.valor_contabil)}</strong> · Depreciação acumulada: {brl(resultado.depreciacao_acumulada)}</p>
              <p>Resultado na alienação: <strong className={resultado.resultado < 0 ? 'debito' : 'credito'}>{brl(resultado.resultado)}</strong></p>
              <div className="botoes"><button onClick={() => setBaixando(null)}>Fechar</button></div>
            </>
          ) : (
            <form onSubmit={baixar} className="form">
              <label className="span2">Data<input type="date" required value={baixando.data} onChange={e => setBaixando({ ...baixando, data: e.target.value })} /></label>
              <label className="span2">Valor de venda<input type="number" step="0.01" min="0" value={baixando.valor_venda} onChange={e => setBaixando({ ...baixando, valor_venda: e.target.value })} /></label>
              <label className="span4">Motivo<input required minLength={3} value={baixando.motivo} onChange={e => setBaixando({ ...baixando, motivo: e.target.value })} /></label>
              <div className="span4 botoes"><button type="button" onClick={() => setBaixando(null)}>Cancelar</button><button className="perigo">Confirmar baixa</button></div>
            </form>
          )}
        </Modal>
      )}
    </>
  )
}

export function Depreciacao() {
  const [calculos, setCalculos] = useState<any[]>([])
  const [comp, setComp] = useState({ ano: Number(hoje().slice(0, 4)), mes: Number(hoje().slice(5, 7)) })
  const [erro, setErro] = useState('')
  const carregar = () => api('/patrimonio/calculos').then(setCalculos)
  useEffect(() => { carregar() }, [])
  const calcular = async () => {
    setErro('')
    try { await api('/patrimonio/calculos', { body: comp }); carregar() } catch (e: any) { setErro(e.message) }
  }
  const estornar = async () => {
    if (!confirm('Estornar o último cálculo de depreciação?')) return
    try { await api('/patrimonio/calculos/estornar-ultimo', { method: 'POST' }); carregar() } catch (e: any) { setErro(e.message) }
  }
  return (
    <>
      <div className="topo"><h1>Cálculo de depreciação</h1></div>
      <p className="muted">Depreciação linear mensal, pro rata nos dias do primeiro mês, calculada em sequência mês a mês.</p>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros">
        <label>Mês<select value={comp.mes} onChange={e => setComp({ ...comp, mes: Number(e.target.value) })}>
          {MESES.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}</select></label>
        <label>Ano<input type="number" style={{ width: 90 }} value={comp.ano} onChange={e => setComp({ ...comp, ano: Number(e.target.value) })} /></label>
        <button className="primario" onClick={calcular}>Calcular</button>
        {calculos.length > 0 && <button className="perigo" onClick={estornar}>Estornar último</button>}
      </div>
      <div className="tabela" style={{ maxWidth: 520 }}><table>
        <thead><tr><th>Competência</th><th className="num">Depreciação</th></tr></thead>
        <tbody>{calculos.map(c => <tr key={c.id}><td>{MESES[c.mes - 1]}/{c.ano}</td><td className="num">{brl(c.valor_total)}</td></tr>)}</tbody>
      </table>{calculos.length === 0 && <div className="vazio">Nenhum cálculo.</div>}</div>
    </>
  )
}

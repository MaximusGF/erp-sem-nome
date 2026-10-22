import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, brl, dataBR, hoje } from '../api'

type Props = { classe: 'COMPRA' | 'VENDA' | 'ESTOQUE'; titulo: string }

export const STATUS = ['ABERTO', 'APROVADO', 'CONCLUIDO', 'ATENDIDO_PARCIAL', 'ATENDIDO', 'ENCERRADO', 'CANCELADO']

export default function Movimentos({ classe, titulo }: Props) {
  const navigate = useNavigate()
  const [tipos, setTipos] = useState<any[]>([])
  const [linhas, setLinhas] = useState<any[]>([])
  const [filtro, setFiltro] = useState({ tipo_id: '', status: '', q: '', de: hoje(-60), ate: hoje() })
  const [erro, setErro] = useState('')

  useEffect(() => { api(`/movimentos/tipos?classe=${classe}`).then(setTipos) }, [classe])
  useEffect(() => {
    const qs = new URLSearchParams({ classe })
    Object.entries(filtro).forEach(([k, v]) => { if (v) qs.set(k, v) })
    api(`/movimentos?${qs}`).then(setLinhas).catch(e => setErro(e.message))
  }, [classe, filtro])

  const novos = tipos.filter(t => t.ativo && !t.devolucao)
  return (
    <>
      <div className="topo">
        <h1>{titulo}</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          {novos.map(t => (
            <button key={t.id} className={t.tipo_destino_id || classe === 'ESTOQUE' ? 'primario' : ''}
              onClick={() => navigate(`/movimentos/novo?tipo=${t.id}`)}>+ {t.descricao}</button>
          ))}
        </div>
      </div>
      <div className="filtros">
        <label>Tipo
          <select value={filtro.tipo_id} onChange={e => setFiltro({ ...filtro, tipo_id: e.target.value })}>
            <option value="">Todos</option>{tipos.map(t => <option key={t.id} value={t.id}>{t.codigo} - {t.descricao}</option>)}
          </select>
        </label>
        <label>Status
          <select value={filtro.status} onChange={e => setFiltro({ ...filtro, status: e.target.value })}>
            <option value="">Todos</option>{STATUS.map(s => <option key={s}>{s}</option>)}
          </select>
        </label>
        <label>Emissão de<input type="date" value={filtro.de} onChange={e => setFiltro({ ...filtro, de: e.target.value })} /></label>
        <label>até<input type="date" value={filtro.ate} onChange={e => setFiltro({ ...filtro, ate: e.target.value })} /></label>
        <label>Busca<input placeholder="Número, parceiro, CNPJ, chave…" value={filtro.q} onChange={e => setFiltro({ ...filtro, q: e.target.value })} /></label>
      </div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela">
        <table>
          <thead>
            <tr><th>Tipo</th><th>Número</th><th>Emissão</th><th>Parceiro</th><th>Status</th>
              <th className="num">ICMS</th><th className="num">Total</th></tr>
          </thead>
          <tbody>
            {linhas.map(m => (
              <tr key={m.id} className="clicavel" onClick={() => navigate(`/movimentos/${m.id}`)}>
                <td>{m.tipo_codigo} {m.tipo_descricao}</td>
                <td>{m.numero ?? '—'}{m.serie ? `/${m.serie}` : ''}</td>
                <td>{dataBR(m.data_emissao)}</td>
                <td>{m.parceiro_nome}</td>
                <td><span className={`status ${m.status}`}>{m.status.replace('_', ' ')}</span></td>
                <td className="num">{brl(m.valor_icms)}</td>
                <td className="num">{brl(m.valor_total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {linhas.length === 0 && <div className="vazio">Nenhum documento no período.</div>}
      </div>
    </>
  )
}

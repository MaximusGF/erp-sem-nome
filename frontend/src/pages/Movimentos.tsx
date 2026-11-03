import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, brl, dataBR, hoje } from '../api'
import { Carregando } from '../components/Casca'
import MenuAcoes from '../components/MenuAcoes'
import { rotuloStatus } from './movimentos_rotulos'

type Props = { classe: 'COMPRA' | 'VENDA' | 'ESTOQUE'; titulo: string }

export const STATUS = ['ABERTO', 'APROVADO', 'CONCLUIDO', 'ATENDIDO_PARCIAL', 'ATENDIDO', 'ENCERRADO', 'CANCELADO']

const SUBTITULO: Record<Props['classe'], string> = {
  VENDA: 'Pedidos de venda, notas fiscais e consignações. Clique em um documento para ver o andamento e as próximas ações.',
  COMPRA: 'Pedidos de compra, notas de entrada e consignações. Clique em um documento para ver o andamento e as próximas ações.',
  ESTOQUE: 'Ajustes de entrada e saída e transferências entre locais.',
}

export default function Movimentos({ classe, titulo }: Props) {
  const navigate = useNavigate()
  const [tipos, setTipos] = useState<any[]>([])
  const [linhas, setLinhas] = useState<any[] | null>(null)
  const [filtro, setFiltro] = useState({ tipo_id: '', status: '', q: '', de: hoje(-60), ate: hoje() })
  const [termo, setTermo] = useState('')
  const [erro, setErro] = useState('')

  useEffect(() => { api(`/movimentos/tipos?classe=${classe}`).then(setTipos) }, [classe])
  // a busca espera a pessoa parar de digitar antes de consultar
  useEffect(() => {
    const t = setTimeout(() => setFiltro(f => (f.q === termo ? f : { ...f, q: termo })), 300)
    return () => clearTimeout(t)
  }, [termo])
  useEffect(() => {
    const qs = new URLSearchParams({ classe })
    Object.entries(filtro).forEach(([k, v]) => { if (v) qs.set(k, v) })
    api(`/movimentos?${qs}`).then(setLinhas).catch(e => setErro(e.message))
  }, [classe, filtro])

  const novos = tipos.filter(t => t.ativo && !t.devolucao)
  // o documento do dia a dia (pedido; no estoque, todos) fica à mostra; os demais tipos vão para o menu "Outro documento"
  const principais = novos.filter(t => t.tipo_destino_id || classe === 'ESTOQUE')
  const outros = novos.filter(t => !(t.tipo_destino_id || classe === 'ESTOQUE'))
  const abrirNovo = (t: any) => navigate(`/movimentos/novo?tipo=${t.id}`)

  return (
    <>
      <div className="topo">
        <div>
          <h1>{titulo}</h1>
          <p className="muted" style={{ margin: '4px 0 0' }}>{SUBTITULO[classe]}</p>
        </div>
        <div className="botoes" style={{ marginTop: 0 }}>
          {outros.length === 1 && <button onClick={() => abrirNovo(outros[0])}>+ {outros[0].descricao}</button>}
          {outros.length > 1 && <MenuAcoes rotulo="+ Outro documento" itens={outros.map(t => ({ rotulo: t.descricao, acao: () => abrirNovo(t) }))} />}
          {principais.map(t => (
            <button key={t.id} className="primario" onClick={() => abrirNovo(t)}>+ {t.descricao}</button>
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
            <option value="">Todos</option>{STATUS.map(s => <option key={s} value={s}>{rotuloStatus(s)}</option>)}
          </select>
        </label>
        <label>Emissão de<input type="date" value={filtro.de} onChange={e => setFiltro({ ...filtro, de: e.target.value })} /></label>
        <label>até<input type="date" value={filtro.ate} onChange={e => setFiltro({ ...filtro, ate: e.target.value })} /></label>
        <label>Busca<input type="search" placeholder="Número, parceiro, CNPJ, chave…" value={termo} onChange={e => setTermo(e.target.value)} /></label>
      </div>
      {erro && <div className="erro">{erro}</div>}
      {linhas === null ? <Carregando /> : (
        <>
          <p className="muted" style={{ margin: '0 0 8px' }}>
            {linhas.length} {linhas.length === 1 ? 'documento' : 'documentos'}
          </p>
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
                    <td><span className={`status ${m.status}`}>{rotuloStatus(m.status)}</span></td>
                    <td className="num">{brl(m.valor_icms)}</td>
                    <td className="num">{brl(m.valor_total)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {linhas.length === 0 && <div className="vazio">Nenhum documento no período. Ajuste as datas ou os filtros acima.</div>}
          </div>
        </>
      )}
    </>
  )
}

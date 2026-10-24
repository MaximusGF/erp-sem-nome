import { Fragment, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, brl, dataBR } from '../api'
import Modal from './Modal'
import TituloFicha from './TituloFicha'

/** Do saldo da conta ao lançamento e do lançamento ao documento de origem (título, movimento, contrato...). */
export default function DrillConta({ contaId, inicio, fim, onFechar }: { contaId: number; inicio: string; fim: string; onFechar: () => void }) {
  const [conta, setConta] = useState(contaId)
  const [d, setD] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [aberto, setAberto] = useState<number | null>(null)
  const [titulo, setTitulo] = useState<number | null>(null)
  useEffect(() => {
    setD(null)
    api(`/contabil/drill?conta_id=${conta}&inicio=${inicio}&fim=${fim}`).then(setD).catch(e => setErro(e.message))
  }, [conta, inicio, fim])
  const sinal = (v: number) => `${brl(Math.abs(v))}${v ? (v > 0 ? ' D' : ' C') : ''}`
  return (
    <Modal titulo={d ? d.conta : 'Conta'} onFechar={onFechar} largo>
      {erro && <div className="erro">{erro}</div>}
      {d?.sintetica && <div className="tabela"><table><thead><tr><th>Conta analítica</th><th className="num">Saldo anterior</th><th className="num">Saldo final</th></tr></thead>
        <tbody>{d.contas.map((c: any) => <tr key={c.conta_id} className="clicavel" onClick={() => setConta(c.conta_id)}><td>{c.conta}</td>
          <td className="num">{sinal(c.saldo_anterior)}</td><td className="num">{sinal(c.saldo_final)}</td></tr>)}</tbody></table></div>}
      {d && !d.sintetica && <div className="tabela"><table>
        <thead><tr><th>Data</th><th>Lanç.</th><th>Histórico</th><th>Documento</th><th className="num">Débito</th><th className="num">Crédito</th><th className="num">Saldo</th></tr></thead>
        <tbody>
          <tr className="sub"><td colSpan={6}>Saldo anterior</td><td className="num">{sinal(d.saldo_anterior)}</td></tr>
          {d.linhas.map((l: any, i: number) => <Fragment key={i}>
            <tr className="clicavel" onClick={() => setAberto(aberto === i ? null : i)} style={l.estornado ? { opacity: 0.6 } : undefined}>
              <td>{dataBR(l.data)}</td><td>{l.numero}</td><td>{l.historico}{l.dimensoes.length > 0 && <div className="muted">{l.dimensoes.map((x: any) => `${x.dimensao}: ${x.valor}`).join(' · ')}</div>}</td>
              <td onClick={e => e.stopPropagation()}>{l.documento.titulo_id ? <a href="#" onClick={e => { e.preventDefault(); setTitulo(l.documento.titulo_id) }}>{l.documento.descricao}</a>
                : l.documento.link ? <Link to={l.documento.link} onClick={onFechar}>{l.documento.descricao}</Link> : l.documento.descricao}</td>
              <td className="num">{l.debito ? brl(l.debito) : ''}</td><td className="num">{l.credito ? brl(l.credito) : ''}</td><td className="num">{sinal(l.saldo)}</td></tr>
            {aberto === i && l.contrapartidas.map((c: any, j: number) => <tr key={`${i}-${j}`} className="sub"><td /><td>{c.tipo}</td>
              <td colSpan={2}>{c.conta}{c.dimensoes.length > 0 && ` · ${c.dimensoes.map((x: any) => `${x.dimensao}: ${x.valor}`).join(', ')}`}</td>
              <td className="num">{c.tipo === 'D' ? brl(c.valor) : ''}</td><td className="num">{c.tipo === 'C' ? brl(c.valor) : ''}</td><td /></tr>)}
          </Fragment>)}
          <tr className="sub"><td colSpan={6}>Saldo final</td><td className="num">{sinal(d.saldo_final)}</td></tr>
        </tbody></table>{d.linhas.length === 0 && <div className="vazio">Sem lançamentos no período.</div>}</div>}
      {conta !== contaId && <div className="botoes"><button onClick={() => setConta(contaId)}>Voltar à conta sintética</button></div>}
      {titulo && <TituloFicha id={titulo} onFechar={() => setTitulo(null)} />}
    </Modal>
  )
}

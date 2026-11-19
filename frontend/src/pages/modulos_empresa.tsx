// claude-2 — Módulos em uso por empresa (filial): o administrador liga ou desliga o estoque, o financeiro e a
// contabilidade de cada filial. Os outros módulos seguem funcionando e só deixam de gerar efeitos no módulo desligado
// (ex.: com o financeiro desligado, a nota sai sem conta a receber e sem pedir condição de pagamento).
import { useCallback, useEffect, useState } from 'react'
import { api, dataBR } from '../api'
import Modal from '../components/Modal'

const M = '/config/modulos'
type Estado = { ativo: boolean; desde: string | null; motivo: string | null }
type Linha = { filial_id: number; filial: string; cnpj: string; modulos: Record<string, Estado> }
type Dados = { modulos: Record<string, { nome: string; efeito: string }>; filiais: Linha[] }
type Troca = { linha: Linha; modulo: string; ligar: boolean }

export default function ModulosEmpresa() {
  const [dados, setDados] = useState<Dados | null>(null)
  const [erro, setErro] = useState('')
  const [troca, setTroca] = useState<Troca | null>(null)
  const [motivo, setMotivo] = useState('')
  const [resultado, setResultado] = useState<any>(null)
  const [ocupado, setOcupado] = useState(false)

  const carregar = useCallback(() => { api<Dados>(M).then(d => { setDados(d); setErro('') }).catch(e => setErro(e.message)) }, [])
  useEffect(() => { carregar() }, [carregar])

  const abrir = (linha: Linha, modulo: string) => {
    setTroca({ linha, modulo, ligar: !linha.modulos[modulo].ativo }); setMotivo(''); setResultado(null); setErro('')
  }
  const confirmar = async () => {
    if (!troca) return
    setOcupado(true)
    try {
      const r = await api(`${M}/${troca.linha.filial_id}/${troca.modulo}`, { method: 'PUT', body: { ativo: troca.ligar, motivo } })
      setResultado(r); carregar()
    } catch (e: any) { setErro(e.message) } finally { setOcupado(false) }
  }

  const nomes = dados ? Object.keys(dados.modulos) : []
  const nome = (m: string) => dados?.modulos[m]?.nome ?? m
  return <>
    <div className="topo"><h1>Módulos em uso por empresa</h1></div>
    <p className="muted">Cada empresa (filial) usa só os módulos de que precisa. Desligar um módulo não trava os outros: a nota fiscal, as compras, os serviços e o RH continuam funcionando e apenas deixam de gerar efeitos no módulo desligado. O que já existe nele fica como está.</p>
    {erro && !troca && <div className="erro">{erro}</div>}
    {dados && <div className="cards">{nomes.map(m => <div key={m} className="card"><b>{nome(m)}</b><p className="muted">{dados.modulos[m].efeito}</p></div>)}</div>}
    <div className="tabela"><table><thead><tr><th>Empresa</th>{nomes.map(m => <th key={m}>{nome(m)}</th>)}</tr></thead><tbody>
      {dados?.filiais.map(l => <tr key={l.filial_id}>
        <td>{l.filial}<div className="muted">CNPJ {l.cnpj}</div></td>
        {nomes.map(m => { const e = l.modulos[m]; return <td key={m}><div className="modulo-celula">
          {e.ativo ? <span className="status APROVADO">Em uso</span> : <span className="status CANCELADO">Desligado</span>}
          {e.desde && <span className="muted">desde {dataBR(e.desde)}</span>}
          <button className="pequeno" onClick={() => abrir(l, m)}>{e.ativo ? 'Desligar' : 'Ligar'}</button>
        </div></td> })}
      </tr>)}
    </tbody></table>{dados && !dados.filiais.length && <div className="vazio">Nenhuma empresa no seu acesso.</div>}</div>

    {troca && <Modal titulo={`${troca.ligar ? 'Ligar' : 'Desligar'} ${nome(troca.modulo)} — ${troca.linha.filial}`} onFechar={() => setTroca(null)} estreito>
      {resultado ? <>
        <div className="ok">{nome(troca.modulo)} {resultado.ativo ? 'ligado' : 'desligado'} a partir de {dataBR(resultado.desde)}.</div>
        {resultado.aviso && <p className="muted">{resultado.aviso}.</p>}
        {resultado.orientacao && <p><b>Próximo passo:</b> {resultado.orientacao}</p>}
        <div className="botoes"><button className="primario" onClick={() => setTroca(null)}>Concluir</button></div>
      </> : <>
        <p>{dados?.modulos[troca.modulo].efeito}</p>
        {troca.ligar
          ? <p className="muted">A partir de hoje os documentos desta empresa passam a gerar efeitos neste módulo. O que foi feito com ele desligado não é refeito: informe o saldo de partida (estoque inicial ou contas em aberto).</p>
          : <p className="muted">A partir de hoje esta empresa deixa de alimentar este módulo. Cancelar um documento feito com o módulo desligado desfaz só o que foi gravado.</p>}
        {erro && <div className="erro">{erro}</div>}
        <div className="form"><label className="span4">Motivo<input value={motivo} onChange={e => setMotivo(e.target.value)} placeholder={troca.ligar ? 'Ex.: a loja passa a controlar estoque' : 'Ex.: a filial não usa o financeiro do ERP'} /></label></div>
        <div className="botoes"><button onClick={() => setTroca(null)}>Voltar</button>
          <button className={troca.ligar ? 'primario' : 'perigo'} disabled={ocupado || motivo.trim().length < 5} onClick={confirmar}>{troca.ligar ? 'Ligar' : 'Desligar'}</button></div>
      </>}
    </Modal>}
  </>
}

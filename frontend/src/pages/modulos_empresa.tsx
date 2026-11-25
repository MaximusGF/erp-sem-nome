// claude-2 — Módulos em uso por empresa (filial): o administrador liga ou desliga cada um dos 12 módulos de negócio por
// filial. Os outros módulos seguem funcionando e só deixam de gerar efeitos no desligado (ex.: com o financeiro
// desligado, a nota sai sem conta a receber); as telas do módulo desligado saem do menu. As "pontes" mostram cada
// ligação entre dois módulos, que só roda com os dois ligados.
import { useCallback, useEffect, useState } from 'react'
import { api, dataBR } from '../api'
import Modal from '../components/Modal'

const M = '/config/modulos'
type Estado = { ativo: boolean; desde: string | null; motivo: string | null }
type Linha = { filial_id: number; filial: string; cnpj: string; modulos: Record<string, Estado> }
type Ponte = { origem: string; destino: string; efeito: string }
type Dados = { modulos: Record<string, { nome: string; efeito: string }>; pontes: Ponte[]; filiais: Linha[] }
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
    <p className="muted">Cada empresa (filial) usa só os módulos de que precisa, como num ERP contratado por módulo. Desligar um módulo não trava os outros: eles continuam funcionando e apenas deixam de gerar efeitos no módulo desligado. As telas dele saem do menu daquela empresa e nada novo é gravado nele; o que já existe fica como está e pode ser consultado. Cadastros, usuários, aprovações e documentos são a base e ficam sempre ligados.</p>
    {erro && !troca && <div className="erro">{erro}</div>}
    <div className="tabela"><table><thead><tr><th>Módulo</th>{dados?.filiais.map(l => <th key={l.filial_id}>{l.filial}<div className="muted">CNPJ {l.cnpj}</div></th>)}</tr></thead><tbody>
      {nomes.map(m => <tr key={m}>
        <td><b>{nome(m)}</b><div className="muted">{dados?.modulos[m].efeito}</div></td>
        {dados?.filiais.map(l => { const e = l.modulos[m]; return <td key={l.filial_id}><div className="modulo-celula">
          {e.ativo ? <span className="status APROVADO">Em uso</span> : <span className="status CANCELADO">Desligado</span>}
          {e.desde && <span className="muted">desde {dataBR(e.desde)}</span>}
          <button className="pequeno" onClick={() => abrir(l, m)}>{e.ativo ? 'Desligar' : 'Ligar'}</button>
        </div></td> })}
      </tr>)}
    </tbody></table>{dados && !dados.filiais.length && <div className="vazio">Nenhuma empresa no seu acesso.</div>}</div>

    {dados && dados.pontes.length > 0 && <>
      <h2>Ligações entre módulos</h2>
      <p className="muted">Cada ligação só funciona na empresa que usa os dois módulos. Com um deles desligado, o outro segue sozinho.</p>
      <div className="tabela"><table><thead><tr><th>De</th><th>Para</th><th>O que faz</th>{dados.filiais.map(l => <th key={l.filial_id}>{l.filial}</th>)}</tr></thead><tbody>
        {dados.pontes.map((p, i) => <tr key={i}><td>{nome(p.origem)}</td><td>{nome(p.destino)}</td><td>{p.efeito}</td>
          {dados.filiais.map(l => { const ok = l.modulos[p.origem]?.ativo && l.modulos[p.destino]?.ativo
            return <td key={l.filial_id}>{ok ? <span className="status APROVADO">Funcionando</span> : <span className="status CANCELADO">Não roda</span>}</td> })}
        </tr>)}
      </tbody></table></div>
    </>}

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
        <div className="form"><label className="span4">Motivo<input value={motivo} onChange={e => setMotivo(e.target.value)} placeholder={troca.ligar ? 'Ex.: a loja passa a controlar estoque' : 'Ex.: esta empresa não usa este módulo no ERP'} /></label></div>
        <div className="botoes"><button onClick={() => setTroca(null)}>Voltar</button>
          <button className={troca.ligar ? 'primario' : 'perigo'} disabled={ocupado || motivo.trim().length < 5} onClick={confirmar}>{troca.ligar ? 'Ligar' : 'Desligar'}</button></div>
      </>}
    </Modal>}
  </>
}

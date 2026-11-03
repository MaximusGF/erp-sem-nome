import { useCallback, useEffect, useState } from 'react'
import { api, dataBR, documento } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { confirmar } from '../components/Dialogo'

type Certificado = {
  id: number; filial_id: number; nome_arquivo: string; titular: string; cnpj: string | null
  emissor: string; numero_serie: string; valido_de: string; valido_ate: string
  ativo: boolean; dias_para_vencer: number; vencido: boolean; vence_em_breve: boolean
}

export default function Certificados() {
  const { me, pode } = useAuth()
  const [lista, setLista] = useState<Certificado[]>([])
  const [envio, setEnvio] = useState<{ filial_id: string; senha: string; arquivo: File | null } | null>(null)
  const [erro, setErro] = useState('')
  const [msg, setMsg] = useState('')

  const carregar = useCallback(() => {
    api<Certificado[]>('/fiscal/certificados').then(setLista).catch(e => setErro(e.message))
  }, [])
  useEffect(() => { carregar() }, [carregar])

  const filial = (id: number) => me.filiais.find(f => f.id === id)
  const nomeFilial = (id: number) => { const f = filial(id); return f ? `${f.codigo} - ${f.nome}` : String(id) }

  const enviar = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!envio?.arquivo) return
    setErro(''); setMsg('')
    const dados = new FormData()
    dados.append('arquivo', envio.arquivo)
    dados.append('senha', envio.senha)
    if (envio.filial_id) dados.append('filial_id', envio.filial_id)
    try {
      const c = await api<Certificado>('/fiscal/certificados', { form: dados })
      setEnvio(null)
      setMsg(`Certificado de ${c.titular} enviado. Vence em ${dataBR(c.valido_ate)}.`)
      carregar()
    } catch (e: any) { setErro(e.message) }
  }

  const acao = async (c: Certificado, tipo: 'ativar' | 'excluir') => {
    if (tipo === 'excluir' && !(await confirmar(`Excluir o certificado de ${c.titular}?`))) return
    setErro(''); setMsg('')
    try {
      if (tipo === 'ativar') await api(`/fiscal/certificados/${c.id}/ativar`, { method: 'POST' })
      else await api(`/fiscal/certificados/${c.id}`, { method: 'DELETE' })
      carregar()
    } catch (e: any) { setErro(e.message) }
  }

  const situacao = (c: Certificado) => {
    if (c.vencido) return <span className="status CANCELADO">Vencido</span>
    if (c.vence_em_breve) return <span className="status APROVADO">Vence em {c.dias_para_vencer} dia(s)</span>
    if (c.ativo) return <span className="status FATURADO">Ativo</span>
    return <span className="status">Inativo</span>
  }

  const alertas = lista.filter(c => c.ativo && (c.vencido || c.vence_em_breve))
  const semCertificado = me.filiais.filter(f => !lista.some(c => c.filial_id === f.id && c.ativo && !c.vencido))

  return (
    <>
      <div className="topo">
        <h1>Certificados digitais (A1)</h1>
        {pode('FIS_CERTIFICADOS', 'incluir') && (
          <button className="primario" onClick={() => { setErro(''); setMsg('')
            setEnvio({ filial_id: String(me.filial_id ?? me.filiais[0]?.id ?? ''), senha: '', arquivo: null }) }}>
            Enviar certificado
          </button>
        )}
      </div>
      <p className="muted">
        O arquivo <code>.pfx</code> e a senha são guardados criptografados e nunca são exibidos de volta.
        O certificado é usado para assinar a NF-e da filial.
      </p>
      {erro && !envio && <div className="erro">{erro}</div>}
      {msg && <div className="ok">{msg}</div>}
      {alertas.map(c => (
        <div key={c.id} className={c.vencido ? 'erro' : 'aviso'}>
          {nomeFilial(c.filial_id)}: certificado {c.vencido ? 'vencido' : 'vence'} em {dataBR(c.valido_ate)}
          {c.vencido ? ' — a emissão de NF-e vai falhar até enviar um novo.' : '.'}
        </div>
      ))}
      {semCertificado.length > 0 && (
        <div className="aviso">Sem certificado ativo: {semCertificado.map(f => f.codigo).join(', ')}</div>
      )}

      <div className="tabela">
        <table>
          <thead>
            <tr><th>Filial</th><th>Titular</th><th>CNPJ</th><th>Emissor</th><th>Validade</th>
              <th>Situação</th><th>Arquivo</th><th /></tr>
          </thead>
          <tbody>
            {lista.map(c => (
              <tr key={c.id} style={c.ativo ? undefined : { opacity: 0.6 }}>
                <td>{nomeFilial(c.filial_id)}</td>
                <td>{c.titular}</td>
                <td>{c.cnpj ? documento(c.cnpj) : '—'}</td>
                <td>{c.emissor}</td>
                <td>{dataBR(c.valido_de)} a {dataBR(c.valido_ate)}</td>
                <td>{situacao(c)}</td>
                <td>{c.nome_arquivo}</td>
                <td className="acoes">
                  {!c.ativo && !c.vencido && pode('FIS_CERTIFICADOS', 'incluir') &&
                    <button className="pequeno" onClick={() => acao(c, 'ativar')}>Ativar</button>}
                  {pode('FIS_CERTIFICADOS', 'excluir') &&
                    <button className="pequeno perigo" onClick={() => acao(c, 'excluir')}>Excluir</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {lista.length === 0 && <div className="vazio">Nenhum certificado enviado.</div>}
      </div>

      {envio && (
        <Modal estreito titulo="Enviar certificado A1" onFechar={() => setEnvio(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={enviar} className="form">
            <label className="span4">Filial
              <select value={envio.filial_id} onChange={e => setEnvio({ ...envio, filial_id: e.target.value })}>
                {me.filiais.map(f => <option key={f.id} value={f.id}>{f.codigo} - {f.nome}</option>)}
              </select>
            </label>
            <label className="span4">Arquivo .pfx / .p12
              <input type="file" accept=".pfx,.p12" required
                onChange={e => setEnvio({ ...envio, arquivo: e.target.files?.[0] ?? null })} />
            </label>
            <label className="span4">Senha do certificado
              <input type="password" required value={envio.senha}
                onChange={e => setEnvio({ ...envio, senha: e.target.value })} />
            </label>
            <p className="span4 muted">
              Recusamos o envio se a senha não abrir o arquivo, se o certificado estiver vencido
              ou se o CNPJ do certificado for diferente do CNPJ da filial.
            </p>
            <div className="span4 botoes">
              <button type="button" onClick={() => setEnvio(null)}>Cancelar</button>
              <button type="submit" className="primario">Enviar</button>
            </div>
          </form>
        </Modal>
      )}
    </>
  )
}

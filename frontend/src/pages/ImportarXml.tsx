import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, brl } from '../api'

export default function ImportarXml() {
  const navigate = useNavigate()
  const [tipos, setTipos] = useState<any[]>([])
  const [condicoes, setCondicoes] = useState<any[]>([])
  const [form, setForm] = useState({ tipo_id: '', condicao_pagamento_id: '' })
  const [arquivo, setArquivo] = useState<File | null>(null)
  const [resultado, setResultado] = useState<any | null>(null)
  const [erro, setErro] = useState('')

  useEffect(() => {
    api('/movimentos/tipos?classe=COMPRA').then(t => {
      const terceiros = t.filter((x: any) => x.documento_terceiro && x.ativo)
      setTipos(terceiros)
      if (terceiros[0]) setForm(f => ({ ...f, tipo_id: String(terceiros[0].id) }))
    })
    api('/cadastros/condicoes-pagamento?ativo=true').then(setCondicoes)
  }, [])

  const ler = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!arquivo) return
    setErro(''); setResultado(null)
    const dados = new FormData()
    dados.append('arquivo', arquivo)
    dados.append('tipo_id', form.tipo_id)
    if (form.condicao_pagamento_id) dados.append('condicao_pagamento_id', form.condicao_pagamento_id)
    try { setResultado(await api('/fiscal/importar-xml', { form: dados })) } catch (e: any) { setErro(e.message) }
  }

  const lancar = async () => {
    try {
      const mov = await api('/movimentos', { body: resultado.movimento })
      navigate(`/movimentos/${mov.id}`)
    } catch (e: any) { setErro(e.message) }
  }

  return (
    <>
      <div className="topo"><h1>Importar XML de NF-e do fornecedor</h1></div>
      <form className="card form" onSubmit={ler}>
        <label className="span2">Arquivo XML (NF-e ou procNFe)
          <input type="file" accept=".xml" required onChange={e => setArquivo(e.target.files?.[0] ?? null)} />
        </label>
        <label className="span1">Tipo de movimento
          <select value={form.tipo_id} onChange={e => setForm({ ...form, tipo_id: e.target.value })}>
            {tipos.map(t => <option key={t.id} value={t.id}>{t.codigo} - {t.descricao}</option>)}
          </select>
        </label>
        <label className="span1">Condição de pagamento
          <select value={form.condicao_pagamento_id} onChange={e => setForm({ ...form, condicao_pagamento_id: e.target.value })}>
            <option value="" />{condicoes.map(c => <option key={c.id} value={c.id}>{c.codigo} - {c.descricao}</option>)}
          </select>
        </label>
        <div className="span4 botoes" style={{ marginTop: 0 }}><button className="primario">Ler XML</button></div>
      </form>
      {erro && <div className="erro" style={{ marginTop: 12 }}>{erro}</div>}
      {resultado && (
        <div className="card" style={{ marginTop: 16 }}>
          <h2>{resultado.fornecedor} — NF {resultado.movimento.numero}/{resultado.movimento.serie} — {brl(resultado.valor_nota)}</h2>
          {resultado.aviso && <div className="erro">{resultado.aviso}</div>}
          <p>{resultado.movimento.itens.length} item(ns) reconhecido(s).</p>
          {resultado.pendencias.length > 0 && (
            <>
              <div className="erro">Itens sem amarração produto x fornecedor — cadastre em Cadastros › Produto x fornecedor e leia de novo:</div>
              <div className="tabela"><table>
                <thead><tr><th>Item</th><th>Código fornecedor</th><th>Descrição</th><th>NCM</th><th>EAN</th></tr></thead>
                <tbody>{resultado.pendencias.map((p: any) => (
                  <tr key={p.item}><td>{p.item}</td><td>{p.codigo_fornecedor}</td><td>{p.descricao}</td><td>{p.ncm}</td><td>{p.ean}</td></tr>
                ))}</tbody>
              </table></div>
            </>
          )}
          <div className="botoes">
            <button className="primario" disabled={resultado.pendencias.length > 0 || !resultado.movimento.condicao_pagamento_id} onClick={lancar}>
              Lançar nota de entrada
            </button>
          </div>
        </div>
      )}
    </>
  )
}

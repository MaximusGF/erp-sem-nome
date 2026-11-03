// claude-1 — produção: retenção da auditoria (e utilitários das telas de implantação)
import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import { dataHora } from './seguranca_identidades'

const mb = (n?: number | null) => (n == null ? '' : `${(n / 1024 / 1024).toFixed(2)} MB`)

export function useCarga<T>(caminho: string) {
  const [dados, setDados] = useState<T | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<T>(caminho).then(d => { setDados(d); setErro('') }).catch(e => setErro(e.message))
  }, [caminho])
  useEffect(() => { carregar() }, [carregar])
  return { dados, erro, setErro, carregar }
}

// ---- retenção da auditoria ------------------------------------------------------------------------------

export function RetencaoAuditoria() {
  const { dados, erro, setErro, carregar } = useCarga<any>('/seguranca/auditoria-retencao')
  const [aviso, setAviso] = useState('')
  const executar = async () => {
    if (!confirm('Arquivar agora as linhas além da retenção? Elas saem das tabelas e ficam no arquivo comprimido.')) return
    try {
      const r = await api('/seguranca/auditoria-retencao/executar', { body: {} })
      setAviso(`${r.auditoria} requisição(ões) e ${r.auditoria_alteracoes} alteração(ões) arquivada(s).`)
      carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const p = dados?.politica
  return <>
    <div className="topo"><h1>Retenção da auditoria</h1><button className="primario" onClick={executar}>Arquivar agora</button></div>
    <p className="muted">As linhas mais antigas que o prazo saem das tabelas de auditoria para um arquivo comprimido (gzip) com SHA-256.
      Das alterações de dados só sai o que já foi selado no log imutável, e a verificação da cadeia confere a origem arquivada.
      A rotina <code>auditoria_retencao</code> do agendador faz isso sozinha.</p>
    {erro && <div className="erro">{erro}</div>}{aviso && <div className="aviso">{aviso}</div>}
    {p && <div className="card"><table className="tabela"><thead><tr><th>Tabela</th><th className="num">Retenção (meses)</th><th>Corte</th><th className="num">Pendentes</th></tr></thead>
      <tbody>
        <tr><td>Requisições (auditoria)</td><td className="num">{p.auditoria}</td><td>{dataHora(dados.cortes.auditoria)}</td><td className="num">{dados.pendentes.auditoria}</td></tr>
        <tr><td>Alterações de dados (auditoria_alteracoes)</td><td className="num">{p.auditoria_alteracoes}</td><td>{dataHora(dados.cortes.auditoria_alteracoes)}</td><td className="num">{dados.pendentes.auditoria_alteracoes}</td></tr>
      </tbody></table>
      <p className="muted">Pasta dos arquivos: <code>{p.pasta}</code> · até {p.limite_por_execucao} linha(s) por tabela a cada rodada. Prazos em AUDITORIA_RETENCAO_MESES e AUDITORIA_ALTERACOES_RETENCAO_MESES.</p></div>}
    <h3>Arquivos gerados</h3>
    <div className="tabela"><table><thead><tr><th>Gerado em</th><th>Tabela</th><th className="num">Linhas</th><th>Ids</th><th>Período</th><th className="num">Tamanho</th><th>SHA-256</th><th>Arquivo</th></tr></thead>
      <tbody>{(dados?.arquivos ?? []).map((a: any) => <tr key={a.id}><td>{dataHora(a.gerado_em)}</td><td>{a.tabela}</td><td className="num">{a.linhas}</td>
        <td>{a.id_inicial}–{a.id_final}</td><td>{dataHora(a.data_inicial)} a {dataHora(a.data_final)}</td><td className="num">{mb(a.tamanho)}</td>
        <td><code>{String(a.sha256).slice(0, 12)}</code></td><td><code>{a.arquivo}</code></td></tr>)}</tbody></table>
      {(dados?.arquivos ?? []).length === 0 && <div className="vazio">Nenhum arquivo gerado ainda.</div>}</div>
  </>
}

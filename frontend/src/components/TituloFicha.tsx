import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, getToken, hoje } from '../api'
import LinhaDoTempo from './LinhaDoTempo'
import Modal from './Modal'
import { pedirTexto } from './Dialogo'
import { rotuloCodigo } from '../rotulos'

const ABAS = [['identificacao', 'Identificação'], ['parcelas', 'Parcelas'], ['baixas', 'Baixas'], ['cobranca', 'Cobrança'],
  ['contabil', 'Contábil'], ['integracoes', 'Integrações'], ['documentos', 'Documentos'], ['auditoria', 'Auditoria e versões'],
  ['relacionamentos', 'Relacionamentos'], ['linha', 'Linha do tempo']] as const

async function abrirAnexo(id: number) {
  const r = await fetch(`/api/financeiro/titulos/anexos/${id}`, { headers: { Authorization: `Bearer ${getToken()}` } })
  if (r.ok) window.open(URL.createObjectURL(await r.blob()), '_blank')
}

export default function TituloFicha({ id, onFechar, onMudou }: { id: number; onFechar: () => void; onMudou?: () => void }) {
  const [f, setF] = useState<any | null>(null)
  const [aba, setAba] = useState<string>('identificacao')
  const [comp, setComp] = useState<any | null>(null)
  const [acao, setAcao] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any>(`/financeiro/titulos/${id}/ficha`).then(r => {
      setF(r)
      setComp(r.complemento ?? { moeda: 'BRL', reembolsavel: false })
    }).catch(e => setErro(e.message))
  }, [id])
  useEffect(carregar, [carregar])
  const exec = async (fn: () => Promise<unknown>, depois?: () => void) => {
    try { setErro(''); await fn(); carregar(); onMudou?.(); depois?.() } catch (e: any) { setErro(e.message) }
  }
  if (!f) return <Modal titulo="Título" onFechar={onFechar}>{erro ? <div className="erro">{erro}</div> : 'Carregando…'}</Modal>
  const t = f.titulo
  const pendente = ['ABERTO', 'PARCIAL'].includes(t.status)
  const salvarComp = () => exec(() => {
    const body: any = { ...comp }
    delete body.id; delete body.titulo_id
    for (const k of Object.keys(body)) if (body[k] === '') body[k] = null
    body.moeda = body.moeda || 'BRL'
    return api(`/financeiro/titulos/${id}/complemento`, { method: 'PUT', body })
  })
  const campo = (k: string, rotulo: string, extra: any = {}) =>
    <label key={k} className={extra.span ?? ''}>{rotulo}<input type={extra.tipo ?? 'text'} value={comp?.[k] ?? ''} onChange={e => setComp({ ...comp, [k]: e.target.value })} /></label>
  return (
    <Modal titulo={`Título ${t.documento} — ${t.parceiro}`} onFechar={onFechar} largo>
      <p><span className={`status ${t.status}`}>{rotuloCodigo(t.status)}</span> · {t.tipo === "RECEBER" ? "a receber" : t.tipo === "PAGAR" ? "a pagar" : rotuloCodigo(t.tipo)} · origem {rotuloCodigo(t.origem).toLowerCase()} · vencimento {dataBR(t.vencimento)} ·
        valor {brl(t.valor)} · saldo <strong>{brl(t.saldo)}</strong></p>
      {f.remessa_enviada && <div className="aviso">Em curso no banco: {f.remessa_enviada}</div>}
      {f.alertas_duplicidade.filter((a: any) => !a.resolvido).map((a: any) => <div key={a.id} className="aviso">
        Possível duplicidade com {a.semelhante.documento} ({a.motivo}).{' '}
        <button className="pequeno" onClick={async () => { const m = await pedirTexto('Como foi resolvido?'); if (m) exec(() => api(`/financeiro/titulos/duplicidades/${a.id}/resolver`, { body: { motivo: m } })) }}>Resolver</button></div>)}
      {erro && <div className="erro">{erro}</div>}
      <div className="botoes" style={{ marginTop: 0 }}>
        {t.status === 'APROVACAO' && <>
          <button className="primario" onClick={() => exec(() => api(`/financeiro/titulos/${id}/aprovar`, { method: 'POST' }))}>Aprovar</button>
          <button onClick={async () => { const m = await pedirTexto('Motivo da reprovação:'); if (m) exec(() => api(`/financeiro/titulos/${id}/reprovar`, { body: { motivo: m } })) }}>Reprovar</button></>}
        <button onClick={() => setAcao({ tipo: 'duplicar', vencimento: hoje(30), numero: '', valor: '' })}>Duplicar</button>
        {pendente && <button onClick={() => setAcao({ tipo: 'desmembrar', parcelas: [{ vencimento: t.vencimento, valor: (t.saldo / 2).toFixed(2) }, { vencimento: hoje(60), valor: (t.saldo - Number((t.saldo / 2).toFixed(2))).toFixed(2) }] })}>Desmembrar</button>}
      </div>
      <div className="abas">{ABAS.map(([k, r]) => <button key={k} className={aba === k ? 'ativa' : ''} onClick={() => setAba(k)}>{r}</button>)}</div>

      {aba === 'identificacao' && <div className="form">
        {campo('contrato', 'Contrato')}{campo('competencia', 'Competência (AAAA-MM)')}{campo('departamento', 'Departamento')}
        {campo('tipo_contabil', 'Tipo contábil')}{campo('moeda', 'Moeda')}{campo('indexador', 'Indexador')}
        {campo('data_opcional', 'Data opcional', { tipo: 'date' })}{campo('alfa_opcional', 'Campo alfanumérico')}{campo('tabela_opcional', 'Tabela opcional')}
        <label className="check"><input type="checkbox" checked={!!comp?.reembolsavel} onChange={e => setComp({ ...comp, reembolsavel: e.target.checked })} /> Reembolsável</label>
        <div className="span4"><strong>Rateio por centro de custo:</strong> {f.rateios.length ? f.rateios.map((r: any) => `CC ${r.centro_custo_id} ${Number(r.percentual)}% (${brl(r.valor)})`).join(' · ') : 'sem rateio'}</div>
        <div className="span4 botoes"><button className="primario" onClick={salvarComp}>Salvar dados adicionais</button></div>
      </div>}

      {aba === 'parcelas' && <div className="tabela"><table>
        <thead><tr><th>Parcela</th><th>Vencimento</th><th className="num">Valor</th><th className="num">Saldo</th><th className="num">Juros</th><th className="num">Multa</th><th className="num">Desconto</th><th>Status</th></tr></thead>
        <tbody>{f.parcelas.map((p: any) => <tr key={p.id} className={p.atual ? 'selecionada' : ''}><td>{p.parcela}</td><td>{dataBR(p.vencimento)}</td><td className="num">{brl(p.valor)}</td>
          <td className="num">{brl(p.saldo)}</td><td className="num">{brl(p.juros_baixados)}</td><td className="num">{brl(p.multa_baixada)}</td><td className="num">{brl(p.desconto_baixado)}</td><td><span className={`status ${p.status}`}>{rotuloCodigo(p.status)}</span></td></tr>)}</tbody>
      </table></div>}

      {aba === 'baixas' && <div className="tabela"><table>
        <thead><tr><th>Data</th><th>Tipo</th><th>Meio</th><th className="num">Valor</th><th>Conta</th><th>Comprovante</th><th></th></tr></thead>
        <tbody>{f.baixas.map((b: any) => <tr key={b.id} style={b.estornada ? { textDecoration: 'line-through', opacity: .6 } : undefined}>
          <td>{dataBR(b.data)}</td><td>{b.tipo}</td><td>{b.forma_pagamento}</td><td className="num">{brl(b.valor)}</td><td>{b.conta_bancaria_id ?? '—'}</td><td>{b.comprovante}</td><td>{b.estornada ? 'estornada' : ''}</td></tr>)}</tbody>
      </table>{f.baixas.length === 0 && <div className="vazio">Nenhuma baixa.</div>}</div>}

      {aba === 'cobranca' && <>
        <h3>Boletos</h3>
        <div className="tabela"><table><thead><tr><th>Nosso número</th><th>Vencimento</th><th className="num">Valor</th><th>Estado</th><th>Linha digitável</th></tr></thead>
          <tbody>{f.cobranca.boletos.map((b: any) => <tr key={b.id}><td>{b.nosso_numero}</td><td>{dataBR(b.vencimento)}</td><td className="num">{brl(b.valor)}</td><td>{b.estado}</td><td style={{ fontFamily: 'monospace' }}>{b.linha_digitavel}</td></tr>)}</tbody></table>
          {f.cobranca.boletos.length === 0 && <div className="vazio">Sem boleto.</div>}</div>
        <h3>Pix</h3>
        <div className="tabela"><table><thead><tr><th>TXID</th><th className="num">Valor</th><th>Estado</th></tr></thead>
          <tbody>{f.cobranca.pix.map((p: any) => <tr key={p.id}><td>{p.txid}</td><td className="num">{brl(p.valor)}</td><td>{p.estado}</td></tr>)}</tbody></table>
          {f.cobranca.pix.length === 0 && <div className="vazio">Sem cobrança Pix.</div>}</div>
        <h3>Ocorrências de cobrança</h3>
        <div className="tabela"><table><thead><tr><th>Data</th><th>Tipo</th><th>Descrição</th><th>Promessa</th></tr></thead>
          <tbody>{f.cobranca.ocorrencias.map((o: any) => <tr key={o.id}><td>{dataBR(o.data)}</td><td>{o.tipo}</td><td>{o.descricao}</td><td>{o.data_promessa ? `${dataBR(o.data_promessa)} ${brl(o.valor_prometido)}` : '—'}</td></tr>)}</tbody></table>
          {f.cobranca.ocorrencias.length === 0 && <div className="vazio">Sem ocorrências.</div>}</div>
      </>}

      {aba === 'contabil' && (f.contabil.length ? f.contabil.map((l: any) => <div key={l.id} className="card" style={{ marginBottom: 8 }}>
        <strong>Lançamento {l.numero}</strong> · {dataBR(l.data)} · {l.origem} · {l.historico}{l.estornado && ' (estornado)'}
        <div className="tabela"><table><tbody>{l.partidas.map((p: any, i: number) => <tr key={i}><td>{p.tipo}</td><td>{p.conta}</td><td className="num">{brl(p.valor)}</td></tr>)}</tbody></table></div>
      </div>) : <div className="vazio">Sem lançamento contábil (natureza sem conta: contabiliza pelo caixa).</div>)}

      {aba === 'integracoes' && <div className="form">
        <h3 className="span4">Bancária</h3>
        {campo('codigo_barras', 'Código de barras (44)', { span: 'span2' })}{campo('linha_digitavel', 'Linha digitável', { span: 'span2' })}
        {campo('pix_copia_cola', 'Pix copia e cola', { span: 'span4' })}{campo('pix_e2e_id', 'EndToEnd Pix')}{campo('instrucao_bancaria', 'Instrução bancária')}
        {campo('autenticacao_bancaria', 'Autenticação')}{campo('codigo_retorno_bancario', 'Código de retorno')}{campo('remessa_externa', 'Remessa externa')}
        <h3 className="span4">Fiscal</h3>
        {campo('classificacao_fiscal', 'Classificação fiscal')}{campo('natureza_receita', 'Natureza da receita')}{campo('classificacao_pagamento', 'Classificação do pagamento')}
        <h3 className="span4">Folha</h3>
        {campo('funcionario_id', 'Funcionário (id)', { tipo: 'number' })}{campo('tomador', 'Tomador')}{campo('cei_obra', 'CEI / CNO da obra')}
        <h3 className="span4">LCDPR</h3>
        {campo('lcdpr_classificacao', 'Classificação')}{campo('lcdpr_participante', 'CPF/CNPJ participante')}
        <label>Tipo de lançamento<select value={comp?.lcdpr_tipo_lancamento ?? ''} onChange={e => setComp({ ...comp, lcdpr_tipo_lancamento: e.target.value })}><option value="">—</option><option value="1">1 · Receita</option><option value="2">2 · Despesa</option><option value="3">3 · Receita da atividade</option></select></label>
        {campo('lcdpr_modalidade', 'Modalidade')}
        <div className="span4 botoes"><button className="primario" onClick={salvarComp}>Salvar integrações</button></div>
      </div>}

      {aba === 'documentos' && <>
        <div className="botoes"><label className="botao">Anexar arquivo<input type="file" hidden onChange={e => {
          const arq = e.target.files?.[0]; if (!arq) return
          const fd = new FormData(); fd.append('arquivo', arq); fd.append('tipo', 'OUTRO')
          exec(() => api(`/financeiro/titulos/${id}/anexos`, { form: fd }))
        }} /></label></div>
        <div className="tabela"><table><thead><tr><th>Arquivo</th><th>Tipo</th><th>Tamanho</th><th>SHA-256</th><th>Data</th><th></th></tr></thead>
          <tbody>{f.anexos.map((a: any) => <tr key={a.id}><td>{a.nome}</td><td>{a.tipo}</td><td>{Math.ceil(a.tamanho / 1024)} KB</td><td style={{ fontFamily: 'monospace', fontSize: 11 }}>{a.hash_sha256.slice(0, 16)}…</td><td>{dataBR(a.criado_em)}</td>
            <td className="acoes"><button className="pequeno" onClick={() => abrirAnexo(a.id)}>Abrir</button>
              <button className="pequeno" onClick={() => exec(() => api(`/financeiro/titulos/anexos/${a.id}`, { method: 'DELETE' }))}>Excluir</button></td></tr>)}</tbody></table>
          {f.anexos.length === 0 && <div className="vazio">Nenhum documento.</div>}</div>
      </>}

      {aba === 'auditoria' && <>
        <h3>Versões</h3>
        <div className="tabela"><table><thead><tr><th>Versão</th><th>Operação</th><th>Motivo</th><th>Data</th><th>O que mudou depois</th></tr></thead>
          <tbody>{f.versoes.map((v: any) => <tr key={v.versao}><td>{v.versao}</td><td>{v.operacao}</td><td>{v.motivo}</td><td>{dataBR(v.criada_em)}</td>
            <td>{Object.entries(v.alteracoes_seguintes).map(([k, d]: any) => `${k}: ${d.de ?? '—'} → ${d.para ?? '—'}`).join('; ')}</td></tr>)}</tbody></table>
          {f.versoes.length === 0 && <div className="vazio">Nenhuma alteração.</div>}</div>
        <h3>Trilha de alterações</h3>
        <div className="tabela"><table><thead><tr><th>Data</th><th>Usuário</th><th>Operação</th><th>Campo</th><th>De</th><th>Para</th></tr></thead>
          <tbody>{f.auditoria.map((a: any, i: number) => <tr key={i}><td>{dataBR(a.data_hora)}</td><td>{a.usuario_id}</td><td>{a.operacao}</td><td>{a.campo}</td><td>{a.de}</td><td>{a.para}</td></tr>)}</tbody></table></div>
      </>}

      {aba === 'linha' && <LinhaDoTempo entidade="TITULO" id={id} />}
      {aba === 'relacionamentos' && <div className="tabela"><table><thead><tr><th>Vínculo</th><th>Sentido</th><th>Título</th><th className="num">Valor</th><th>Status</th></tr></thead>
        <tbody>{f.relacionamentos.map((r: any, i: number) => <tr key={i}><td>{r.tipo}</td><td>{r.sentido === 'ORIGEM' ? 'veio de' : 'gerou'}</td>
          <td>{r.titulo ? `${r.titulo.documento} — ${r.titulo.parceiro}` : `acordo ${r.acordo_id}`}</td><td className="num">{brl(r.valor)}</td><td>{r.titulo?.status}</td></tr>)}</tbody></table>
        {f.relacionamentos.length === 0 && <div className="vazio">Sem títulos relacionados.</div>}</div>}

      {acao?.tipo === 'duplicar' && <Modal estreito titulo="Duplicar título" onFechar={() => setAcao(null)}>
        <div className="form">
          <label className="span2">Novo número (vazio = mesma série, próxima parcela)<input value={acao.numero} onChange={e => setAcao({ ...acao, numero: e.target.value })} /></label>
          <label>Vencimento<input type="date" value={acao.vencimento} onChange={e => setAcao({ ...acao, vencimento: e.target.value })} /></label>
          <label>Valor (vazio = igual)<input type="number" value={acao.valor} onChange={e => setAcao({ ...acao, valor: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => exec(() => api(`/financeiro/titulos/${id}/duplicar`, { body: { vencimento: acao.vencimento, numero: acao.numero || null, valor: acao.valor ? Number(acao.valor) : null } }), () => setAcao(null))}>Duplicar</button></div>
      </Modal>}

      {acao?.tipo === 'desmembrar' && <Modal estreito titulo={`Desmembrar saldo de ${brl(t.saldo)}`} onFechar={() => setAcao(null)}>
        <div className="tabela"><table><thead><tr><th>Vencimento</th><th className="num">Valor</th><th></th></tr></thead>
          <tbody>{acao.parcelas.map((p: any, i: number) => <tr key={i}>
            <td><input type="date" value={p.vencimento} onChange={e => setAcao({ ...acao, parcelas: acao.parcelas.map((x: any, j: number) => j === i ? { ...x, vencimento: e.target.value } : x) })} /></td>
            <td className="num"><input type="number" step="0.01" value={p.valor} onChange={e => setAcao({ ...acao, parcelas: acao.parcelas.map((x: any, j: number) => j === i ? { ...x, valor: e.target.value } : x) })} /></td>
            <td><button className="pequeno" onClick={() => setAcao({ ...acao, parcelas: acao.parcelas.filter((_: any, j: number) => j !== i) })}>×</button></td></tr>)}</tbody></table></div>
        <p>Soma: {brl(acao.parcelas.reduce((s: number, p: any) => s + Number(p.valor || 0), 0))}</p>
        <div className="botoes"><button onClick={() => setAcao({ ...acao, parcelas: [...acao.parcelas, { vencimento: hoje(90), valor: '' }] })}>Adicionar parcela</button>
          <button className="primario" onClick={() => exec(() => api(`/financeiro/titulos/${id}/desmembrar`, { body: { parcelas: acao.parcelas.map((p: any) => ({ vencimento: p.vencimento, valor: Number(p.valor) })) } }), () => setAcao(null))}>Desmembrar</button></div>
      </Modal>}
    </Modal>
  )
}

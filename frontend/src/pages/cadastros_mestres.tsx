import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, getToken } from '../api'
import Modal from '../components/Modal'
import { rotuloCodigo } from '../rotulos'
import { buscarCep, enderecoDoCep } from '../cep'

async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}
function useLista<T = any>(caminho: string) {
  const [itens, setItens] = useState<T[]>([])
  const recarregar = useCallback(() => { api<T[]>(caminho).then(setItens).catch(() => undefined) }, [caminho])
  useEffect(recarregar, [recarregar])
  return [itens, recarregar] as const
}
async function abrirArquivo(caminho: string) {
  const r = await fetch(`/api${caminho}`, { headers: { Authorization: `Bearer ${getToken()}` } })
  if (r.ok) window.open(URL.createObjectURL(await r.blob()), '_blank')
}
const Situacao = ({ s }: { s: string }) =>
  <span className={`status ${['HOMOLOGADO', 'VIGENTE', 'BAIXO', 'APROVADO'].includes(s) ? 'FATURADO' : ['VENCIDO', 'SUSPENSO', 'REPROVADO', 'ALTO'].includes(s) ? 'CANCELADO' : 'ABERTO'}`}>{rotuloCodigo(s)}</span>
const SelParceiro = ({ filtro, value, onChange }: { filtro: string; value: number | null; onChange: (id: number) => void }) => {
  const [lista] = useLista(`/cadastros/parceiros?${filtro}=true&ativo=true`)
  return <select value={value ?? ''} onChange={e => onChange(Number(e.target.value))}>
    <option value="">Selecione…</option>{lista.map((p: any) => <option key={p.id} value={p.id}>{p.nome} — {p.cpf_cnpj}</option>)}</select>
}

// ---- Fornecedores: homologação, documentos, avaliação e bancos (ERP-0013) ---------------------

export function Fornecedores() {
  const [id, setId] = useState<number | null>(null)
  const [f, setF] = useState<any | null>(null)
  const [condicoes] = useLista('/cadastros/condicoes-pagamento')
  const [hom, setHom] = useState<any | null>(null)
  const [doc, setDoc] = useState<any | null>(null)
  const [aval, setAval] = useState<any | null>(null)
  const [sit, setSit] = useState<any | null>(null)
  const [vencendo] = useLista('/cadastros/fornecedores/documentos-vencendo')
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { if (id) api(`/cadastros/fornecedores/${id}/ficha`).then(setF).catch(e => setErro(e.message)) }, [id])
  useEffect(carregar, [carregar])
  const h = f?.homologacao
  const enviarDoc = () => tentar(() => {
    const fd = new FormData()
    for (const k of ['tipo', 'numero', 'emissao', 'validade']) if (doc[k]) fd.append(k, doc[k])
    fd.append('obrigatorio', doc.obrigatorio ? 'sim' : 'nao')
    if (doc.arquivo) fd.append('arquivo', doc.arquivo)
    return api(`/cadastros/fornecedores/${id}/documentos`, { form: fd })
  }, setErro, () => { setDoc(null); carregar() })
  return (
    <>
      <div className="topo"><h1>Fornecedores — homologação</h1>
        <div className="botoes" style={{ marginTop: 0 }}><SelParceiro filtro="eh_fornecedor" value={id} onChange={setId} /></div></div>
      {erro && <div className="erro">{erro}</div>}
      {!id && <div className="card vazio orientacao">Escolha um fornecedor acima para ver a homologação, os documentos obrigatórios e o que bloqueia compras e pagamentos.</div>}{/* claude-2: orientação enquanto nada foi escolhido */}
      {vencendo.length > 0 && <div className="aviso">{vencendo.length} documento(s) de fornecedor vencido(s) ou vencendo em 30 dias:{' '}
        {vencendo.slice(0, 5).map((d: any) => `${d.fornecedor} (${d.tipo} ${dataBR(d.validade)})`).join('; ')}</div>}
      <p className="muted">Fornecedor suspenso, reprovado, com bloqueio de compra ou com documento obrigatório vencido não está apto para compra. O bloqueio de
        pagamento trava a programação de pagamentos e as solicitações vindas pela API. As contas bancárias são os favorecidos do Bancário.</p>
      {f && <>
        <div className="cards">
          <div className="card kpi"><div className="rotulo">Situação</div><div className="valor"><Situacao s={h?.situacao ?? 'SEM PROCESSO'} /></div></div>
          <div className={`card kpi${f.apto_para_compra ? '' : ' alerta'}`}><div className="rotulo">Apto para compra</div><div className="valor">{f.apto_para_compra ? 'sim' : 'não'}</div></div>
          <div className={`card kpi${f.certidoes_vigentes ? '' : ' alerta'}`}><div className="rotulo">Certidões</div><div className="valor">{f.certidoes_vigentes ? 'vigentes' : 'vencidas'}</div></div>
          <div className={`card kpi${f.indice.alerta ? ' alerta' : ''}`}><div className="rotulo">Nota (12 meses)</div><div className="valor">{f.indice.nota ?? '—'} <small>({f.indice.avaliacoes})</small></div></div>
        </div>
        {f.motivo && <div className="erro">{f.motivo}</div>}
        <div className="botoes">
          <button onClick={() => setHom({ categoria: h?.categoria ?? '', risco_compliance: h?.risco_compliance ?? 'MEDIO', bloqueio_compra: h?.bloqueio_compra ?? false, bloqueio_pagamento: h?.bloqueio_pagamento ?? false, motivo_bloqueio: h?.motivo_bloqueio ?? '', moeda: h?.moeda ?? 'BRL', condicao_id: h?.condicao_id ?? null, validade: h?.validade ?? '', observacao: h?.observacao ?? '' })}>Dados de homologação</button>
          <button className="primario" onClick={() => setSit({ situacao: 'HOMOLOGADO', motivo: '' })}>Mudar situação</button>
          <button onClick={() => setDoc({ tipo: 'CND_FEDERAL', numero: '', emissao: '', validade: '', obrigatorio: true, arquivo: null })}>Novo documento</button>
          <button onClick={() => setAval({ qualidade: 4, prazo: 4, preco: 4, atendimento: 4, comentario: '' })}>Avaliar</button>
        </div>
        <h2>Documentos e certidões</h2>
        <div className="tabela"><table>
          <thead><tr><th>Tipo</th><th>Número</th><th>Emissão</th><th>Validade</th><th>Obrigatório</th><th>Situação</th><th></th></tr></thead>
          <tbody>{f.documentos.map((d: any) => (
            <tr key={d.id}><td>{d.tipo}</td><td>{d.numero}</td><td>{dataBR(d.emissao)}</td><td>{dataBR(d.validade)}</td><td>{d.obrigatorio ? 'sim' : 'não'}</td><td><Situacao s={d.situacao} /></td>
              <td className="acoes">{d.tem_arquivo && <button className="pequeno" onClick={() => abrirArquivo(`/cadastros/fornecedores/documentos/${d.id}/arquivo`)}>Abrir</button>}
                <button className="pequeno" onClick={() => tentar(() => api(`/cadastros/fornecedores/documentos/${d.id}`, { method: 'DELETE' }), setErro, carregar)}>Excluir</button></td></tr>
          ))}</tbody>
        </table>{f.documentos.length === 0 && <div className="vazio">Nenhum documento.</div>}</div>
        <h2>Bancos do fornecedor</h2>
        <div className="tabela"><table>
          <thead><tr><th>Banco</th><th>Agência</th><th>Conta</th><th>Titular</th><th>Chave Pix</th><th>Titularidade</th><th>Aprovação</th></tr></thead>
          <tbody>{f.bancos.map((b: any) => (
            <tr key={b.id} className={b.mesmo_titular ? '' : 'alerta'}><td>{b.banco}</td><td>{b.agencia}</td><td>{b.conta}{b.conta_dv && `-${b.conta_dv}`}</td><td>{b.titular}<div className="muted">{b.documento_titular}</div></td>
              <td>{b.chave_pix}</td><td>{b.titularidade_conferida ? 'conferida' : b.mesmo_titular ? 'mesmo CNPJ' : 'titular diferente'}</td><td><Situacao s={b.status} /></td></tr>
          ))}</tbody>
        </table>{f.bancos.length === 0 && <div className="vazio">Sem conta cadastrada — cadastre em Bancário → Convênios e favorecidos.</div>}</div>
        <h2>Avaliações</h2>
        <div className="tabela"><table>
          <thead><tr><th>Data</th><th className="num">Qualidade</th><th className="num">Prazo</th><th className="num">Preço</th><th className="num">Atendimento</th><th className="num">Nota</th><th>Comentário</th></tr></thead>
          <tbody>{f.avaliacoes.map((a: any) => <tr key={a.id}><td>{dataBR(a.data)}</td><td className="num">{a.qualidade}</td><td className="num">{a.prazo}</td><td className="num">{a.preco}</td><td className="num">{a.atendimento}</td><td className="num">{a.nota}</td><td>{a.comentario}</td></tr>)}</tbody>
        </table></div>
      </>}

      {hom && <Modal titulo="Dados de homologação" onFechar={() => setHom(null)} largo>
        <div className="form">
          <label className="span2">Categoria de fornecimento<input value={hom.categoria} onChange={e => setHom({ ...hom, categoria: e.target.value })} /></label>
          <label>Risco de compliance<select value={hom.risco_compliance} onChange={e => setHom({ ...hom, risco_compliance: e.target.value })}><option>BAIXO</option><option>MEDIO</option><option>ALTO</option></select></label>
          <label>Moeda<input value={hom.moeda} maxLength={3} onChange={e => setHom({ ...hom, moeda: e.target.value.toUpperCase() })} /></label>
          <label className="span2">Prazo de pagamento<select value={hom.condicao_id ?? ''} onChange={e => setHom({ ...hom, condicao_id: e.target.value ? Number(e.target.value) : null })}><option value="">—</option>{condicoes.map((c: any) => <option key={c.id} value={c.id}>{c.codigo} {c.descricao}</option>)}</select></label>
          <label>Revisar até<input type="date" value={hom.validade} onChange={e => setHom({ ...hom, validade: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={hom.bloqueio_compra} onChange={e => setHom({ ...hom, bloqueio_compra: e.target.checked })} /> Bloquear compras</label>
          <label className="check"><input type="checkbox" checked={hom.bloqueio_pagamento} onChange={e => setHom({ ...hom, bloqueio_pagamento: e.target.checked })} /> Bloquear pagamentos</label>
          <label className="span3">Motivo do bloqueio<input value={hom.motivo_bloqueio} onChange={e => setHom({ ...hom, motivo_bloqueio: e.target.value })} /></label>
          <label className="span4">Observação<textarea value={hom.observacao} onChange={e => setHom({ ...hom, observacao: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/cadastros/fornecedores/${id}/homologacao`, { method: 'PUT', body: {
          ...hom, validade: hom.validade || null, motivo_bloqueio: hom.motivo_bloqueio || null, categoria: hom.categoria || null, observacao: hom.observacao || null } }), setErro, () => { setHom(null); carregar() })}>Salvar</button></div>
      </Modal>}

      {sit && <Modal titulo="Situação do fornecedor" onFechar={() => setSit(null)}>
        <div className="form">
          <label>Situação<select value={sit.situacao} onChange={e => setSit({ ...sit, situacao: e.target.value })}>{['EM_HOMOLOGACAO', 'HOMOLOGADO', 'SUSPENSO', 'REPROVADO'].map(s => <option key={s}>{s}</option>)}</select></label>
          <label className="span3">Motivo<input value={sit.motivo} onChange={e => setSit({ ...sit, motivo: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/cadastros/fornecedores/${id}/homologacao/situacao`, { body: { ...sit, motivo: sit.motivo || null } }), setErro, () => { setSit(null); carregar() })}>Confirmar</button></div>
      </Modal>}

      {doc && <Modal titulo="Novo documento" onFechar={() => setDoc(null)}>
        <div className="form">
          <label>Tipo<select value={doc.tipo} onChange={e => setDoc({ ...doc, tipo: e.target.value })}>{['CND_FEDERAL', 'FGTS', 'TRABALHISTA', 'ESTADUAL', 'MUNICIPAL', 'CONTRATO_SOCIAL', 'ALVARA', 'OUTRO'].map(t => <option key={t}>{t}</option>)}</select></label>
          <label>Número<input value={doc.numero} onChange={e => setDoc({ ...doc, numero: e.target.value })} /></label>
          <label>Emissão<input type="date" value={doc.emissao} onChange={e => setDoc({ ...doc, emissao: e.target.value })} /></label>
          <label>Validade<input type="date" value={doc.validade} onChange={e => setDoc({ ...doc, validade: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={doc.obrigatorio} onChange={e => setDoc({ ...doc, obrigatorio: e.target.checked })} /> Obrigatório</label>
          <label className="span3">Arquivo<input type="file" onChange={e => setDoc({ ...doc, arquivo: e.target.files?.[0] ?? null })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={enviarDoc}>Salvar</button></div>
      </Modal>}

      {aval && <Modal titulo="Avaliar fornecedor (1 a 5)" onFechar={() => setAval(null)}>
        <div className="form">
          {(['qualidade', 'prazo', 'preco', 'atendimento'] as const).map(k => <label key={k}>{{ qualidade: 'Qualidade', prazo: 'Prazo', preco: 'Preço', atendimento: 'Atendimento' }[k]}
            <input type="number" min={1} max={5} value={aval[k]} onChange={e => setAval({ ...aval, [k]: Number(e.target.value) })} /></label>)}
          <label className="span4">Comentário<input value={aval.comentario} onChange={e => setAval({ ...aval, comentario: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/cadastros/fornecedores/${id}/avaliacoes`, { body: { ...aval, comentario: aval.comentario || null } }), setErro, () => { setAval(null); carregar() })}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- Crédito de clientes (ERP-0014) ------------------------------------------------------------

export function CreditoClientes() {
  const [id, setId] = useState<number | null>(null)
  const [d, setD] = useState<any | null>(null)
  const [valor, setValor] = useState('')
  const [condicao, setCondicao] = useState<number | null>(null)
  const [condicoes] = useLista('/cadastros/condicoes-pagamento')
  const [vendedores] = useLista('/cadastros/vendedores')
  const [par, setPar] = useState<any | null>(null)
  const [perfil, setPerfil] = useState<any | null>(null)
  const [limites, setLimites] = useState<any[] | null>(null)
  const [bloqueio, setBloqueio] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    if (!id) return
    const ps = new URLSearchParams({ valor: valor || '0', ...(condicao ? { condicao_id: String(condicao) } : {}) })
    api(`/cadastros/clientes/${id}/credito?${ps}`).then(setD).catch(e => setErro(e.message))
  }, [id, valor, condicao])
  useEffect(carregar, [carregar])
  useEffect(() => { api('/cadastros/credito/parametros').then(setPar).catch(() => undefined) }, [])
  const nomeCond = (cid: number) => condicoes.find((c: any) => c.id === cid)?.descricao ?? cid
  return (
    <>
      <div className="topo"><h1>Crédito de clientes</h1>
        <div className="botoes" style={{ marginTop: 0 }}><SelParceiro filtro="eh_cliente" value={id} onChange={setId} /></div></div>
      {erro && <div className="erro">{erro}</div>}
      {par && <div className="filtros">
        <strong>Regras para todos:</strong>
        <label className="check">Bloquear com vencido há mais de<input type="number" style={{ width: 70 }} value={par.bloquear_com_vencido_dias ?? ''} onChange={e => setPar({ ...par, bloquear_com_vencido_dias: e.target.value ? Number(e.target.value) : null })} /> dias</label>
        <label className="check"><input type="checkbox" checked={par.bloquear_risco_alto} onChange={e => setPar({ ...par, bloquear_risco_alto: e.target.checked })} /> Bloquear risco alto</label>
        <label className="check"><input type="checkbox" checked={par.exigir_limite} onChange={e => setPar({ ...par, exigir_limite: e.target.checked })} /> Exigir limite cadastrado</label>
        <button className="pequeno" onClick={() => tentar(() => api('/cadastros/credito/parametros', { method: 'PUT', body: { bloquear_com_vencido_dias: par.bloquear_com_vencido_dias, bloquear_risco_alto: par.bloquear_risco_alto, exigir_limite: par.exigir_limite } }), setErro, carregar)}>Salvar regras</button>
      </div>}
      {d && <>
        <div className="cards">
          <div className="card kpi"><div className="rotulo">Limite geral</div><div className="valor">{d.parceiro.limite_credito > 0 ? brl(d.parceiro.limite_credito) : '—'}</div></div>
          <div className="card kpi"><div className="rotulo">Em aberto</div><div className="valor">{brl(d.em_aberto)}</div></div>
          <div className="card kpi"><div className="rotulo">Disponível</div><div className="valor">{d.disponivel == null ? '—' : brl(d.disponivel)}</div></div>
          <div className={`card kpi${d.risco.risco === 'ALTO' ? ' alerta' : ''}`}><div className="rotulo">Risco de inadimplência</div><div className="valor"><Situacao s={d.risco.risco} /></div></div>
        </div>
        <p className="muted">Últimos 12 meses: {d.risco.pagamentos_12m} pagamento(s), atraso médio de {d.risco.atraso_medio_dias} dia(s), {d.risco.percentual_pago_com_atraso}% pagos com atraso;
          vencido em aberto {brl(d.risco.vencido_em_aberto)}.</p>
        <div className="filtros">
          <strong>Simular venda a prazo:</strong>
          <label className="campo">Valor<input type="number" value={valor} onChange={e => setValor(e.target.value)} /></label>
          <label className="campo">Condição<select value={condicao ?? ''} onChange={e => setCondicao(e.target.value ? Number(e.target.value) : null)}><option value="">—</option>{condicoes.map((c: any) => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
          <span className={d.simulacao.aprovado ? 'status FATURADO' : 'status CANCELADO'}>{d.simulacao.aprovado ? 'APROVADO' : 'RECUSADO'}</span>
        </div>
        {d.simulacao.motivos.map((m: string, i: number) => <div key={i} className="erro">{m}</div>)}
        <div className="botoes">
          <button onClick={() => setPerfil({ vendedor_id: d.perfil?.vendedor_id ?? null, condicao_id: d.perfil?.condicao_id ?? null, tabela_preco_id: d.perfil?.tabela_preco_id ?? null, canal: d.perfil?.canal ?? '', segmento: d.perfil?.segmento ?? '', observacao: d.perfil?.observacao ?? '' })}>Perfil comercial</button>
          <button onClick={() => setLimites(d.limites_condicao.map((l: any) => ({ condicao_id: l.condicao_id, limite: l.limite })))}>Limites por condição</button>
          <button className="primario" onClick={() => setBloqueio({ motivo: '', inicio: '', fim: '' })}>Bloquear crédito</button>
        </div>
        {d.perfil && <p className="muted">Vendedor: {vendedores.find((v: any) => v.id === d.perfil.vendedor_id)?.nome ?? '—'} · canal {d.perfil.canal ?? '—'} · condição padrão {d.perfil.condicao_id ? nomeCond(d.perfil.condicao_id) : '—'}</p>}
        {d.limites_condicao.length > 0 && <p className="muted">Limites por condição: {d.limites_condicao.map((l: any) => `${nomeCond(l.condicao_id)} ${brl(l.limite)}`).join(' · ')}</p>}
        <h2>Bloqueios</h2>
        <div className="tabela"><table>
          <thead><tr><th>Motivo</th><th>Início</th><th>Fim</th><th>Situação</th><th></th></tr></thead>
          <tbody>{d.bloqueios.map((b: any) => <tr key={b.id}><td>{b.motivo}</td><td>{dataBR(b.inicio)}</td><td>{dataBR(b.fim)}</td><td>{b.ativo ? 'ativo' : `desbloqueado em ${dataBR(b.desbloqueado_em)}`}</td>
            <td className="acoes">{b.ativo && <button className="pequeno" onClick={() => tentar(() => api(`/cadastros/clientes/bloqueios/${b.id}/desbloquear`, { method: 'POST' }), setErro, carregar)}>Desbloquear</button>}</td></tr>)}</tbody>
        </table>{d.bloqueios.length === 0 && <div className="vazio">Nenhum bloqueio.</div>}</div>
      </>}

      {perfil && <Modal titulo="Perfil comercial" onFechar={() => setPerfil(null)}>
        <div className="form">
          <label className="span2">Vendedor<select value={perfil.vendedor_id ?? ''} onChange={e => setPerfil({ ...perfil, vendedor_id: e.target.value ? Number(e.target.value) : null })}><option value="">—</option>{vendedores.map((v: any) => <option key={v.id} value={v.id}>{v.nome}</option>)}</select></label>
          <label className="span2">Condição padrão<select value={perfil.condicao_id ?? ''} onChange={e => setPerfil({ ...perfil, condicao_id: e.target.value ? Number(e.target.value) : null })}><option value="">—</option>{condicoes.map((c: any) => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
          <label>Canal<input value={perfil.canal} onChange={e => setPerfil({ ...perfil, canal: e.target.value })} /></label>
          <label>Segmento<input value={perfil.segmento} onChange={e => setPerfil({ ...perfil, segmento: e.target.value })} /></label>
          <label className="span4">Observação<textarea value={perfil.observacao} onChange={e => setPerfil({ ...perfil, observacao: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/cadastros/clientes/${id}/perfil`, { method: 'PUT', body: { ...perfil, canal: perfil.canal || null, segmento: perfil.segmento || null, observacao: perfil.observacao || null } }), setErro, () => { setPerfil(null); carregar() })}>Salvar</button></div>
      </Modal>}

      {limites && <Modal titulo="Limites por condição de pagamento" onFechar={() => setLimites(null)}>
        <p className="muted">Teto do total em aberto para vender nesta condição (além do limite geral).</p>
        <div className="tabela"><table>
          <thead><tr><th>Condição</th><th className="num">Limite</th><th></th></tr></thead>
          <tbody>{limites.map((l, i) => <tr key={i}>
            <td><select value={l.condicao_id ?? ''} onChange={e => setLimites(limites.map((x, j) => j === i ? { ...x, condicao_id: Number(e.target.value) } : x))}><option value="">—</option>{condicoes.map((c: any) => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></td>
            <td className="num"><input type="number" value={l.limite} onChange={e => setLimites(limites.map((x, j) => j === i ? { ...x, limite: e.target.value } : x))} /></td>
            <td><button className="pequeno" onClick={() => setLimites(limites.filter((_, j) => j !== i))}>×</button></td></tr>)}</tbody>
        </table></div>
        <div className="botoes"><button onClick={() => setLimites([...limites, { condicao_id: null, limite: '' }])}>Adicionar</button>
          <button className="primario" onClick={() => tentar(() => api(`/cadastros/clientes/${id}/limites-condicao`, { method: 'PUT', body: limites.filter(l => l.condicao_id).map(l => ({ condicao_id: l.condicao_id, limite: Number(l.limite) })) }), setErro, () => { setLimites(null); carregar() })}>Salvar</button></div>
      </Modal>}

      {bloqueio && <Modal titulo="Bloquear crédito" onFechar={() => setBloqueio(null)}>
        <div className="form">
          <label className="span4">Motivo<input value={bloqueio.motivo} onChange={e => setBloqueio({ ...bloqueio, motivo: e.target.value })} /></label>
          <label>Início<input type="date" value={bloqueio.inicio} onChange={e => setBloqueio({ ...bloqueio, inicio: e.target.value })} /></label>
          <label>Fim<input type="date" value={bloqueio.fim} onChange={e => setBloqueio({ ...bloqueio, fim: e.target.value })} /></label>
        </div>
        <p className="muted">O desbloqueio é feito por outra pessoa.</p>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/cadastros/clientes/${id}/bloqueios`, { body: { motivo: bloqueio.motivo, inicio: bloqueio.inicio || null, fim: bloqueio.fim || null } }), setErro, () => { setBloqueio(null); carregar() })}>Bloquear</button></div>
      </Modal>}
    </>
  )
}

// ---- Contatos e endereços (ERP-0015) --------------------------------------------------------

export function ContatosEnderecos() {
  const [id, setId] = useState<number | null>(null)
  const [contatos, setContatos] = useState<any[]>([])
  const [enderecos, setEnderecos] = useState<any[]>([])
  const [contato, setContato] = useState<any | null>(null)
  const [endereco, setEndereco] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    if (!id) return
    api<any[]>(`/cadastros/parceiros/${id}/contatos`).then(setContatos).catch(e => setErro(e.message))
    api<any[]>(`/cadastros/parceiros/${id}/enderecos`).then(setEnderecos).catch(e => setErro(e.message))
  }, [id])
  useEffect(carregar, [carregar])
  const salvarContato = () => tentar(() => api(contato.id ? `/cadastros/contatos/${contato.id}` : `/cadastros/parceiros/${id}/contatos`, { method: contato.id ? 'PUT' : 'POST', body: {
    nome: contato.nome, papel: contato.papel, cargo: contato.cargo || null, email: contato.email || null, telefone: contato.telefone || null,
    principal: contato.principal, inicio_vigencia: contato.inicio_vigencia || null, fim_vigencia: contato.fim_vigencia || null, ativo: contato.ativo } }), setErro, () => { setContato(null); carregar() })
  const salvarEndereco = () => tentar(() => api(endereco.id ? `/cadastros/enderecos/${endereco.id}` : `/cadastros/parceiros/${id}/enderecos`, { method: endereco.id ? 'PUT' : 'POST', body: {
    tipo: endereco.tipo, descricao: endereco.descricao || null, cep: endereco.cep || null, logradouro: endereco.logradouro, numero: endereco.numero || null,
    complemento: endereco.complemento || null, bairro: endereco.bairro || null, cidade: endereco.cidade, uf: endereco.uf, codigo_ibge: endereco.codigo_ibge || null,
    principal: endereco.principal, ativo: endereco.ativo } }), setErro, () => { setEndereco(null); carregar() })
  return (
    <>
      <div className="topo"><h1>Contatos e endereços</h1>
        <div className="botoes" style={{ marginTop: 0 }}><SelParceiro filtro="ativo" value={id} onChange={setId} /></div></div>
      {erro && <div className="erro">{erro}</div>}
      {!id && <div className="card vazio orientacao">Escolha um cliente ou fornecedor acima para ver e editar os contatos por papel e os endereços de entrega e cobrança.</div>}{/* claude-2: orientação enquanto nada foi escolhido */}
      <p className="muted">Um contato principal por papel e um endereço principal por tipo. O endereço principal de faturamento passa a ser o endereço fiscal do
        parceiro (NF-e); ele não muda de UF enquanto a inscrição estadual for de outra.</p>
      {id && <>
        <div className="topo"><h2>Contatos</h2><div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setContato({ nome: '', papel: 'COMERCIAL', cargo: '', email: '', telefone: '', principal: false, inicio_vigencia: '', fim_vigencia: '', ativo: true })}>Novo contato</button></div></div>
        <div className="tabela"><table>
          <thead><tr><th>Nome</th><th>Papel</th><th>Cargo</th><th>E-mail</th><th>Telefone</th><th>Principal</th><th>Vigência</th><th></th></tr></thead>
          <tbody>{contatos.map(c => <tr key={c.id}><td>{c.nome}</td><td>{c.papel}</td><td>{c.cargo}</td><td>{c.email}</td><td>{c.telefone}</td><td>{c.principal ? '★' : ''}</td>
            <td>{dataBR(c.inicio_vigencia)}{c.fim_vigencia && ` a ${dataBR(c.fim_vigencia)}`}</td>
            <td className="acoes"><button className="pequeno" onClick={() => setContato({ ...c, cargo: c.cargo ?? '', email: c.email ?? '', telefone: c.telefone ?? '', inicio_vigencia: c.inicio_vigencia ?? '', fim_vigencia: c.fim_vigencia ?? '' })}>Editar</button>
              <button className="pequeno" onClick={() => tentar(() => api(`/cadastros/contatos/${c.id}`, { method: 'DELETE' }), setErro, carregar)}>Excluir</button></td></tr>)}</tbody>
        </table>{contatos.length === 0 && <div className="vazio">Nenhum contato.</div>}</div>
        <div className="topo" style={{ marginTop: 16 }}><h2>Endereços</h2><div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setEndereco({ tipo: 'ENTREGA', descricao: '', cep: '', logradouro: '', numero: '', complemento: '', bairro: '', cidade: '', uf: '', codigo_ibge: '', principal: false, ativo: true })}>Novo endereço</button></div></div>
        <div className="tabela"><table>
          <thead><tr><th>Tipo</th><th>Descrição</th><th>Endereço</th><th>Cidade/UF</th><th>CEP</th><th>Principal</th><th></th></tr></thead>
          <tbody>{enderecos.map(e => <tr key={e.id}><td>{e.tipo}</td><td>{e.descricao}</td><td>{e.logradouro}, {e.numero} {e.complemento}{e.bairro && ` — ${e.bairro}`}</td><td>{e.cidade}/{e.uf}</td><td>{e.cep}</td><td>{e.principal ? '★' : ''}</td>
            <td className="acoes"><button className="pequeno" onClick={() => setEndereco(Object.fromEntries(Object.entries(e).map(([k, v]) => [k, v ?? ''])))}>Editar</button>
              <button className="pequeno" onClick={() => tentar(() => api(`/cadastros/enderecos/${e.id}`, { method: 'DELETE' }), setErro, carregar)}>Excluir</button></td></tr>)}</tbody>
        </table>{enderecos.length === 0 && <div className="vazio">Só o endereço do cadastro do parceiro.</div>}</div>
      </>}

      {contato && <Modal titulo={contato.id ? 'Contato' : 'Novo contato'} onFechar={() => setContato(null)}>
        <div className="form">
          <label className="span2">Nome<input value={contato.nome} onChange={e => setContato({ ...contato, nome: e.target.value })} /></label>
          <label>Papel<select value={contato.papel} onChange={e => setContato({ ...contato, papel: e.target.value })}>{['COMERCIAL', 'FINANCEIRO', 'FISCAL', 'COBRANCA', 'ENTREGA', 'COMPRAS', 'DIRETORIA'].map(p => <option key={p}>{p}</option>)}</select></label>
          <label>Cargo<input value={contato.cargo} onChange={e => setContato({ ...contato, cargo: e.target.value })} /></label>
          <label className="span2">E-mail<input value={contato.email} onChange={e => setContato({ ...contato, email: e.target.value })} /></label>
          <label>Telefone<input value={contato.telefone} onChange={e => setContato({ ...contato, telefone: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={contato.principal} onChange={e => setContato({ ...contato, principal: e.target.checked })} /> Principal</label>
          <label>Início<input type="date" value={contato.inicio_vigencia} onChange={e => setContato({ ...contato, inicio_vigencia: e.target.value })} /></label>
          <label>Fim<input type="date" value={contato.fim_vigencia} onChange={e => setContato({ ...contato, fim_vigencia: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={salvarContato}>Salvar</button></div>
      </Modal>}

      {endereco && <Modal titulo={endereco.id ? 'Endereço' : 'Novo endereço'} onFechar={() => setEndereco(null)} largo>
        <div className="form">
          <label>Tipo<select value={endereco.tipo} onChange={e => setEndereco({ ...endereco, tipo: e.target.value })}>{['ENTREGA', 'COBRANCA', 'FATURAMENTO', 'RETIRADA', 'OBRA'].map(t => <option key={t}>{t}</option>)}</select></label>
          <label className="span2">Descrição<input value={endereco.descricao} onChange={e => setEndereco({ ...endereco, descricao: e.target.value })} /></label>
          <label>CEP<input value={endereco.cep} maxLength={8} onChange={e => {
            const cep = e.target.value.replace(/\D/g, '')
            setEndereco({ ...endereco, cep })
            // CEP completo traz logradouro, bairro, cidade, UF e IBGE (se o CEP não mudou enquanto a consulta voltava)
            buscarCep(cep).then(r => { if (r) setEndereco((atual: any) => (atual && atual.cep === cep ? { ...atual, ...enderecoDoCep(r, atual) } : atual)) })
          }} /></label>
          <label className="span3">Logradouro<input value={endereco.logradouro} onChange={e => setEndereco({ ...endereco, logradouro: e.target.value })} /></label>
          <label>Número<input value={endereco.numero} onChange={e => setEndereco({ ...endereco, numero: e.target.value })} /></label>
          <label className="span2">Complemento<input value={endereco.complemento} onChange={e => setEndereco({ ...endereco, complemento: e.target.value })} /></label>
          <label className="span2">Bairro<input value={endereco.bairro} onChange={e => setEndereco({ ...endereco, bairro: e.target.value })} /></label>
          <label className="span2">Cidade<input value={endereco.cidade} onChange={e => setEndereco({ ...endereco, cidade: e.target.value })} /></label>
          <label>UF<input value={endereco.uf} maxLength={2} onChange={e => setEndereco({ ...endereco, uf: e.target.value.toUpperCase() })} /></label>
          <label>Código IBGE<input value={endereco.codigo_ibge} maxLength={7} onChange={e => setEndereco({ ...endereco, codigo_ibge: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={endereco.principal} onChange={e => setEndereco({ ...endereco, principal: e.target.checked })} /> Principal do tipo</label>
        </div>
        <div className="botoes"><button className="primario" onClick={salvarEndereco}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- Marcas, famílias e coleções (ERP-0017) -----------------------------------------------------

export function MarcasFamilias() {
  const [aba, setAba] = useState<'marcas' | 'familias' | 'colecoes' | 'produto'>('marcas')
  const [marcas, recMarcas] = useLista('/cadastros/marcas')
  const [familias, recFam] = useLista('/cadastros/familias')
  const [colecoes, recCol] = useLista('/cadastros/colecoes')
  const [produtos] = useLista('/cadastros/produtos?ativo=true')
  const [form, setForm] = useState<any | null>(null)
  const [prodId, setProdId] = useState<number | null>(null)
  const [cls, setCls] = useState<any | null>(null)
  const [daMarca, setDaMarca] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregarProduto = useCallback(() => {
    if (prodId) api<any>(`/cadastros/produtos/${prodId}/classificacao`).then(r => setCls({ ...r, edit: { marca_id: r.classificacao?.marca_id ?? null, familia_id: r.classificacao?.familia_id ?? null, colecao_id: r.classificacao?.colecao_id ?? null, codigo_legado: r.classificacao?.codigo_legado ?? '', vigencia_inicio: r.classificacao?.vigencia_inicio ?? '', vigencia_fim: r.classificacao?.vigencia_fim ?? '' } })).catch(e => setErro(e.message))
  }, [prodId])
  useEffect(carregarProduto, [carregarProduto])
  const caminho = aba === 'marcas' ? '/cadastros/marcas' : aba === 'familias' ? '/cadastros/familias' : '/cadastros/colecoes'
  const recarregar = () => { recMarcas(); recFam(); recCol() }
  const nome = (l: readonly any[], id: number | null) => l.find(x => x.id === id)?.nome ?? '—'
  const salvar = () => tentar(() => {
    const { id, imagem_nome, ...body } = form
    for (const k of Object.keys(body)) if (body[k] === '') body[k] = null
    return api(id ? `${caminho}/${id}` : caminho, { method: id ? 'PUT' : 'POST', body })
  }, setErro, () => { setForm(null); recarregar() })
  const enviarImagem = (url: string, arquivo: File, depois: () => void) => tentar(() => { const fd = new FormData(); fd.append('arquivo', arquivo); return api(url, { form: fd }) }, setErro, depois)
  const novo = { marcas: { codigo: '', nome: '', fabricante_id: null, pais_origem: '', situacao: 'ATIVA' }, familias: { codigo: '', nome: '', nivel: 'FAMILIA', pai_id: null, ativo: true }, colecoes: { codigo: '', nome: '', marca_id: null, lancamento: '', descontinuacao: '' } }
  return (
    <>
      <div className="topo"><h1>Marcas e famílias</h1>
        {aba !== 'produto' && <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ ...novo[aba] })}>Novo</button></div>}</div>
      {erro && <div className="erro">{erro}</div>}
      <div className="abas">{(['marcas', 'familias', 'colecoes', 'produto'] as const).map(a => <button key={a} className={aba === a ? 'ativa' : ''} onClick={() => setAba(a)}>{{ marcas: 'Marcas', familias: 'Famílias', colecoes: 'Coleções', produto: 'Classificar produto' }[a]}</button>)}</div>
      {aba === 'marcas' && <div className="tabela"><table>
        <thead><tr><th>Código</th><th>Marca</th><th>País</th><th>Situação</th><th>Imagem</th><th></th></tr></thead>
        <tbody>{marcas.map((m: any) => <tr key={m.id}><td>{m.codigo}</td><td>{m.nome}</td><td>{m.pais_origem}</td><td>{m.situacao}</td>
          <td>{m.imagem_nome ? <button className="pequeno" onClick={() => abrirArquivo(`/cadastros/marcas/${m.id}/imagem`)}>Ver</button> : '—'}</td>
          <td className="acoes"><button className="pequeno" onClick={() => setForm({ ...m, pais_origem: m.pais_origem ?? '' })}>Editar</button>
            <label className="botao pequeno">Imagem<input type="file" accept="image/*" hidden onChange={e => e.target.files?.[0] && enviarImagem(`/cadastros/marcas/${m.id}/imagem`, e.target.files[0], recarregar)} /></label>
            <button className="pequeno" onClick={() => tentar(async () => setDaMarca({ marca: m, produtos: await api(`/cadastros/marcas/${m.id}/produtos`) }), setErro)}>Produtos</button></td></tr>)}</tbody>
      </table></div>}
      {aba === 'familias' && <div className="tabela"><table>
        <thead><tr><th>Código</th><th>Nome</th><th>Nível</th><th>Superior</th><th></th></tr></thead>
        <tbody>{familias.map((f: any) => <tr key={f.id}><td>{f.codigo}</td><td style={{ paddingLeft: 8 + 16 * ['FAMILIA', 'GRUPO', 'SUBGRUPO', 'LINHA'].indexOf(f.nivel) }}>{f.nome}</td><td>{f.nivel}</td><td>{nome(familias, f.pai_id)}</td>
          <td className="acoes"><button className="pequeno" onClick={() => setForm(f)}>Editar</button></td></tr>)}</tbody>
      </table></div>}
      {aba === 'colecoes' && <div className="tabela"><table>
        <thead><tr><th>Código</th><th>Coleção</th><th>Marca</th><th>Lançamento</th><th>Descontinuação</th><th></th></tr></thead>
        <tbody>{colecoes.map((c: any) => <tr key={c.id}><td>{c.codigo}</td><td>{c.nome}</td><td>{nome(marcas, c.marca_id)}</td><td>{dataBR(c.lancamento)}</td><td>{dataBR(c.descontinuacao)}</td>
          <td className="acoes"><button className="pequeno" onClick={() => setForm({ ...c, lancamento: c.lancamento ?? '', descontinuacao: c.descontinuacao ?? '' })}>Editar</button></td></tr>)}</tbody>
      </table></div>}
      {aba === 'produto' && <>
        <div className="filtros"><label className="campo">Produto<select value={prodId ?? ''} onChange={e => setProdId(Number(e.target.value))}><option value="">Selecione…</option>{produtos.map((p: any) => <option key={p.id} value={p.id}>{p.codigo} {p.descricao}</option>)}</select></label></div>
        {cls && <>
          {cls.familia_caminho.length > 0 && <p className="muted">{cls.familia_caminho.join(' › ')}</p>}
          <div className="form">
            <label>Marca<select value={cls.edit.marca_id ?? ''} onChange={e => setCls({ ...cls, edit: { ...cls.edit, marca_id: e.target.value ? Number(e.target.value) : null } })}><option value="">—</option>{marcas.map((m: any) => <option key={m.id} value={m.id}>{m.nome}</option>)}</select></label>
            <label>Família / linha<select value={cls.edit.familia_id ?? ''} onChange={e => setCls({ ...cls, edit: { ...cls.edit, familia_id: e.target.value ? Number(e.target.value) : null } })}><option value="">—</option>{familias.map((f: any) => <option key={f.id} value={f.id}>{f.nivel} {f.nome}</option>)}</select></label>
            <label>Coleção<select value={cls.edit.colecao_id ?? ''} onChange={e => setCls({ ...cls, edit: { ...cls.edit, colecao_id: e.target.value ? Number(e.target.value) : null } })}><option value="">—</option>{colecoes.map((c: any) => <option key={c.id} value={c.id}>{c.nome}</option>)}</select></label>
            <label>Código legado<input value={cls.edit.codigo_legado} onChange={e => setCls({ ...cls, edit: { ...cls.edit, codigo_legado: e.target.value } })} /></label>
            <label>Vigência inicial<input type="date" value={cls.edit.vigencia_inicio} onChange={e => setCls({ ...cls, edit: { ...cls.edit, vigencia_inicio: e.target.value } })} /></label>
            <label>Vigência final<input type="date" value={cls.edit.vigencia_fim} onChange={e => setCls({ ...cls, edit: { ...cls.edit, vigencia_fim: e.target.value } })} /></label>
          </div>
          <div className="botoes">
            <label className="botao">Adicionar imagem<input type="file" accept="image/*" hidden onChange={e => e.target.files?.[0] && enviarImagem(`/cadastros/produtos/${prodId}/imagens`, e.target.files[0], carregarProduto)} /></label>
            <button className="primario" onClick={() => tentar(() => api(`/cadastros/produtos/${prodId}/classificacao`, { method: 'PUT', body: { ...cls.edit, codigo_legado: cls.edit.codigo_legado || null, vigencia_inicio: cls.edit.vigencia_inicio || null, vigencia_fim: cls.edit.vigencia_fim || null } }), setErro, carregarProduto)}>Salvar classificação</button></div>
          {cls.imagens.length > 0 && <p>{cls.imagens.map((i: any) => <span key={i.id} style={{ marginRight: 12 }}>
            <button className="pequeno" onClick={() => abrirArquivo(`/cadastros/produtos/imagens/${i.id}`)}>{i.principal ? '★ ' : ''}{i.nome}</button>
            <button className="pequeno" onClick={() => tentar(() => api(`/cadastros/produtos/imagens/${i.id}`, { method: 'DELETE' }), setErro, carregarProduto)}>×</button></span>)}</p>}
        </>}
      </>}

      {daMarca && <Modal titulo={`Produtos da marca ${daMarca.marca.nome}`} onFechar={() => setDaMarca(null)} largo>
        <div className="tabela"><table>
          <thead><tr><th>SKU</th><th>Descrição</th><th>Família</th><th>Vigência</th></tr></thead>
          <tbody>{daMarca.produtos.map((p: any) => <tr key={p.produto_id}><td>{p.codigo}</td><td>{p.descricao}</td><td>{p.familia}</td><td>{dataBR(p.vigencia_inicio)}{p.vigencia_fim && ` a ${dataBR(p.vigencia_fim)}`}</td></tr>)}</tbody>
        </table>{daMarca.produtos.length === 0 && <div className="vazio">Nenhum produto classificado nesta marca.</div>}</div>
      </Modal>}

      {form && <Modal titulo={form.id ? 'Editar' : 'Novo'} onFechar={() => setForm(null)}>
        <div className="form">
          <label>Código<input value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label>
          <label className="span3">Nome<input value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
          {aba === 'marcas' && <><label>País de origem<input value={form.pais_origem} onChange={e => setForm({ ...form, pais_origem: e.target.value })} /></label>
            <label>Situação<select value={form.situacao} onChange={e => setForm({ ...form, situacao: e.target.value })}><option>ATIVA</option><option>INATIVA</option></select></label></>}
          {aba === 'familias' && <><label>Nível<select value={form.nivel} onChange={e => setForm({ ...form, nivel: e.target.value })}>{['FAMILIA', 'GRUPO', 'SUBGRUPO', 'LINHA'].map(n => <option key={n}>{n}</option>)}</select></label>
            <label className="span2">Superior<select value={form.pai_id ?? ''} onChange={e => setForm({ ...form, pai_id: e.target.value ? Number(e.target.value) : null })}><option value="">—</option>{familias.filter((f: any) => f.id !== form.id).map((f: any) => <option key={f.id} value={f.id}>{f.nivel} {f.nome}</option>)}</select></label></>}
          {aba === 'colecoes' && <><label>Marca<select value={form.marca_id ?? ''} onChange={e => setForm({ ...form, marca_id: e.target.value ? Number(e.target.value) : null })}><option value="">—</option>{marcas.map((m: any) => <option key={m.id} value={m.id}>{m.nome}</option>)}</select></label>
            <label>Lançamento<input type="date" value={form.lancamento} onChange={e => setForm({ ...form, lancamento: e.target.value })} /></label>
            <label>Descontinuação<input type="date" value={form.descontinuacao} onChange={e => setForm({ ...form, descontinuacao: e.target.value })} /></label></>}
        </div>
        <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- Unidades de medida (ERP-0018) -------------------------------------------------------------

export function Unidades() {
  const [unidades, recUn] = useLista('/cadastros/unidades')
  const [conversoes, recConv] = useLista('/cadastros/conversoes')
  const [semCadastro, recSem] = useLista('/cadastros/unidades/sem-cadastro')
  const [produtos] = useLista('/cadastros/produtos?ativo=true')
  const [form, setForm] = useState<any | null>(null)
  const [conv, setConv] = useState<any | null>(null)
  const [teste, setTeste] = useState({ quantidade: '1', origem: 'CX', destino: 'UN', produto_id: '' })
  const [res, setRes] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const recarregar = () => { recUn(); recConv(); recSem() }
  const prod = (id: number | null) => produtos.find((p: any) => p.id === id)?.codigo ?? 'todos'
  return (
    <>
      <div className="topo"><h1>Unidades de medida</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => tentar(() => api('/cadastros/unidades/padrao', { method: 'POST' }), setErro, recarregar)}>Carregar unidades padrão</button>
          <button className="primario" onClick={() => setForm({ sigla: '', descricao: '', dimensao: 'QUANTIDADE', casas_decimais: 0, permite_fracao: false, unidade_tributavel: '', ativa: true })}>Nova unidade</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      {semCadastro.length > 0 && <div className="aviso">Unidades usadas em produtos sem cadastro: {semCadastro.map((u: any) => `${u.sigla} (${u.produtos})`).join(', ')}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Sigla</th><th>Descrição</th><th>Dimensão</th><th>Casas</th><th>Fração</th><th>Unid. tributável</th><th></th></tr></thead>
        <tbody>{unidades.map((u: any) => <tr key={u.id}><td>{u.sigla}</td><td>{u.descricao}</td><td>{u.dimensao}</td><td>{u.casas_decimais}</td><td>{u.permite_fracao ? 'sim' : 'não'}</td><td>{u.unidade_tributavel}</td>
          <td className="acoes"><button className="pequeno" onClick={() => setForm({ ...u, unidade_tributavel: u.unidade_tributavel ?? '' })}>Editar</button></td></tr>)}</tbody>
      </table>{unidades.length === 0 && <div className="vazio">Nenhuma unidade — carregue as padrão.</div>}</div>

      <div className="topo" style={{ marginTop: 16 }}><h2>Conversões</h2><div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setConv({ origem: '', destino: '', fator: '', produto_id: null })}>Nova conversão</button></div></div>
      <div className="tabela"><table>
        <thead><tr><th>De</th><th>Para</th><th className="num">Fator</th><th>Produto</th><th></th></tr></thead>
        <tbody>{conversoes.map((c: any) => <tr key={c.id}><td>1 {c.origem}</td><td>{c.destino}</td><td className="num">{Number(c.fator)}</td><td>{prod(c.produto_id)}</td>
          <td className="acoes"><button className="pequeno" onClick={() => tentar(() => api(`/cadastros/conversoes/${c.id}`, { method: 'DELETE' }), setErro, recarregar)}>Excluir</button></td></tr>)}</tbody>
      </table></div>
      <div className="filtros" style={{ marginTop: 12 }}>
        <label className="campo">Quantidade<input type="number" value={teste.quantidade} onChange={e => setTeste({ ...teste, quantidade: e.target.value })} /></label>
        <label className="campo">De<input value={teste.origem} onChange={e => setTeste({ ...teste, origem: e.target.value.toUpperCase() })} /></label>
        <label className="campo">Para<input value={teste.destino} onChange={e => setTeste({ ...teste, destino: e.target.value.toUpperCase() })} /></label>
        <label className="campo">Produto<select value={teste.produto_id} onChange={e => setTeste({ ...teste, produto_id: e.target.value })}><option value="">—</option>{produtos.map((p: any) => <option key={p.id} value={p.id}>{p.codigo}</option>)}</select></label>
        <button onClick={() => tentar(async () => { const p = new URLSearchParams({ quantidade: teste.quantidade, origem: teste.origem, destino: teste.destino, ...(teste.produto_id ? { produto_id: teste.produto_id } : {}) }); setRes(await api(`/cadastros/unidades/converter?${p}`)) }, setErro)}>Converter</button>
        {res && <strong>{Number(res.convertida)} {res.destino}</strong>}
      </div>

      {form && <Modal titulo={form.id ? `Unidade ${form.sigla}` : 'Nova unidade'} onFechar={() => setForm(null)}>
        <div className="form">
          <label>Sigla<input value={form.sigla} maxLength={6} onChange={e => setForm({ ...form, sigla: e.target.value.toUpperCase() })} /></label>
          <label className="span3">Descrição<input value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
          <label>Dimensão<select value={form.dimensao} onChange={e => setForm({ ...form, dimensao: e.target.value })}>{['QUANTIDADE', 'MASSA', 'VOLUME', 'COMPRIMENTO', 'AREA', 'TEMPO'].map(d => <option key={d}>{d}</option>)}</select></label>
          <label>Casas decimais<input type="number" min={0} max={6} value={form.casas_decimais} onChange={e => setForm({ ...form, casas_decimais: Number(e.target.value) })} /></label>
          <label>Unid. tributável<input value={form.unidade_tributavel} maxLength={6} onChange={e => setForm({ ...form, unidade_tributavel: e.target.value.toUpperCase() })} /></label>
          <label className="check"><input type="checkbox" checked={form.permite_fracao} onChange={e => setForm({ ...form, permite_fracao: e.target.checked })} /> Aceita fração</label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => { const { id, criado_em, atualizado_em, ...body } = form; return api(id ? `/cadastros/unidades/${id}` : '/cadastros/unidades', { method: id ? 'PUT' : 'POST', body: { ...body, unidade_tributavel: body.unidade_tributavel || null } }) }, setErro, () => { setForm(null); recarregar() })}>Salvar</button></div>
      </Modal>}

      {conv && <Modal titulo="Nova conversão" onFechar={() => setConv(null)}>
        <div className="form">
          <label>1 unidade de<input value={conv.origem} onChange={e => setConv({ ...conv, origem: e.target.value.toUpperCase() })} /></label>
          <label>equivale a (fator)<input type="number" step="0.000001" value={conv.fator} onChange={e => setConv({ ...conv, fator: e.target.value })} /></label>
          <label>de<input value={conv.destino} onChange={e => setConv({ ...conv, destino: e.target.value.toUpperCase() })} /></label>
          <label>Só para o produto<select value={conv.produto_id ?? ''} onChange={e => setConv({ ...conv, produto_id: e.target.value ? Number(e.target.value) : null })}><option value="">todos</option>{produtos.map((p: any) => <option key={p.id} value={p.id}>{p.codigo} {p.descricao}</option>)}</select></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/cadastros/conversoes', { body: { ...conv, fator: Number(conv.fator) } }), setErro, () => { setConv(null); recarregar() })}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- Classificações fiscais (ERP-0023) ----------------------------------------------------------

export function ClassificacoesFiscais() {
  const [lista, recarregar] = useLista('/cadastros/classificacoes-fiscais')
  const [pendencias, recPend] = useLista('/cadastros/classificacoes-fiscais/pendencias')
  const [form, setForm] = useState<any | null>(null)
  const [ufs, setUfs] = useState<any | null>(null)
  const [cons, setCons] = useState({ ncm: '', uf_origem: '', uf_destino: '' })
  const [res, setRes] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const vazio = { codigo: '', ncm: '', descricao: '', cest: '', regime: 'TODOS', operacao: 'AMBAS', cfop_interno: '', cfop_interestadual: '', beneficio_fiscal: '', natureza_economica: '', tipo_documento: '', aliquota_ipi: '', vigencia_inicio: '', vigencia_fim: '' }
  const salvar = () => tentar(() => {
    const { id, criado_em, atualizado_em, ...body } = form
    for (const k of Object.keys(body)) if (body[k] === '') body[k] = null
    if (body.aliquota_ipi != null) body.aliquota_ipi = Number(body.aliquota_ipi)
    return api(id ? `/cadastros/classificacoes-fiscais/${id}` : '/cadastros/classificacoes-fiscais', { method: id ? 'PUT' : 'POST', body })
  }, setErro, () => { setForm(null); recarregar(); recPend() })
  return (
    <>
      <div className="topo"><h1>Classificações fiscais</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ ...vazio })}>Nova classificação</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Uma classificação por NCM em cada período (por regime e operação), com CFOP sugerido, CEST, benefício (cBenef), IPI e as alíquotas de ICMS, MVA e
        FCP por par de UFs.</p>
      {pendencias.length > 0 && <div className="aviso">{pendencias.length} produto(s) sem NCM ou sem classificação vigente: {pendencias.slice(0, 8).map((p: any) => p.codigo).join(', ')}{pendencias.length > 8 ? '…' : ''}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Código</th><th>NCM</th><th>Descrição</th><th>CEST</th><th>CFOP int./inter.</th><th>Regime</th><th>Vigência</th><th></th></tr></thead>
        <tbody>{lista.map((c: any) => <tr key={c.id}><td>{c.codigo}</td><td>{c.ncm}</td><td>{c.descricao}</td><td>{c.cest}</td><td>{c.cfop_interno}/{c.cfop_interestadual}</td><td>{c.regime} · {c.operacao}</td>
          <td>{dataBR(c.vigencia_inicio)}{c.vigencia_fim ? ` a ${dataBR(c.vigencia_fim)}` : ' →'}</td>
          <td className="acoes"><button className="pequeno" onClick={() => setForm(Object.fromEntries(Object.entries(c).map(([k, v]) => [k, v ?? ''])))}>Editar</button>
            <button className="pequeno" onClick={() => tentar(async () => setUfs({ id: c.id, codigo: c.codigo, regras: await api(`/cadastros/classificacoes-fiscais/${c.id}/ufs`) }), setErro)}>Regras por UF</button></td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma classificação.</div>}</div>
      <div className="filtros" style={{ marginTop: 12 }}>
        <strong>Consultar:</strong>
        <label className="campo">NCM<input value={cons.ncm} maxLength={8} onChange={e => setCons({ ...cons, ncm: e.target.value })} /></label>
        <label className="campo">UF origem<input value={cons.uf_origem} maxLength={2} onChange={e => setCons({ ...cons, uf_origem: e.target.value.toUpperCase() })} /></label>
        <label className="campo">UF destino<input value={cons.uf_destino} maxLength={2} onChange={e => setCons({ ...cons, uf_destino: e.target.value.toUpperCase() })} /></label>
        <button onClick={() => tentar(async () => setRes(await api(`/cadastros/classificacoes-fiscais/consulta?${new URLSearchParams(cons)}`)), setErro)}>Consultar</button>
        {res && <span>{res.classificacao}: CFOP {res.cfop ?? '—'} · ICMS {res.aliquota_icms ?? '—'}% · MVA {res.mva ?? '—'} · FCP {res.fcp ?? '—'}{res.excecao && ` · ${res.excecao}`}</span>}
      </div>

      {form && <Modal titulo={form.id ? `Classificação ${form.codigo}` : 'Nova classificação'} onFechar={() => setForm(null)} largo>
        <div className="form">
          <label>Código<input value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label>
          <label>NCM<input value={form.ncm} maxLength={8} onChange={e => setForm({ ...form, ncm: e.target.value.replace(/\D/g, '') })} /></label>
          <label className="span2">Descrição<input value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
          <label>CEST<input value={form.cest} maxLength={7} onChange={e => setForm({ ...form, cest: e.target.value })} /></label>
          <label>Regime<select value={form.regime} onChange={e => setForm({ ...form, regime: e.target.value })}><option>TODOS</option><option>NORMAL</option><option>SIMPLES</option></select></label>
          <label>Operação<select value={form.operacao} onChange={e => setForm({ ...form, operacao: e.target.value })}><option>AMBAS</option><option>ENTRADA</option><option>SAIDA</option></select></label>
          <label>Documento<select value={form.tipo_documento} onChange={e => setForm({ ...form, tipo_documento: e.target.value })}><option value="">—</option><option>NFE</option><option>NFCE</option><option>NFSE</option></select></label>
          <label>CFOP interno<input value={form.cfop_interno} maxLength={4} onChange={e => setForm({ ...form, cfop_interno: e.target.value })} /></label>
          <label>CFOP interestadual<input value={form.cfop_interestadual} maxLength={4} onChange={e => setForm({ ...form, cfop_interestadual: e.target.value })} /></label>
          <label>Benefício (cBenef)<input value={form.beneficio_fiscal} onChange={e => setForm({ ...form, beneficio_fiscal: e.target.value })} /></label>
          <label>IPI (%)<input type="number" value={form.aliquota_ipi} onChange={e => setForm({ ...form, aliquota_ipi: e.target.value })} /></label>
          <label className="span2">Natureza econômica<input value={form.natureza_economica} onChange={e => setForm({ ...form, natureza_economica: e.target.value })} /></label>
          <label>Vigência inicial<input type="date" value={form.vigencia_inicio} onChange={e => setForm({ ...form, vigencia_inicio: e.target.value })} /></label>
          <label>Vigência final<input type="date" value={form.vigencia_fim} onChange={e => setForm({ ...form, vigencia_fim: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}

      {ufs && <Modal titulo={`Regras por UF — ${ufs.codigo}`} onFechar={() => setUfs(null)} largo>
        <div className="tabela"><table>
          <thead><tr><th>Origem</th><th>Destino</th><th className="num">ICMS %</th><th className="num">MVA %</th><th className="num">FCP %</th><th>Exceção</th><th></th></tr></thead>
          <tbody>{ufs.regras.map((r: any, i: number) => {
            const set = (k: string, v: any) => setUfs({ ...ufs, regras: ufs.regras.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x) })
            return <tr key={i}><td><input value={r.uf_origem} maxLength={2} onChange={e => set('uf_origem', e.target.value.toUpperCase())} /></td>
              <td><input value={r.uf_destino} maxLength={2} onChange={e => set('uf_destino', e.target.value.toUpperCase())} /></td>
              <td className="num"><input type="number" value={r.aliquota_icms} onChange={e => set('aliquota_icms', e.target.value)} /></td>
              <td className="num"><input type="number" value={r.mva ?? ''} onChange={e => set('mva', e.target.value)} /></td>
              <td className="num"><input type="number" value={r.fcp ?? ''} onChange={e => set('fcp', e.target.value)} /></td>
              <td><input value={r.excecao ?? ''} onChange={e => set('excecao', e.target.value)} /></td>
              <td><button className="pequeno" onClick={() => setUfs({ ...ufs, regras: ufs.regras.filter((_: any, j: number) => j !== i) })}>×</button></td></tr>
          })}</tbody>
        </table></div>
        <div className="botoes"><button onClick={() => setUfs({ ...ufs, regras: [...ufs.regras, { uf_origem: '', uf_destino: '', aliquota_icms: '', mva: '', fcp: '', excecao: '' }] })}>Adicionar UF</button>
          <button className="primario" onClick={() => tentar(() => api(`/cadastros/classificacoes-fiscais/${ufs.id}/ufs`, { method: 'PUT', body: ufs.regras.map((r: any) => ({
            uf_origem: r.uf_origem, uf_destino: r.uf_destino, aliquota_icms: Number(r.aliquota_icms), mva: r.mva === '' || r.mva == null ? null : Number(r.mva),
            fcp: r.fcp === '' || r.fcp == null ? null : Number(r.fcp), excecao: r.excecao || null })) }), setErro, () => setUfs(null))}>Salvar</button></div>
      </Modal>}
    </>
  )
}

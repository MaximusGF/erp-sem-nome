import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, brl, dataBR } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { Kpi, Situacao } from '../components/FichaDominio'
import { rotuloCodigo } from '../rotulos'

/** Governança de dados mestres (v5 domínio 02): caixa de entrada, duplicidades, conflitos de dados, regras de
 *  qualidade versionadas e Cadastro 360. */
const C = '/cadastros'

function useMensagens() {
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const exec = async (fn: () => Promise<any>, msg: string, depois?: () => void) => {
    try { setErro(''); setOk(''); const r = await fn(); setOk(msg); depois?.(); return r ?? true } catch (e: any) { setErro(e.message); return false }
  }
  return { erro, ok, exec, Avisos: () => <>{erro && <div className="erro">{erro}</div>}{ok && <div className="ok">{ok}</div>}</> }
}

export function GovernancaCadastros() {
  const [aba, setAba] = useState<'caixa' | 'duplicidades' | 'conflitos' | 'regras'>('caixa')
  return (
    <>
      <div className="topo"><h1>Governança de dados mestres</h1></div>
      <p className="muted">Nenhum cadastro é publicado sem verificação de unicidade e autorização de outra pessoa; nome parecido nunca basta para fundir;
        importação e integração não sobrescrevem cadastro homologado em silêncio; regra de qualidade nova não reescreve avaliação antiga.</p>
      <div className="abas">{([['caixa', 'Caixa de entrada'], ['duplicidades', 'Duplicidades'], ['conflitos', 'Conflitos de dados'], ['regras', 'Regras de qualidade']] as const)
        .map(([k, v]) => <button key={k} className={aba === k ? 'ativa' : ''} onClick={() => setAba(k)}>{v}</button>)}</div>
      {aba === 'caixa' && <CaixaEntrada />}
      {aba === 'duplicidades' && <Duplicidades />}
      {aba === 'conflitos' && <Conflitos />}
      {aba === 'regras' && <RegrasQualidade />}
    </>
  )
}

const CAMPOS_PARCEIRO = [['tipo_pessoa', 'Pessoa (F/J)'], ['cpf_cnpj', 'CPF/CNPJ'], ['nome', 'Nome/razão social'], ['nome_fantasia', 'Nome fantasia'], ['email', 'E-mail'],
  ['telefone', 'Telefone'], ['cep', 'CEP'], ['cidade', 'Cidade'], ['uf', 'UF']]
const CAMPOS_PRODUTO = [['codigo', 'Código'], ['descricao', 'Descrição'], ['unidade', 'Unidade'], ['ncm', 'NCM'], ['gtin', 'GTIN/EAN']]

function CaixaEntrada() {
  const { pode } = useAuth()
  const { exec, Avisos } = useMensagens()
  const [lista, setLista] = useState<any[]>([])
  const [usuarios, setUsuarios] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [novo, setNovo] = useState<any | null>(null)
  const [acao, setAcao] = useState<any | null>(null)
  const carregar = useCallback(() => {
    api<any[]>(`${C}/casos`).then(l => { setLista(l); setSel((s: any) => s && l.find(x => x.id === s.id)) }).catch(() => setLista([]))
  }, [])
  useEffect(() => { carregar(); api<any[]>('/usuarios').then(l => setUsuarios(l.filter(u => u.ativo !== false))).catch(() => setUsuarios([])) }, [carregar])
  const agir = (c: any, a: string, dados: any = {}, msg = 'Feito.') => exec(() => api(`${C}/casos/${c.id}/${a}`, { body: { versao: c.versao, ...dados } }), msg, carregar)
  const campos = (e: string) => e === 'PARCEIRO' ? CAMPOS_PARCEIRO : CAMPOS_PRODUTO
  return <>
    <Avisos />
    <div className="topo"><h2>Pedidos de cadastro</h2>{pode('CAD_GOVERNANCA', 'incluir') && <button className="primario" onClick={() => setNovo({ entidade: 'PARCEIRO', origem: 'MANUAL', dados: { tipo_pessoa: 'J', uf: 'AM' } })}>Novo pedido</button>}</div>
    <div className="cards">{['RECEBIDO', 'VERIFICADO', 'EM_CONCILIACAO', 'HOMOLOGADO'].map(e => <Kpi key={e} rotulo={rotuloCodigo(e)} valor={lista.filter(x => x.estado === e).length} />)}</div>
    <table><thead><tr><th>#</th><th>Entidade</th><th>Identificação</th><th>Origem</th><th>Responsável</th><th>Solicitante</th><th>Situação</th></tr></thead>
      <tbody>{lista.map(c => <tr key={c.id} className={sel?.id === c.id ? 'selecionada' : ''} style={{ cursor: 'pointer' }} onClick={() => setSel(c)}>
        <td>{c.id}</td><td>{rotuloCodigo(c.entidade)}</td><td>{c.dados.nome ?? c.dados.descricao} <span className="muted">{c.dados.cpf_cnpj ?? c.dados.codigo}</span></td>
        <td>{rotuloCodigo(c.origem)}</td><td>{c.responsavel ?? '—'}</td><td>{c.solicitante}</td><td><Situacao s={c.estado} /></td></tr>)}</tbody></table>
    {lista.length === 0 && <div className="vazio">Nenhum pedido.</div>}
    {sel && <div className="card" style={{ marginTop: 16 }}>
      <div className="topo"><h3>Pedido {sel.id} <Situacao s={sel.estado} /></h3><div className="botoes" style={{ marginTop: 0 }}>
        {['RECEBIDO', 'VERIFICADO', 'EM_CONCILIACAO'].includes(sel.estado) && pode('CAD_GOVERNANCA', 'validar') && <>
          <button onClick={() => setAcao({ tipo: 'atribuir', responsavel_id: '' })}>Atribuir</button>
          <button onClick={() => setAcao({ tipo: 'encaminhar', responsavel_id: '', texto: '' })}>Encaminhar</button>
          <button onClick={() => agir(sel, 'validar', {}, 'Verificação feita.')}>Validar</button></>}
        {sel.estado === 'EM_CONCILIACAO' && pode('CAD_GOVERNANCA', 'validar') && <button onClick={() => setAcao({ tipo: 'conciliar', vincular_id: null, texto: '' })}>Conciliar</button>}
        {sel.estado === 'VERIFICADO' && pode('CAD_GOVERNANCA', 'homologar') && <button className="primario" onClick={() => agir(sel, 'homologar', {}, 'Homologado.')}>Homologar</button>}
        {sel.estado === 'HOMOLOGADO' && pode('CAD_GOVERNANCA', 'publicar') && <button className="primario" onClick={() => agir(sel, 'publicar', {}, 'Cadastro publicado.')}>Publicar</button>}
        {!['PUBLICADO', 'REJEITADO'].includes(sel.estado) && pode('CAD_GOVERNANCA', 'validar') && <button className="perigo" onClick={() => setAcao({ tipo: 'rejeitar', texto: '' })}>Rejeitar</button>}
      </div></div>
      <table><tbody>{campos(sel.entidade).map(([k, r]) => <tr key={k}><th>{r}</th><td>{String(sel.dados[k] ?? '—')}</td></tr>)}</tbody></table>
      {sel.verificacao && <>
        <h4>Verificação de unicidade</h4>
        {sel.verificacao.exatas.length === 0 && sel.verificacao.suspeitas.length === 0 && <div className="ok">Nenhuma correspondência.</div>}
        {[...sel.verificacao.exatas.map((x: any) => ({ ...x, tipo: 'exata' })), ...sel.verificacao.suspeitas.map((x: any) => ({ ...x, tipo: 'suspeita' }))].map((x: any) =>
          <div key={`${x.tipo}-${x.id}`} className={x.tipo === 'exata' ? 'erro' : 'muted'}>{x.tipo === 'exata' ? 'Mesmo identificador' : 'Suspeita'}: {x.nome} (#{x.id}) — {x.evidencia}</div>)}
      </>}
      {sel.decisao_conciliacao && <p><strong>Conciliação:</strong> {sel.decisao_conciliacao}</p>}
      {sel.registro_id && sel.entidade === 'PARCEIRO' && <p><Link to={`/cadastros/parceiros/${sel.registro_id}/360`}>Abrir Cadastro 360</Link></p>}
      <ul className="muted">{sel.historico.map((h: any, i: number) => <li key={i}>{new Date(h.em).toLocaleString('pt-BR')} — {h.usuario}: {h.acao}{h.detalhe ? ` (${h.detalhe})` : ''}</li>)}</ul>
    </div>}
    {novo && <Modal titulo="Novo pedido de cadastro" onFechar={() => setNovo(null)}>
      <div className="form">
        <label>Entidade<select value={novo.entidade} onChange={e => setNovo({ ...novo, entidade: e.target.value, dados: e.target.value === 'PARCEIRO' ? { tipo_pessoa: 'J', uf: 'AM' } : { unidade: 'UN' } })}>
          <option value="PARCEIRO">Cliente/fornecedor</option><option value="PRODUTO">Produto</option></select></label>
        <label>Origem<select value={novo.origem} onChange={e => setNovo({ ...novo, origem: e.target.value })}>{['MANUAL', 'PORTAL', 'INTEGRACAO', 'IMPORTACAO'].map(o => <option key={o} value={o}>{rotuloCodigo(o)}</option>)}</select></label>
        {campos(novo.entidade).map(([k, r]) => <label key={k}>{r}<input value={novo.dados[k] ?? ''} onChange={e => setNovo({ ...novo, dados: { ...novo.dados, [k]: e.target.value || undefined } })} /></label>)}
        {novo.entidade === 'PARCEIRO' && <>
          <label className="check"><input type="checkbox" checked={novo.dados.eh_cliente !== false} onChange={e => setNovo({ ...novo, dados: { ...novo.dados, eh_cliente: e.target.checked } })} />Cliente</label>
          <label className="check"><input type="checkbox" checked={!!novo.dados.eh_fornecedor} onChange={e => setNovo({ ...novo, dados: { ...novo.dados, eh_fornecedor: e.target.checked } })} />Fornecedor</label></>}
      </div>
      <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`${C}/casos`, { body: novo }), 'Pedido recebido.', carregar)) setNovo(null) }}>Registrar</button></div>
    </Modal>}
    {acao && sel && <Modal titulo={rotuloCodigo(acao.tipo)} onFechar={() => setAcao(null)} estreito>
      {['atribuir', 'encaminhar'].includes(acao.tipo) && <label>Responsável<select value={acao.responsavel_id} onChange={e => setAcao({ ...acao, responsavel_id: Number(e.target.value) })}><option value="">—</option>
        {usuarios.map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></label>}
      {acao.tipo === 'conciliar' && <label>Decisão<select value={acao.vincular_id ?? ''} onChange={e => setAcao({ ...acao, vincular_id: Number(e.target.value) || null })}>
        <option value="">É um cadastro novo</option>
        {[...(sel.verificacao?.exatas ?? []), ...(sel.verificacao?.suspeitas ?? [])].map((x: any) => <option key={x.id} value={x.id}>É o mesmo que {x.nome} (#{x.id})</option>)}</select></label>}
      {acao.tipo !== 'atribuir' && <label>{acao.tipo === 'conciliar' ? 'Análise (15+ caracteres)' : 'Motivo (10+ caracteres)'}<textarea rows={3} value={acao.texto} onChange={e => setAcao({ ...acao, texto: e.target.value })} /></label>}
      <div className="botoes"><button className="primario" onClick={async () => { const { tipo, ...d } = acao; if (await agir(sel, tipo, d)) setAcao(null) }}>Confirmar</button></div>
    </Modal>}
  </>
}

function Duplicidades() {
  const { pode } = useAuth()
  const { exec, Avisos } = useMensagens()
  const [lista, setLista] = useState<any[]>([])
  const [falso, setFalso] = useState<any | null>(null)
  const [fusao, setFusao] = useState<any | null>(null)
  const carregar = useCallback(() => { api<any[]>(`${C}/duplicidades`).then(setLista).catch(() => setLista([])) }, [])
  useEffect(carregar, [carregar])
  return <>
    <Avisos />
    <p className="muted">Pares com evidência. Fusão só com a mesma raiz de CNPJ e e-mail ou telefone iguais; ela vira proposta de saneamento aprovada por outra pessoa e
      o duplicado fica como alias histórico do principal.</p>
    <table><thead><tr><th>Cadastro A</th><th>Cadastro B</th><th>Evidências</th><th></th></tr></thead>
      <tbody>{lista.map((x, i) => <tr key={i}>
        <td><Link to={`/cadastros/parceiros/${x.a.id}/360`}>{x.a.nome}</Link><div className="muted">{x.a.documento} · {x.a.email ?? '—'}</div></td>
        <td><Link to={`/cadastros/parceiros/${x.b.id}/360`}>{x.b.nome}</Link><div className="muted">{x.b.documento} · {x.b.email ?? '—'}</div></td>
        <td>{x.evidencias.join(', ')}{x.observacao && <div className="muted">{x.observacao}</div>}</td>
        <td className="acoes">{pode('CAD_GOVERNANCA', 'validar') && <button className="pequeno" onClick={() => setFalso({ a_id: x.a.id, b_id: x.b.id, motivo: '' })}>Falso positivo</button>}
          {x.fusao_permitida && pode('CAD_PARCEIROS', 'alterar') && <button className="pequeno primario" onClick={() => setFusao({ x, principal: x.a.id, justificativa: `Mesma raiz de CNPJ e ${x.evidencias.filter((e: string) => e.startsWith('mesmo')).join(' e ')}` })}>Propor fusão</button>}</td></tr>)}</tbody></table>
    {lista.length === 0 && <div className="vazio">Nenhum par suspeito.</div>}
    {falso && <Modal titulo="Marcar falso positivo" onFechar={() => setFalso(null)} estreito>
      <label>Motivo (15+ caracteres)<textarea rows={3} value={falso.motivo} onChange={e => setFalso({ ...falso, motivo: e.target.value })} /></label>
      <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`${C}/duplicidades/falso-positivo`, { body: falso }), 'Par marcado como falso positivo.', carregar)) setFalso(null) }}>Confirmar</button></div>
    </Modal>}
    {fusao && <Modal titulo="Propor fusão" onFechar={() => setFusao(null)} estreito>
      <label>Cadastro principal (o outro é inativado)<select value={fusao.principal} onChange={e => setFusao({ ...fusao, principal: Number(e.target.value) })}>
        <option value={fusao.x.a.id}>{fusao.x.a.nome} ({fusao.x.a.documento})</option><option value={fusao.x.b.id}>{fusao.x.b.nome} ({fusao.x.b.documento})</option></select></label>
      <label>Justificativa<textarea rows={2} value={fusao.justificativa} onChange={e => setFusao({ ...fusao, justificativa: e.target.value })} /></label>
      <div className="botoes"><button className="primario" onClick={async () => {
        const dup = fusao.principal === fusao.x.a.id ? fusao.x.b.id : fusao.x.a.id
        if (await exec(() => api(`${C}/saneamento`, { body: { tipo: 'INATIVAR_DUPLICADO', parceiro_id: dup, principal_id: fusao.principal, justificativa: fusao.justificativa } }), 'Proposta enviada ao saneamento (aprovação de outra pessoa).', carregar)) setFusao(null)
      }}>Propor</button></div>
    </Modal>}
  </>
}

function Conflitos() {
  const { pode } = useAuth()
  const { exec, Avisos } = useMensagens()
  const [estado, setEstado] = useState('PENDENTE')
  const [lista, setLista] = useState<any[]>([])
  const [dec, setDec] = useState<any | null>(null)
  const carregar = useCallback(() => { api<any[]>(`${C}/conflitos-dados?estado=${estado}`).then(setLista).catch(() => setLista([])) }, [estado])
  useEffect(carregar, [carregar])
  return <>
    <Avisos />
    <div className="topo"><div className="abas">{['PENDENTE', 'ACEITO', 'MANTIDO', 'SUPERADO'].map(e => <button key={e} className={estado === e ? 'ativa' : ''} onClick={() => setEstado(e)}>{rotuloCodigo(e)}</button>)}</div>
      {pode('CAD_GOVERNANCA', 'validar') && <button onClick={() => exec(() => api(`${C}/conflitos-dados/reprocessar`, { method: 'POST' }), 'Conflitos reprocessados.', carregar)}>Reprocessar</button>}</div>
    <table><thead><tr><th>Registro</th><th>Campo</th><th>Valor atual (homologado)</th><th>Valor recebido</th><th>Origem</th><th>Em</th><th></th></tr></thead>
      <tbody>{lista.map(x => <tr key={x.id}><td>{x.entidade === 'PARCEIRO' ? <Link to={`/cadastros/parceiros/${x.registro_id}/360`}>{x.registro}</Link> : x.registro}</td>
        <td>{rotuloCodigo(x.campo)}</td><td>{x.valor_atual ?? '—'}</td><td><strong>{x.valor_recebido}</strong></td><td>{x.origem}</td><td>{dataBR(x.criado_em)}</td>
        <td>{x.estado === 'PENDENTE' && pode('CAD_GOVERNANCA', 'homologar') ? <button className="pequeno" onClick={() => setDec({ x, aceitar: false, justificativa: '' })}>Decidir</button>
          : x.decidido_por && <span className="muted">{x.decidido_por}: {x.justificativa}</span>}</td></tr>)}</tbody></table>
    {lista.length === 0 && <div className="vazio">Nenhum conflito.</div>}
    {dec && <Modal titulo={`Conflito em ${rotuloCodigo(dec.x.campo)}`} onFechar={() => setDec(null)} estreito>
      <label className="check"><input type="radio" checked={!dec.aceitar} onChange={() => setDec({ ...dec, aceitar: false })} />Manter "{dec.x.valor_atual}"</label>
      <label className="check"><input type="radio" checked={dec.aceitar} onChange={() => setDec({ ...dec, aceitar: true })} />Aceitar "{dec.x.valor_recebido}"</label>
      <label>Justificativa (10+ caracteres)<textarea rows={2} value={dec.justificativa} onChange={e => setDec({ ...dec, justificativa: e.target.value })} /></label>
      <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`${C}/conflitos-dados/${dec.x.id}/decidir`, { body: { aceitar: dec.aceitar, justificativa: dec.justificativa } }), 'Conflito decidido.', carregar)) setDec(null) }}>Confirmar</button></div>
    </Modal>}
  </>
}

const CAMPOS_REGRA: Record<string, string[]> = {
  PARCEIRO: ['nome', 'email', 'telefone', 'cep', 'logradouro', 'numero', 'bairro', 'cidade', 'uf', 'codigo_ibge', 'inscricao_estadual', 'nome_fantasia'],
  PRODUTO: ['descricao', 'ncm', 'cest', 'gtin', 'unidade', 'grupo_id', 'peso_liquido', 'peso_bruto'],
}

function RegrasQualidade() {
  const { pode } = useAuth()
  const { exec, Avisos } = useMensagens()
  const [lista, setLista] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [res, setRes] = useState<any | null>(null)
  const [teste, setTeste] = useState<any | null>(null)
  const carregar = useCallback(() => { api<any[]>(`${C}/regras-qualidade`).then(setLista).catch(() => setLista([])) }, [])
  useEffect(carregar, [carregar])
  return <>
    <Avisos />
    <div className="topo"><h2>Regras de qualidade</h2>{pode('CAD_GOVERNANCA', 'regras') && <button className="primario" onClick={() => setForm({ codigo: '', entidade: 'PARCEIRO', campo: 'email', tipo: 'OBRIGATORIO', parametro: '', descricao: '', severidade: 'MEDIA' })}>Nova regra / versão</button>}</div>
    <p className="muted">Alterar uma regra publicada cria nova versão (mesmo código); quem redige não publica; avaliações antigas continuam com a versão usada.</p>
    <table><thead><tr><th>Código</th><th>Versão</th><th>Regra</th><th>Campo</th><th>Severidade</th><th>Última avaliação</th><th>Situação</th><th></th></tr></thead>
      <tbody>{lista.map(r => <tr key={r.id}><td>{r.codigo}</td><td>{r.versao}</td><td>{r.descricao}<div className="muted">{rotuloCodigo(r.tipo)}{r.parametro ? `: ${r.parametro}` : ''}</div></td>
        <td>{rotuloCodigo(r.entidade)}.{r.campo}</td><td>{rotuloCodigo(r.severidade)}</td>
        <td>{r.ultima_avaliacao ? `${r.ultima_avaliacao.falhas} de ${r.ultima_avaliacao.total} falha(s) em ${dataBR(r.ultima_avaliacao.em)}` : '—'}</td><td><Situacao s={r.estado} /></td>
        <td className="acoes">
          <button className="pequeno" onClick={() => setTeste({ r, valor: '', resultado: null })}>Testar</button>
          <button className="pequeno" onClick={async () => { const x = await exec(() => api(`${C}/regras-qualidade/${r.id}/simular`, { method: 'POST' }), 'Simulação feita (nada gravado).'); if (x) setRes({ r, ...x }) }}>Simular</button>
          {r.estado === 'RASCUNHO' && pode('CAD_GOVERNANCA', 'regras') && <button className="pequeno primario" onClick={() => exec(() => api(`${C}/regras-qualidade/${r.id}/publicar`, { method: 'POST' }), 'Regra publicada.', carregar)}>Publicar</button>}
          {r.estado === 'PUBLICADA' && <>{pode('CAD_GOVERNANCA', 'validar') && <button className="pequeno" onClick={async () => { const x = await exec(() => api(`${C}/regras-qualidade/${r.id}/avaliar`, { method: 'POST' }), 'Avaliação registrada.', carregar); if (x) setRes({ r, ...x }) }}>Avaliar</button>}
            {pode('CAD_GOVERNANCA', 'regras') && <button className="pequeno perigo" onClick={() => exec(() => api(`${C}/regras-qualidade/${r.id}/desativar`, { method: 'POST' }), 'Regra desativada.', carregar)}>Desativar</button>}</>}
        </td></tr>)}</tbody></table>
    {lista.length === 0 && <div className="vazio">Nenhuma regra.</div>}
    {res && <Modal titulo={`${res.r.codigo} v${res.r.versao}: ${res.falhas} de ${res.total} com falha`} onFechar={() => setRes(null)}>
      <table><thead><tr><th>Registro</th><th>Valor</th></tr></thead><tbody>{res.amostra.map((a: any) => <tr key={a.id}><td>{a.nome}</td><td>{a.valor ?? '—'}</td></tr>)}</tbody></table>
    </Modal>}
    {teste && <Modal titulo={`Testar ${teste.r.codigo}`} onFechar={() => setTeste(null)} estreito>
      <label>Valor<input value={teste.valor} onChange={e => setTeste({ ...teste, valor: e.target.value, resultado: null })} /></label>
      {teste.resultado !== null && <div className={teste.resultado ? 'ok' : 'erro'}>{teste.resultado ? 'Aprovado' : 'Reprovado'}</div>}
      <div className="botoes"><button className="primario" onClick={async () => { const x: any = await exec(() => api(`${C}/regras-qualidade/${teste.r.id}/testar`, { body: { valor: teste.valor } }), ''); if (x) setTeste({ ...teste, resultado: x.aprovado }) }}>Testar</button></div>
    </Modal>}
    {form && <Modal titulo="Regra de qualidade" onFechar={() => setForm(null)}>
      <div className="form">
        <label>Código (mesmo código = nova versão)<input value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value.toUpperCase() })} /></label>
        <label>Entidade<select value={form.entidade} onChange={e => setForm({ ...form, entidade: e.target.value, campo: CAMPOS_REGRA[e.target.value][0] })}><option value="PARCEIRO">Parceiro</option><option value="PRODUTO">Produto</option></select></label>
        <label>Campo<select value={form.campo} onChange={e => setForm({ ...form, campo: e.target.value })}>{CAMPOS_REGRA[form.entidade].map(c => <option key={c} value={c}>{rotuloCodigo(c)}</option>)}</select></label>
        <label>Tipo<select value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })}>{['OBRIGATORIO', 'REGEX', 'TAMANHO_MIN', 'DOMINIO'].map(t => <option key={t} value={t}>{rotuloCodigo(t)}</option>)}</select></label>
        {form.tipo !== 'OBRIGATORIO' && <label>Parâmetro<input value={form.parametro} onChange={e => setForm({ ...form, parametro: e.target.value })} placeholder={form.tipo === 'REGEX' ? 'expressão regular' : form.tipo === 'TAMANHO_MIN' ? 'número' : 'valores separados por vírgula'} /></label>}
        <label>Severidade<select value={form.severidade} onChange={e => setForm({ ...form, severidade: e.target.value })}>{['BAIXA', 'MEDIA', 'ALTA'].map(s => <option key={s} value={s}>{rotuloCodigo(s)}</option>)}</select></label>
        <label className="span2">Descrição<input value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`${C}/regras-qualidade`, { body: { ...form, parametro: form.parametro || null } }), 'Rascunho criado.', carregar)) setForm(null) }}>Salvar rascunho</button></div>
    </Modal>}
  </>
}

export function Cadastro360() {
  const { id } = useParams()
  const { pode } = useAuth()
  const { exec, Avisos } = useMensagens()
  const [d, setD] = useState<any | null>(null)
  const carregar = useCallback(() => { api<any>(`${C}/parceiros/${id}/360`).then(setD).catch(e => setD({ erro: e.message })) }, [id])
  useEffect(carregar, [carregar])
  if (!d) return <div className="vazio">Carregando…</div>
  if (d.erro) return <div className="erro">{d.erro}</div>
  const p = d.parceiro
  return <>
    <div className="topo"><h1>{p.nome} <span className="muted">{p.cpf_cnpj}</span></h1>
      {!d.homologado && pode('CAD_GOVERNANCA', 'homologar') && <button className="primario" onClick={() => exec(() => api(`${C}/parceiros/${id}/homologar`, { method: 'POST' }), 'Cadastro homologado.', carregar)}>Homologar cadastro</button>}</div>
    <Avisos />
    <p>{d.papeis.map((x: string) => <span key={x} className="status ATIVO" style={{ marginRight: 6 }}>{x}</span>)}
      {d.homologado ? <span className="muted">Homologado em {dataBR(d.homologado.em)} por {d.homologado.por ?? '—'} ({rotuloCodigo(d.homologado.origem)}): importação e integração não sobrescrevem sem decisão.</span>
        : <span className="muted">Não homologado.</span>}{!p.ativo && <span className="status CANCELADO"> inativo</span>}</p>
    <div className="cards"><Kpi rotulo="Títulos em aberto" valor={d.titulos_abertos.quantidade} /><Kpi rotulo="Saldo em aberto" valor={brl(d.titulos_abertos.saldo)} />
      <Kpi rotulo="Conflitos pendentes" valor={d.conflitos_pendentes.length} alerta={d.conflitos_pendentes.length > 0} /><Kpi rotulo="Falhas de qualidade" valor={d.qualidade.length} alerta={d.qualidade.length > 0} /></div>
    <div className="duas-colunas">
      <div><h3>Dados</h3><table><tbody>{[['nome_fantasia', 'Nome fantasia'], ['email', 'E-mail'], ['telefone', 'Telefone'], ['logradouro', 'Logradouro'], ['numero', 'Número'], ['bairro', 'Bairro'],
        ['cidade', 'Cidade'], ['uf', 'UF'], ['cep', 'CEP'], ['inscricao_estadual', 'Inscrição estadual']].map(([k, r]) => <tr key={k}><th>{r}</th><td>{p[k] ?? '—'}</td></tr>)}</tbody></table></div>
      <div>
        <h3>Contatos</h3>{d.contatos.length ? <ul>{d.contatos.map((c: any) => <li key={c.id}>{c.nome} — {c.email ?? ''} {c.telefone ?? ''}</li>)}</ul> : <div className="muted">Nenhum.</div>}
        <h3>Endereços</h3>{d.enderecos.length ? <ul>{d.enderecos.map((e: any) => <li key={e.id}>{rotuloCodigo(e.tipo ?? '')} {e.logradouro} — {e.cidade}/{e.uf}</li>)}</ul> : <div className="muted">Nenhum.</div>}
        <h3>Chaves em outros sistemas</h3>{d.chaves_externas.length ? <ul>{d.chaves_externas.map((c: any, i: number) => <li key={i}>{c.sistema}: <code>{c.id_externo}</code></li>)}</ul> : <div className="muted">Nenhuma.</div>}
        <h3>Aliases históricos</h3>{d.aliases.length ? <ul>{d.aliases.map((a: any, i: number) => <li key={i}>{a.nome} ({a.documento}) — fundido em {dataBR(a.em)}</li>)}</ul> : <div className="muted">Nenhum.</div>}
      </div>
    </div>
    {d.qualidade.length > 0 && <><h3>Qualidade</h3><ul>{d.qualidade.map((q: any, i: number) => <li key={i}>{q.regra} v{q.versao}: {q.descricao} ({rotuloCodigo(q.severidade)})</li>)}</ul></>}
    {d.conflitos_pendentes.length > 0 && <><h3>Conflitos pendentes</h3><ul>{d.conflitos_pendentes.map((c: any) => <li key={c.id}>{rotuloCodigo(c.campo)}: "{c.valor_atual}" × recebido "{c.valor_recebido}" ({c.origem})</li>)}</ul></>}
    <h3>Saneamentos</h3>{d.saneamentos.length ? <ul>{d.saneamentos.map((s: any) => <li key={s.id}>{rotuloCodigo(s.tipo)} — <Situacao s={s.status} /> {dataBR(s.criada_em)}</li>)}</ul> : <div className="muted">Nenhum.</div>}
  </>
}

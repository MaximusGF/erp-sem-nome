import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje } from '../api'
import Modal from '../components/Modal'
import { Situacao } from '../components/FichaDominio'
import { rotuloCodigo } from '../rotulos'

/** Complementos de campos das telas IJP One: identidade entre sistemas (MDM-001), regra fiscal versionada (FIS-002),
 *  perfil da filial (COR-001), complemento do produto (MDM-002) e bloqueio de pagamento do título (FIN-001). */

function useMsg() {
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const exec = async (fn: () => Promise<any>, msg = 'Salvo.', depois?: () => void) => {
    try { setErro(''); setOk(''); const r = await fn(); setOk(msg); depois?.(); return r ?? true } catch (e: any) { setErro(e.message); return false }
  }
  return { exec, Avisos: () => <>{erro && <div className="erro">{erro}</div>}{ok && <div className="ok">{ok}</div>}</> }
}

export function Identidades() {
  const { exec, Avisos } = useMsg()
  const [lista, setLista] = useState<any[]>([])
  const [estado, setEstado] = useState('')
  const [ed, setEd] = useState<any | null>(null)
  const carregar = useCallback(() => { api<any[]>(`/integracoes/identidades${estado ? `?estado=${estado}` : ''}`).then(setLista).catch(() => setLista([])) }, [estado])
  useEffect(carregar, [carregar])
  return <>
    <div className="topo"><h1>Identidade entre sistemas</h1></div>
    <p className="muted">Cada chave externa aponta para um único registro. Nome parecido não confirma identidade; mudança nos dados da origem deixa o vínculo suspeito para revisão.</p>
    <Avisos />
    <div className="abas">{['', 'PENDENTE', 'CONFIRMADO', 'SUSPEITO', 'BLOQUEADO'].map(e => <button key={e} className={estado === e ? 'ativa' : ''} onClick={() => setEstado(e)}>{e ? rotuloCodigo(e) : 'Todos'}</button>)}</div>
    <table><thead><tr><th>Sistema</th><th>Entidade</th><th>ID externo</th><th>Registro</th><th>Organização externa</th><th>Critério</th><th>Confiança</th><th>Revisado por</th><th>Situação</th><th /></tr></thead>
      <tbody>{lista.map(x => <tr key={x.id}><td>{x.sistema}</td><td>{rotuloCodigo(x.entidade)}</td><td><code>{x.id_externo}</code></td><td>#{x.registro_id}</td><td>{x.tenant_externo ?? '—'}</td>
        <td>{x.criterio ? rotuloCodigo(x.criterio) : '—'}</td><td>{x.confianca ?? '—'}</td><td>{x.verificado_por ?? '—'}</td><td><Situacao s={x.estado} />{x.motivo && <div className="muted">{x.motivo}</div>}</td>
        <td><button className="pequeno" onClick={() => setEd({ id: x.id, estado: x.estado, criterio: x.criterio ?? 'DOCUMENTO', confianca: x.confianca ?? '', tenant_externo: x.tenant_externo ?? '', motivo: '' })}>Revisar</button></td></tr>)}</tbody></table>
    {ed && <Modal titulo="Revisar vínculo" onFechar={() => setEd(null)} estreito>
      <label>Situação<select value={ed.estado} onChange={e => setEd({ ...ed, estado: e.target.value })}>{['PENDENTE', 'CONFIRMADO', 'SUSPEITO', 'BLOQUEADO'].map(s => <option key={s} value={s}>{rotuloCodigo(s)}</option>)}</select></label>
      <label>Critério<select value={ed.criterio} onChange={e => setEd({ ...ed, criterio: e.target.value })}>{['DOCUMENTO', 'CODIGO_LEGADO', 'MANUAL', 'NOME_SIMILAR'].map(s => <option key={s} value={s}>{rotuloCodigo(s)}</option>)}</select></label>
      <label>Confiança (0 a 1)<input type="number" step="0.01" value={ed.confianca} onChange={e => setEd({ ...ed, confianca: e.target.value })} /></label>
      <label>Organização externa (tenant)<input value={ed.tenant_externo} onChange={e => setEd({ ...ed, tenant_externo: e.target.value })} /></label>
      <label>Motivo<input value={ed.motivo} onChange={e => setEd({ ...ed, motivo: e.target.value })} /></label>
      <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`/integracoes/identidades/${ed.id}`, { method: 'PUT', body: { ...ed, confianca: ed.confianca === '' ? null : Number(ed.confianca), motivo: ed.motivo || null } }), 'Vínculo revisado.', carregar)) setEd(null) }}>Salvar</button></div>
    </Modal>}
  </>
}

export function RegrasFiscaisVersionadas() {
  const { exec, Avisos } = useMsg()
  const [regras, setRegras] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [esc, setEsc] = useState<any | null>(null)
  useEffect(() => { api<any>('/fiscal/regras').then(r => setRegras(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setRegras([])) }, [])
  const [modelos, setModelos] = useState<any[]>([])  // claude-2 — modelos do emissor atual
  useEffect(() => { api<any[]>('/fiscal/regras/modelos').then(setModelos).catch(() => setModelos([])) }, [])
  const [ibpt, setIbpt] = useState<any | null>(null)  // claude-2 — tributos aproximados (IBPT) automáticos
  useEffect(() => { api<any>('/fiscal/ibpt').then(setIbpt).catch(() => setIbpt(null)) }, [])  // claude-2
  const abrir = async (r: any) => {
    setSel(r)
    const e = await api<any>(`/fiscal/regras/${r.id}/escopo`).catch(() => null)
    setEsc(e ? { ...e, casos: JSON.stringify(e.casos_teste, null, 1) } : { codigo: '', uf_origem: '', crt: '', vigencia_inicio: hoje(), vigencia_fim: '', casos: '[{"uf_destino": "AM", "esperado": {"cfop": "5102"}}]', estado: 'SEM_ESCOPO' })
  }
  return <>
    <div className="topo"><h1>Regras fiscais versionadas</h1></div>
    <p className="muted">Com escopo, a regra só vale publicada, na vigência e no escopo (filial, UF de origem, CRT). Publicar exige casos de regressão aprovados e nenhum conflito com outra regra publicada. Regra publicada não é editada: crie nova versão.</p>
    <Avisos />
    {modelos.length > 0 && <div className="card">{/* claude-2 — regras aprovadas no emissor de NF-e atual */}
      <h3>Regras aprovadas no emissor atual</h3>
      <p className="muted">Regras que a contabilidade já aprovou no emissor de NF-e em uso. Criar a partir do modelo deixa a regra em rascunho: ela só vale depois de rodar os testes e publicar aqui.</p>
      <table><thead><tr><th>Modelo</th><th>Versão</th><th>Vale desde</th><th>Fonte</th><th /></tr></thead><tbody>
        {modelos.map(m => <tr key={m.codigo}><td><b>{m.codigo}</b><div className="muted">{m.titulo}</div></td><td>{m.versao}</td><td>{dataBR(m.vigencia_inicio)}</td>
          <td className="muted" style={{ maxWidth: 420 }}>{m.fonte}</td>
          <td><button className="pequeno" onClick={() => exec(async () => {
            const r = await api<any>(`/fiscal/regras/modelos/${m.codigo}`, { method: 'POST' })
            const lista = await api<any>('/fiscal/regras'); const todas = Array.isArray(lista) ? lista : lista.itens ?? []
            setRegras(todas); const nova = todas.find((x: any) => x.id === r.id); if (nova) abrir(nova)
          }, 'Regra criada em rascunho: rode os testes e publique')}>Criar regra</button></td></tr>)}
      </tbody></table>
    </div>}
    {ibpt && <div className="card">{/* claude-2 — 11/12/2026: Lei 12.741 pela API do IBPT, sem CSV */}
      <h3>Tributos aproximados (IBPT) — automático</h3>
      <p className="muted">Na venda a consumidor final a nota informa o valor aproximado dos tributos (Lei 12.741/2012). O ERP consulta a API do IBPT e renova a tabela sozinho todo dia: não é preciso baixar nem carregar CSV.</p>
      {!ibpt.configurado ? <div className="alerta">Falta o token do IBPT. {ibpt.como_configurar}</div> : <>
        <p>{ibpt.ncms_produtos} NCM(s) dos produtos ativos · {ibpt.ncms_sem_aliquota === 0 ? 'todos com alíquota vigente' : `${ibpt.ncms_sem_aliquota} ainda sem alíquota (a rotina busca)`}</p>
        <table><thead><tr><th>UF</th><th>Versão</th><th className="num">NCMs</th><th>Vigente até</th><th>Atualizada em</th></tr></thead><tbody>
          {ibpt.tabelas.map((t: any) => <tr key={`${t.uf}${t.versao}`}><td>{t.uf}</td><td>{t.versao}</td><td className="num">{t.ncms}</td><td>{dataBR(t.vigente_ate)}</td><td>{dataBR(t.atualizada_em)}</td></tr>)}
        </tbody></table></>}
      <div className="botoes"><button className="pequeno" onClick={() => exec(async () => setIbpt(await api<any>('/fiscal/ibpt/atualizar', { method: 'POST' })), 'Tabela do IBPT conferida')}>Atualizar agora</button></div>
    </div>}
    <table><thead><tr><th>Regra</th><th>Operação</th><th>CFOP</th><th>CST</th><th>Prioridade</th><th /></tr></thead>
      <tbody>{regras.map(r => <tr key={r.id} className={sel?.id === r.id ? 'selecionada' : ''}><td>{r.descricao}</td><td>{r.operacao}</td><td>{r.cfop_interno}/{r.cfop_interestadual}</td><td>{r.cst_icms}</td><td>{r.prioridade}</td>
        <td><button className="pequeno" onClick={() => abrir(r)}>Escopo e testes</button></td></tr>)}</tbody></table>
    {sel && esc && <div className="card" style={{ marginTop: 16 }}>
      <h3>{sel.descricao} <Situacao s={esc.estado} /></h3>
      <div className="form">
        <label>Código<input value={esc.codigo} onChange={e => setEsc({ ...esc, codigo: e.target.value })} /></label>
        <label>UF de origem<input value={esc.uf_origem ?? ''} maxLength={2} onChange={e => setEsc({ ...esc, uf_origem: e.target.value.toUpperCase() })} /></label>
        <label>CRT<select value={esc.crt ?? ''} onChange={e => setEsc({ ...esc, crt: e.target.value })}><option value="">Todos</option><option value="1">1 Simples</option><option value="2">2 Simples excesso</option><option value="3">3 Normal</option></select></label>
        <label>Vigência de<input type="date" value={esc.vigencia_inicio} onChange={e => setEsc({ ...esc, vigencia_inicio: e.target.value })} /></label>
        <label>até<input type="date" value={esc.vigencia_fim ?? ''} onChange={e => setEsc({ ...esc, vigencia_fim: e.target.value })} /></label>
        <label className="span4">Casos de regressão (JSON)<textarea rows={4} value={esc.casos} onChange={e => setEsc({ ...esc, casos: e.target.value })} /></label>
      </div>
      {esc.resultado_testes && <table><thead><tr><th>Caso</th><th>Esperado</th><th>Obtido</th><th>Resultado</th></tr></thead>
        <tbody>{esc.resultado_testes.resultados.map((t: any) => <tr key={t.caso}><td>{t.caso}</td><td>{JSON.stringify(t.esperado)}</td><td>{JSON.stringify(t.obtido)}</td><td>{t.ok ? 'ok' : <span className="status CANCELADO">falhou</span>}</td></tr>)}</tbody></table>}
      <div className="botoes">
        <button onClick={async () => { let casos; try { casos = JSON.parse(esc.casos) } catch { return }
          const r = await exec(() => api(`/fiscal/regras/${sel.id}/escopo`, { method: 'PUT', body: { codigo: esc.codigo, uf_origem: esc.uf_origem || null, crt: esc.crt ? Number(esc.crt) : null,
            vigencia_inicio: esc.vigencia_inicio, vigencia_fim: esc.vigencia_fim || null, casos_teste: casos } }), 'Escopo salvo.'); if (r && r !== true) setEsc({ ...r, casos: esc.casos }) }}>Salvar escopo</button>
        <button onClick={async () => { const r: any = await exec(() => api(`/fiscal/regras/${sel.id}/testar`, { method: 'POST' }), 'Casos executados.'); if (r && r !== true) setEsc({ ...r, casos: esc.casos }) }}>Executar casos</button>
        <button className="primario" onClick={async () => { const r: any = await exec(() => api(`/fiscal/regras/${sel.id}/publicar`, { method: 'POST' }), 'Regra publicada.'); if (r && r !== true) setEsc({ ...r, casos: esc.casos }) }}>Publicar</button>
        <button className="perigo" onClick={async () => { const r: any = await exec(() => api(`/fiscal/regras/${sel.id}/inativar`, { method: 'POST' }), 'Regra inativada.'); if (r && r !== true) setEsc({ ...r, casos: esc.casos }) }}>Inativar</button>
      </div>
    </div>}
  </>
}

export function PerfilFilial() {
  const { exec, Avisos } = useMsg()
  const [filiais, setFiliais] = useState<any[]>([])
  const [marcas, setMarcas] = useState<any[]>([])
  const [id, setId] = useState('')
  const [d, setD] = useState<any | null>(null)
  const [p, setP] = useState<any>({ moeda_funcional: 'BRL', fuso_horario: 'America/Manaus', status_operacao: 'ATIVO' })
  const [reg, setReg] = useState<any>({ crt: 3, regime_pis_cofins: 'NAO_CUMULATIVO', vigente_desde: hoje() })
  const [mar, setMar] = useState<any>({ marca_id: '', vigente_desde: hoje(), vigente_ate: '' })
  useEffect(() => { api<any[]>('/filiais').then(setFiliais).catch(() => setFiliais([])); api<any[]>('/comercial/marcas').then(setMarcas).catch(() => setMarcas([])) }, [])
  const carregar = useCallback(() => { if (id) api<any>(`/corporativo/filiais/${id}/perfil`).then(r => { setD(r); if (r.perfil) setP(r.perfil) }).catch(() => setD(null)) }, [id])
  useEffect(carregar, [carregar])
  return <>
    <div className="topo"><h1>Perfil corporativo da filial</h1></div>
    <Avisos />
    <div className="filtros"><label>Filial<select value={id} onChange={e => setId(e.target.value)}><option value="">Selecione</option>{filiais.map(f => <option key={f.id} value={f.id}>{f.codigo} · {f.razao_social}</option>)}</select></label></div>
    {d && <>
      <div className="form">
        <label>Moeda funcional<input value={p.moeda_funcional} maxLength={3} onChange={e => setP({ ...p, moeda_funcional: e.target.value.toUpperCase() })} /></label>
        <label>Fuso horário<select value={p.fuso_horario} onChange={e => setP({ ...p, fuso_horario: e.target.value })}>{['America/Manaus', 'America/Sao_Paulo', 'America/Belem', 'America/Porto_Velho', 'America/Boa_Vista', 'America/Rio_Branco', 'America/Cuiaba', 'America/Fortaleza', 'America/Recife', 'America/Noronha'].map(f => <option key={f}>{f}</option>)}</select></label>
        <label>Status de operação<select value={p.status_operacao} onChange={e => setP({ ...p, status_operacao: e.target.value })}>{['RASCUNHO', 'ATIVO', 'BLOQUEADO', 'INATIVO'].map(s => <option key={s} value={s}>{rotuloCodigo(s)}</option>)}</select></label>
        <div className="botoes"><button className="primario" onClick={() => exec(() => api(`/corporativo/filiais/${id}/perfil`, { method: 'PUT', body: p }), 'Perfil salvo.', carregar)}>Salvar perfil</button></div>
      </div>
      <h3>Regime tributário por vigência</h3>
      <table><thead><tr><th>CRT</th><th>PIS/COFINS</th><th>De</th><th>Até</th></tr></thead><tbody>{d.regimes.map((r: any, i: number) => <tr key={i}><td>{r.crt}</td><td>{rotuloCodigo(r.regime_pis_cofins)}</td><td>{dataBR(r.vigente_desde)}</td><td>{r.vigente_ate ? dataBR(r.vigente_ate) : 'vigente'}</td></tr>)}</tbody></table>
      <div className="form"><label>CRT<select value={reg.crt} onChange={e => setReg({ ...reg, crt: Number(e.target.value) })}><option value={1}>1</option><option value={2}>2</option><option value={3}>3</option></select></label>
        <label>PIS/COFINS<select value={reg.regime_pis_cofins} onChange={e => setReg({ ...reg, regime_pis_cofins: e.target.value })}><option value="CUMULATIVO">Cumulativo</option><option value="NAO_CUMULATIVO">Não cumulativo</option></select></label>
        <label>A partir de<input type="date" value={reg.vigente_desde} onChange={e => setReg({ ...reg, vigente_desde: e.target.value })} /></label>
        <div className="botoes"><button onClick={() => exec(() => api(`/corporativo/filiais/${id}/regimes`, { body: reg }), 'Nova vigência registrada.', carregar)}>Nova vigência</button></div></div>
      <h3>Marcas operadas</h3>
      <table><tbody>{d.marcas.map((m: any, i: number) => <tr key={i}><td>{marcas.find(x => x.id === m.marca_id)?.nome ?? `#${m.marca_id}`}</td><td>{dataBR(m.vigente_desde)} a {m.vigente_ate ? dataBR(m.vigente_ate) : 'sem fim'}</td></tr>)}</tbody></table>
      <div className="form"><label>Marca<select value={mar.marca_id} onChange={e => setMar({ ...mar, marca_id: Number(e.target.value) })}><option value="">—</option>{marcas.map(m => <option key={m.id} value={m.id}>{m.nome}</option>)}</select></label>
        <label>De<input type="date" value={mar.vigente_desde} onChange={e => setMar({ ...mar, vigente_desde: e.target.value })} /></label>
        <label>Até<input type="date" value={mar.vigente_ate} onChange={e => setMar({ ...mar, vigente_ate: e.target.value })} /></label>
        <div className="botoes"><button onClick={() => exec(() => api(`/corporativo/filiais/${id}/marcas`, { body: { ...mar, vigente_ate: mar.vigente_ate || null } }), 'Marca vinculada.', carregar)}>Vincular</button></div></div>
    </>}
  </>
}

export function ComplementoProdutos() {
  const { exec, Avisos } = useMsg()
  const [produtos, setProdutos] = useState<any[]>([])
  const [id, setId] = useState('')
  const [c, setC] = useState<any>(null)
  useEffect(() => { api<any>('/cadastros/produtos').then(r => setProdutos(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setProdutos([])) }, [])
  useEffect(() => { if (id) api<any>(`/cadastros/produtos/${id}/complemento`).then(r => setC(r ?? { categoria_atendimento: 'ESTOQUE', unidade_venda: '', dimensoes: { unidade: 'mm' }, acabamento: '', configuravel: false, rastreia_lote_tonalidade: false })).catch(() => setC(null)) }, [id])
  const dim = c?.dimensoes ?? {}
  return <>
    <div className="topo"><h1>Complemento do produto</h1></div>
    <Avisos />
    <div className="filtros"><label>Produto<select value={id} onChange={e => setId(e.target.value)}><option value="">Selecione</option>{produtos.map(p => <option key={p.id} value={p.id}>{p.codigo} · {p.descricao}</option>)}</select></label></div>
    {c && <div className="form">
      <label>Categoria de atendimento<select value={c.categoria_atendimento} onChange={e => setC({ ...c, categoria_atendimento: e.target.value })}>{['ESTOQUE', 'ENCOMENDA', 'FABRICACAO', 'SERVICO', 'MOSTRUARIO'].map(s => <option key={s} value={s}>{rotuloCodigo(s)}</option>)}</select></label>
      <label>Unidade de venda<input value={c.unidade_venda ?? ''} onChange={e => setC({ ...c, unidade_venda: e.target.value.toUpperCase() })} /></label>
      <label>Acabamento<input value={c.acabamento ?? ''} onChange={e => setC({ ...c, acabamento: e.target.value })} /></label>
      <label className="check"><input type="checkbox" checked={c.configuravel} onChange={e => setC({ ...c, configuravel: e.target.checked })} />Configurável</label>
      <label className="check"><input type="checkbox" checked={c.rastreia_lote_tonalidade} onChange={e => setC({ ...c, rastreia_lote_tonalidade: e.target.checked })} />Rastreia lote/tonalidade</label>
      {(['largura', 'altura', 'profundidade'] as const).map(k => <label key={k}>{rotuloCodigo(k)}<input type="number" value={dim[k] ?? ''} onChange={e => setC({ ...c, dimensoes: { ...dim, [k]: e.target.value ? Number(e.target.value) : undefined } })} /></label>)}
      <label>Unidade das dimensões<select value={dim.unidade ?? 'mm'} onChange={e => setC({ ...c, dimensoes: { ...dim, unidade: e.target.value } })}><option>mm</option><option>cm</option><option>m</option></select></label>
      <div className="botoes"><button className="primario" onClick={() => exec(() => api(`/cadastros/produtos/${id}/complemento`, { method: 'PUT', body: { ...c, unidade_venda: c.unidade_venda || null, acabamento: c.acabamento || null } }), 'Complemento salvo.')}>Salvar</button></div>
    </div>}
  </>
}

export function BloqueiosPagamento() {
  const { exec, Avisos } = useMsg()
  const [titulos, setTitulos] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [hist, setHist] = useState<any[]>([])
  const [texto, setTexto] = useState('')
  useEffect(() => { api<any>('/financeiro/titulos?tipo=PAGAR&status=ABERTO').then(r => setTitulos(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setTitulos([])) }, [])
  const abrir = (t: any) => { setSel(t); setTexto(''); api<any[]>(`/financeiro/titulos/${t.id}/bloqueios`).then(setHist).catch(() => setHist([])) }
  const ativo = hist.find(b => !b.liberado_em)
  return <>
    <div className="topo"><h1>Bloqueio de pagamento</h1></div>
    <p className="muted">Título bloqueado não é baixado nem entra em lote bancário. Quem bloqueou não libera; o histórico fica.</p>
    <Avisos />
    <table><thead><tr><th>Título</th><th>Parceiro</th><th>Vencimento</th><th className="num">Saldo</th><th /></tr></thead>
      <tbody>{titulos.map(t => <tr key={t.id} className={sel?.id === t.id ? 'selecionada' : ''}><td>{t.prefixo ?? ''} {t.numero}/{t.parcela}</td><td>{t.parceiro ?? t.parceiro_id}</td><td>{dataBR(t.vencimento)}</td><td className="num">{brl(t.saldo)}</td>
        <td><button className="pequeno" onClick={() => abrir(t)}>Abrir</button></td></tr>)}</tbody></table>
    {sel && <div className="card" style={{ marginTop: 16 }}>
      <h3>Título {sel.numero}/{sel.parcela} {ativo ? <span className="status CANCELADO">bloqueado</span> : <span className="status ATIVO">liberado</span>}</h3>
      <ul className="muted">{hist.map(b => <li key={b.id}>{dataBR(b.bloqueado_em)}: {b.motivo}{b.liberado_em ? ` — liberado em ${dataBR(b.liberado_em)}: ${b.justificativa_liberacao}` : ''}</li>)}</ul>
      <label>{ativo ? 'Justificativa da liberação' : 'Motivo do bloqueio'}<textarea rows={2} value={texto} onChange={e => setTexto(e.target.value)} /></label>
      <div className="botoes">{ativo
        ? <button className="primario" onClick={() => exec(() => api(`/financeiro/titulos/${sel.id}/liberar-pagamento`, { body: { justificativa: texto } }), 'Pagamento liberado.', () => abrir(sel))}>Liberar</button>
        : <button className="perigo" onClick={() => exec(() => api(`/financeiro/titulos/${sel.id}/bloquear-pagamento`, { body: { motivo: texto } }), 'Pagamento bloqueado.', () => abrir(sel))}>Bloquear</button>}</div>
    </div>}
  </>
}

export function CatalogoIndicadores() {
  const { exec, Avisos } = useMsg()
  const [lista, setLista] = useState<any[]>([])
  const [ed, setEd] = useState<any | null>(null)
  const carregar = useCallback(() => { api<any[]>('/bi/catalogo-indicadores').then(setLista).catch(() => setLista([])) }, [])
  useEffect(carregar, [carregar])
  return <>
    <div className="topo"><h1>Catálogo de indicadores</h1></div>
    <p className="muted">Cada indicador responde a uma pergunta de decisão, com grão, dimensões autorizadas, origem e frescor declarados. Mudar a fórmula cria nova versão e guarda a anterior.</p>
    <Avisos />
    <table><thead><tr><th>Indicador</th><th>Pergunta</th><th>Grão</th><th>Origem</th><th>Frescor</th><th>Fórmula</th><th /></tr></thead>
      <tbody>{lista.map(x => <tr key={x.indicador_id}><td>{x.codigo} · {x.nome}</td><td>{x.pergunta ?? <span className="muted">não catalogado</span>}</td><td>{x.grao ? rotuloCodigo(x.grao) : '—'}</td>
        <td>{x.origem ?? '—'}</td><td>{x.frescor_horas ? `${x.frescor_horas} h` : '—'}</td><td>{x.acesso_restrito ? <span className="muted">restrito</span> : <>v{x.versao_formula}: <code>{x.formula}</code></>}
          {x.historico_formulas?.length > 0 && <div className="muted">anteriores: {x.historico_formulas.map((h: any) => `v${h.versao}`).join(', ')}</div>}</td>
        <td><button className="pequeno" onClick={() => setEd({ id: x.indicador_id, pergunta: x.pergunta ?? '', grao: x.grao ?? 'MES', origem: x.origem ?? '', frescor_horas: x.frescor_horas ?? 24, dimensoes: (x.dimensoes_autorizadas ?? []).join(', ') })}>Catalogar</button></td></tr>)}</tbody></table>
    {ed && <Modal titulo="Catálogo do indicador" onFechar={() => setEd(null)}>
      <div className="form">
        <label className="span4">Pergunta de decisão<input value={ed.pergunta} onChange={e => setEd({ ...ed, pergunta: e.target.value })} /></label>
        <label>Grão<select value={ed.grao} onChange={e => setEd({ ...ed, grao: e.target.value })}>{['DIA', 'SEMANA', 'MES', 'TRIMESTRE', 'ANO', 'DOCUMENTO'].map(g => <option key={g} value={g}>{rotuloCodigo(g)}</option>)}</select></label>
        <label className="span2">Origem<input value={ed.origem} onChange={e => setEd({ ...ed, origem: e.target.value })} /></label>
        <label>Frescor (h)<input type="number" value={ed.frescor_horas} onChange={e => setEd({ ...ed, frescor_horas: Number(e.target.value) })} /></label>
        <label className="span4">Dimensões autorizadas (vírgula)<input value={ed.dimensoes} onChange={e => setEd({ ...ed, dimensoes: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`/bi/indicadores/${ed.id}/catalogo`, { method: 'PUT', body: { pergunta: ed.pergunta, grao: ed.grao, origem: ed.origem,
        frescor_horas: ed.frescor_horas, dimensoes_autorizadas: ed.dimensoes.split(',').map((x: string) => x.trim()).filter(Boolean) } }), 'Catalogado.', carregar)) setEd(null) }}>Salvar</button></div>
    </Modal>}
  </>
}

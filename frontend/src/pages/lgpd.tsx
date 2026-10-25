import { useCallback, useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { api, dataBR, hoje } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { EvidenciasLgpd } from './lgpd_compliance'

type Entidade = 'tratamentos' | 'consentimentos' | 'solicitacoes' | 'incidentes'
type Campo = { chave: string; nome: string; tipo?: 'texto' | 'data' | 'numero' | 'longo'; opcoes?: string[]; opcional?: boolean; aba?: number }
const config: Record<Entidade, { nome: string; recurso: string; titulo: string; campos: Campo[] }> = {
  tratamentos: { nome: 'Inventário de tratamentos', recurso: 'LGPD_TRATAMENTOS', titulo: 'processo_tratamento', campos: [
    { chave: 'processo_tratamento', nome: 'Processo de tratamento', aba: 0 },
    { chave: 'area_responsavel', nome: 'Área responsável', aba: 0 },
    { chave: 'classificacao_risco', nome: 'Classificação do risco', opcoes: ['NAO_AVALIADO', 'BAIXO', 'MEDIO', 'ALTO', 'CRITICO'], aba: 0 },
    { chave: 'data_revisao', nome: 'Data de revisão', tipo: 'data', opcional: true, aba: 0 },
    { chave: 'sistema', nome: 'Sistema' }, { chave: 'categoria_titulares', nome: 'Categoria de titulares' },
    { chave: 'categoria_dados', nome: 'Categorias de dados', tipo: 'longo' },
    { chave: 'finalidade', nome: 'Finalidade', tipo: 'longo' }, { chave: 'base_legal', nome: 'Base legal registrada pelo responsável' },
    { chave: 'compartilhamentos', nome: 'Compartilhamentos', tipo: 'longo', opcional: true },
    { chave: 'medidas_protecao', nome: 'Medidas de proteção', tipo: 'longo' },
    { chave: 'retencao', nome: 'Regra de retenção definida pelo responsável', tipo: 'longo', aba: 2 },
  ] },
  consentimentos: { nome: 'Consentimentos', recurso: 'LGPD_CONSENTIMENTOS', titulo: 'titular_identificado', campos: [
    { chave: 'titular_identificado', nome: 'Referência do titular' },
    { chave: 'finalidade', nome: 'Finalidade específica', tipo: 'longo' },
    { chave: 'versao_aviso', nome: 'Versão do aviso' }, { chave: 'meio_captura', nome: 'Meio de captura' },
  ] },
  solicitacoes: { nome: 'Solicitações dos titulares', recurso: 'LGPD_SOLICITACOES', titulo: 'protocolo', campos: [
    { chave: 'titular_identificado', nome: 'Referência do titular' },
    { chave: 'tipo_solicitacao', nome: 'Tipo de solicitação', opcoes: ['ACESSO', 'CORRECAO', 'ELIMINACAO', 'PORTABILIDADE', 'INFORMACAO', 'REVOGACAO', 'OUTRO'] },
    { chave: 'canal', nome: 'Canal' }, { chave: 'descricao', nome: 'Descrição do pedido', tipo: 'longo' },
    { chave: 'data_recebimento', nome: 'Data de recebimento', tipo: 'data' },
    { chave: 'prazo_resposta', nome: 'Prazo de resposta definido na triagem', tipo: 'data', opcional: true },
    { chave: 'sistema_envolvido', nome: 'Sistema envolvido' },
  ] },
  incidentes: { nome: 'Incidentes pessoais', recurso: 'LGPD_INCIDENTES', titulo: 'incidente', campos: [
    { chave: 'incidente', nome: 'Incidente' }, { chave: 'data_ciencia', nome: 'Data de ciência', tipo: 'data' },
    { chave: 'tipo_exposicao', nome: 'Tipo de exposição' },
    { chave: 'titulares_potencialmente_afetados', nome: 'Quantidade potencial de titulares (vazio = desconhecida)', tipo: 'numero', opcional: true },
    { chave: 'risco_relevante', nome: 'Avaliação do risco relevante', tipo: 'longo' },
  ] },
}
const editavel: Record<Entidade, string[]> = { tratamentos: ['RASCUNHO', 'INATIVO'], consentimentos: ['PENDENTE'], solicitacoes: ['RECEBIDA'], incidentes: ['ABERTO'] }
const datas = (valor: string | null) => valor ? new Date(`${valor.slice(0, 19)}Z`).toLocaleString('pt-BR') : '—'
type Decisao = { caminho: string; nome: string; tipo?: 'providencia' | 'atender' }

export function LGPD() {
  const { me, pode } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const disponiveis = (Object.keys(config) as Entidade[]).filter(t => pode(config[t].recurso))
  const segmento = location.pathname.split('/')[2] as Entidade | undefined
  const tipo: Entidade = segmento && segmento in config ? segmento : 'tratamentos'
  const [estado, setEstado] = useState('')
  const [lista, setLista] = useState<any[]>([])
  const [tratamentos, setTratamentos] = useState<any[]>([])
  const [detalhe, setDetalhe] = useState<any | null>(null)
  const [edicao, setEdicao] = useState<any | null>(null)
  const [decisao, setDecisao] = useState<Decisao | null>(null)
  const [motivo, setMotivo] = useState('')
  const [evidencia, setEvidencia] = useState('')
  const [sistema, setSistema] = useState('')
  const [resultado, setResultado] = useState('ATENDIDA')
  const [aba, setAba] = useState(0)
  const [erro, setErro] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const cfg = config[tipo]
  const carregar = useCallback(async () => {
    try { setLista(await api(`/lgpd/${tipo}${estado ? `?estado=${encodeURIComponent(estado)}` : ''}`)) }
    catch (e: any) { setErro(e.message) }
  }, [tipo, estado])
  useEffect(() => { setLista([]); setErro(''); void carregar() }, [carregar])
  useEffect(() => { setDetalhe(null); setEdicao(null); setDecisao(null); setEstado('') }, [tipo])
  useEffect(() => {
    if (pode('LGPD_TRATAMENTOS')) api<any[]>('/lgpd/tratamentos').then(setTratamentos).catch(e => setErro(e.message))
  }, [tipo, lista]) // atualiza opções após mudanças no inventário

  const abrir = async (id: number) => {
    try { setErro(''); setDetalhe(await api(`/lgpd/${tipo}/${id}`)) }
    catch (e: any) { setErro(e.message) }
  }
  const novo = () => {
    const registro: any = {}
    cfg.campos.forEach(c => { registro[c.chave] = c.opcoes?.[0] ?? (c.tipo === 'data' && !c.opcional ? hoje() : '') })
    if (tipo === 'tratamentos') registro.campos_pessoais = []
    else registro.tratamento_id = tratamentos[0]?.id ?? ''
    setAba(0); setEdicao(registro)
  }
  const editar = () => { setAba(0); setEdicao({ ...detalhe, campos_pessoais: detalhe.campos_pessoais?.map((c: any) => ({ ...c })) }) }
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault(); setOcupado(true); setErro('')
    try {
      const corpo: any = {}
      cfg.campos.forEach(c => {
        const v = edicao[c.chave]
        corpo[c.chave] = (c.tipo === 'data' || c.tipo === 'numero') && (v === '' || v == null) ? null : c.tipo === 'numero' ? Number(v) : v
      })
      if (tipo === 'tratamentos') corpo.campos_pessoais = edicao.campos_pessoais
      else corpo.tratamento_id = Number(edicao.tratamento_id)
      if (edicao.id) corpo.versao = edicao.versao
      const item = await api(`/lgpd/${tipo}${edicao.id ? `/${edicao.id}` : ''}`, { method: edicao.id ? 'PUT' : 'POST', body: corpo })
      setEdicao(null); setDetalhe(item); await carregar()
    } catch (e: any) { setErro(e.message) }
    finally { setOcupado(false) }
  }
  const preparar = (caminho: string, nome: string, tipoAcao?: Decisao['tipo']) => {
    setMotivo(''); setEvidencia(''); setSistema(''); setResultado('ATENDIDA')
    setDecisao({ caminho, nome, tipo: tipoAcao })
  }
  const executar = async (e: React.FormEvent) => {
    e.preventDefault(); if (!decisao) return
    setOcupado(true); setErro('')
    try {
      const corpo = decisao.tipo === 'providencia' ? { versao: detalhe.versao, sistema, acao: motivo }
        : { versao: detalhe.versao, motivo, evidencia, ...(decisao.tipo === 'atender' ? { decisao: resultado } : {}) }
      const item = await api(`/lgpd/${tipo}/${detalhe.id}/${decisao.caminho}`, { body: corpo })
      setDetalhe(item); setDecisao(null); await carregar()
    } catch (e: any) { setErro(e.message) }
    finally { setOcupado(false) }
  }
  const botaoAcao = (caminho: string, nome: string, permissao = caminho, tipoAcao?: Decisao['tipo']) => pode(cfg.recurso, permissao)
    ? <button key={caminho} disabled={ocupado} onClick={() => preparar(caminho, nome, tipoAcao)}>{nome}</button> : null

  if (!disponiveis.length) return <p className="erro">Sem permissão para consultar privacidade.</p>
  return <>
    <div className="cabecalho"><div><h1>Privacidade e LGPD</h1><p className="muted">{me.coligada.nome} · decisões, evidências e histórico por empresa</p></div>
      {pode(cfg.recurso, 'incluir') && <button className="primario" onClick={novo}>Novo registro</button>}</div>
    {erro && <div className="erro" role="alert">{erro}</div>}
    <div className="abas">{disponiveis.map(t => <button key={t} className={t === tipo ? 'ativa' : ''}
      onClick={() => navigate(t === 'tratamentos' ? '/lgpd' : `/lgpd/${t}`)}>{config[t].nome}</button>)}</div>
    <div className="filtros"><label>Estado <input value={estado} onChange={e => setEstado(e.target.value.toUpperCase())} placeholder="Todos" /></label>
      <button onClick={() => void carregar()}>Atualizar</button></div>
    <div className="tabela"><table><thead><tr><th>Registro</th><th>Processo</th><th>Estado</th><th>Versão</th><th>Ações</th></tr></thead>
      <tbody>{lista.map(x => <tr key={x.id}><td>{x[cfg.titulo]}</td><td>{x.processo_tratamento}</td><td>{x.estado}</td><td>{x.versao}</td>
        <td><button className="pequeno" onClick={() => void abrir(x.id)}>Abrir</button></td></tr>)}</tbody></table>
      {!lista.length && <p className="vazio">Nenhum registro encontrado.</p>}</div>

    {detalhe && !edicao && !decisao && <Modal titulo={`${cfg.nome} — ${detalhe[cfg.titulo]}`} onFechar={() => setDetalhe(null)} largo>
      {erro && <div className="erro" role="alert">{erro}</div>}
      <p><strong>{detalhe.estado}</strong> · versão {detalhe.versao} · empresa {me.coligada.nome}</p>
      <div className="botoes" style={{ justifyContent: 'flex-start' }}>
        <button onClick={() => void abrir(detalhe.id)}>Recarregar</button>
        {editavel[tipo].includes(detalhe.estado) && pode(cfg.recurso, 'alterar') && <button onClick={editar}>Editar cadastro</button>}
        {tipo === 'tratamentos' && (detalhe.estado === 'ATIVO' ? botaoAcao('inativar', 'Inativar', 'ativar') : botaoAcao('ativar', 'Ativar'))}
        {tipo === 'consentimentos' && detalhe.estado === 'PENDENTE' && botaoAcao('conceder', 'Registrar concessão')}
        {tipo === 'consentimentos' && detalhe.estado === 'CONCEDIDO' && botaoAcao('revogar', 'Revogar consentimento')}
        {tipo === 'solicitacoes' && detalhe.estado === 'RECEBIDA' && botaoAcao('triar', 'Validar identidade e triar')}
        {tipo === 'solicitacoes' && detalhe.estado === 'EM_ANALISE' && <>{botaoAcao('providencias', 'Adicionar providência', 'alterar', 'providencia')}{botaoAcao('atender', 'Registrar resposta final', 'atender', 'atender')}</>}
        {tipo === 'incidentes' && detalhe.estado === 'ABERTO' && botaoAcao('conter', 'Registrar contenção')}
        {tipo === 'incidentes' && detalhe.estado === 'CONTIDO' && botaoAcao('encerrar', 'Avaliar comunicação e encerrar')}
      </div>
      <div className="form">{cfg.campos.map(c => <div className={c.tipo === 'longo' ? 'span4' : 'span2'} key={c.chave}>
        <strong>{c.nome}</strong><p style={{ whiteSpace: 'pre-wrap' }}>{c.tipo === 'data' ? dataBR(detalhe[c.chave]) || '—' : detalhe[c.chave] ?? '—'}</p></div>)}</div>
      {tipo === 'tratamentos' && <><h2>Campos pessoais</h2><div className="tabela"><table><thead><tr><th>Entidade</th><th>Campo</th><th>Classificação</th><th>Acesso permitido</th></tr></thead>
        <tbody>{detalhe.campos_pessoais.map((c: any, i: number) => <tr key={i}><td>{c.entidade}</td><td>{c.campo}</td><td>{c.classificacao}</td><td>{c.acesso_permitido}</td></tr>)}</tbody></table></div></>}
      {tipo === 'consentimentos' && <p>Concedido em: {datas(detalhe.data_consentimento)} · Revogado em: {datas(detalhe.data_revogacao)}<br />Evidência de captura: {detalhe.evidencia || '—'}</p>}
      {tipo === 'solicitacoes' && <><p>Identidade validada: {detalhe.identidade_validada ? 'Sim' : 'Não'} · Responsável: {detalhe.responsavel_id ?? 'A definir'}</p>
        <h2>Providências</h2><div className="tabela"><table><thead><tr><th>Sistema</th><th>Ação</th><th>Responsável</th><th>Evidência</th><th>Conclusão</th></tr></thead>
          <tbody>{detalhe.providencias.map((p: any) => <tr key={p.id}><td>{p.sistema}</td><td>{p.acao}</td><td>{p.responsavel_id}</td><td>{p.evidencia ?? '—'}</td>
            <td>{p.concluida ? 'Concluída' : botaoAcao(`providencias/${p.id}/concluir`, 'Concluir', 'alterar')}</td></tr>)}</tbody></table></div>
        {detalhe.resultado && <p>Resposta: {detalhe.resultado}<br />Evidência: {detalhe.evidencia_resposta}</p>}</>}
      {tipo === 'incidentes' && <><p>Contenção: {detalhe.medidas_contencao || 'Pendente'}<br />Avaliação de comunicação: {detalhe.avaliacao_comunicacao || 'Pendente'}<br />Evidência: {detalhe.evidencia || '—'}
        <br />Prazo de referência para comunicar a ANPD e os titulares, se houver risco relevante: <strong>{dataBR(detalhe.prazo_comunicacao_anpd)}</strong> (3 dias úteis da ciência)</p>
        <EvidenciasLgpd entidade="incidentes" recurso="LGPD_INCIDENTES" d={detalhe} atualizar={d => { setDetalhe(d); void carregar() }} /></>}
      <h2>Histórico</h2><div className="tabela"><table><thead><tr><th>Quando</th><th>Autor</th><th>Ação</th><th>Estado</th><th>Motivo</th><th>Evidência</th></tr></thead>
        <tbody>{detalhe.historico.map((h: any) => <tr key={h.id}><td>{datas(h.ocorrido_em)}</td><td>{h.usuario_id}</td><td>{h.acao}</td><td>{h.estado_anterior ?? 'Novo'} → {h.estado_posterior}</td><td>{h.motivo}</td><td>{h.evidencia ?? '—'}</td></tr>)}</tbody></table></div>
    </Modal>}

    {edicao && <Modal titulo={`${edicao.id ? 'Editar' : 'Novo'} — ${cfg.nome}`} onFechar={() => !ocupado && setEdicao(null)} largo>
      <form onSubmit={salvar}>{erro && <div className="erro" role="alert">{erro}</div>}
        <div className="abas">{['Contexto corporativo', 'Identificação e operação', ...(tipo === 'tratamentos' ? ['Retenção', 'Campos pessoais'] : [])].map((t, i) =>
          <button type="button" key={i} className={aba === i ? 'ativa' : ''} onClick={() => setAba(i)}>{t}</button>)}</div>
        {aba === 0 && <p>Empresa: <strong>{me.coligada.nome}</strong>{edicao.id && <> · Estado: {edicao.estado} · Versão: {edicao.versao}</>}</p>}
        {aba === 0 && tipo !== 'tratamentos' && <label>Processo de tratamento
          {tratamentos.length ? <select required value={edicao.tratamento_id} onChange={e => setEdicao({ ...edicao, tratamento_id: Number(e.target.value) })}>
            {tratamentos.map(t => <option key={t.id} value={t.id}>{t.processo_tratamento} ({t.estado})</option>)}</select>
            : <input type="number" min={1} required value={edicao.tratamento_id} onChange={e => setEdicao({ ...edicao, tratamento_id: Number(e.target.value) })} />}</label>}
        <div className="form">{cfg.campos.filter(c => (c.aba ?? 1) === aba).map(c => <label className={c.tipo === 'longo' ? 'span4' : 'span2'} key={c.chave}>{c.nome}{c.opcional ? ' (opcional)' : ''}
          {c.opcoes ? <select value={edicao[c.chave]} onChange={e => setEdicao({ ...edicao, [c.chave]: e.target.value })}>{c.opcoes.map(v => <option key={v}>{v}</option>)}</select>
            : c.tipo === 'longo' ? <textarea rows={3} required={!c.opcional} value={edicao[c.chave] ?? ''} onChange={e => setEdicao({ ...edicao, [c.chave]: e.target.value })} />
              : <input type={c.tipo === 'data' ? 'date' : c.tipo === 'numero' ? 'number' : 'text'} min={c.tipo === 'numero' ? 0 : undefined} required={!c.opcional}
                value={edicao[c.chave] ?? ''} onChange={e => setEdicao({ ...edicao, [c.chave]: e.target.value })} />}</label>)}</div>
        {tipo === 'tratamentos' && aba === 3 && <><div className="tabela"><table><thead><tr><th>Entidade</th><th>Campo</th><th>Classificação</th><th>Acesso permitido</th><th></th></tr></thead>
          <tbody>{edicao.campos_pessoais.map((c: any, i: number) => <tr key={i}>{['entidade', 'campo', 'classificacao', 'acesso_permitido'].map(k => <td key={k}>
            <input aria-label={`${k} ${i + 1}`} required value={c[k]} onChange={e => setEdicao({ ...edicao, campos_pessoais: edicao.campos_pessoais.map((v: any, j: number) => j === i ? { ...v, [k]: e.target.value } : v) })} /></td>)}
            <td><button type="button" onClick={() => setEdicao({ ...edicao, campos_pessoais: edicao.campos_pessoais.filter((_: any, j: number) => j !== i) })}>Remover</button></td></tr>)}</tbody></table></div>
          <button type="button" onClick={() => setEdicao({ ...edicao, campos_pessoais: [...edicao.campos_pessoais, { entidade: '', campo: '', classificacao: '', acesso_permitido: '' }] })}>Adicionar campo</button></>}
        <div className="botoes"><button type="submit" className="primario" disabled={ocupado}>{ocupado ? 'Salvando…' : 'Salvar cadastro'}</button></div>
      </form></Modal>}

    {decisao && detalhe && <Modal titulo={decisao.nome} onFechar={() => !ocupado && setDecisao(null)}>
      <form onSubmit={executar}>{erro && <div className="erro" role="alert">{erro}</div>}
        <p>{detalhe[cfg.titulo]} · versão {detalhe.versao}</p>
        <div className="form">
          {decisao.tipo === 'providencia' && <label className="span4">Sistema<input required value={sistema} onChange={e => setSistema(e.target.value)} /></label>}
          <label className="span4">{decisao.caminho === 'encerrar' ? 'Avaliação de comunicação e justificativa do encerramento' : decisao.tipo === 'providencia' ? 'Providência a executar' : 'Justificativa / resultado'}
            <textarea required minLength={5} rows={4} value={motivo} onChange={e => setMotivo(e.target.value)} /></label>
          {decisao.tipo !== 'providencia' && <label className="span4">Referência da evidência<input value={evidencia} onChange={e => setEvidencia(e.target.value)} /></label>}
          {decisao.tipo === 'atender' && <label className="span4">Resultado<select value={resultado} onChange={e => setResultado(e.target.value)}><option>ATENDIDA</option><option>INDEFERIDA</option></select></label>}
        </div><div className="botoes"><button className="primario" type="submit" disabled={ocupado}>{ocupado ? 'Registrando…' : 'Registrar decisão'}</button></div>
      </form></Modal>}
  </>
}

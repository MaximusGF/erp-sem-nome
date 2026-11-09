// Peças comuns às telas de documento com fluxo: a linha de etapas e o painel "Próxima ação".
// São só apresentação — quem decide as transições continua sendo o backend.
import { Children, type ReactNode } from 'react'
import Icone from './Icone'

export type Etapa = { nome: string; estados: string[] }

/** Etapas anteriores ficam marcadas como feitas e a atual em destaque; em estado encerrado (cancelado etc.) nenhuma fica ativa. */
export function LinhaEtapas({ etapas, estado, encerrado, rotulo, titulo }: {
  etapas: Etapa[]; estado: string; encerrado?: boolean; rotulo?: string; titulo: string
}) {
  const atual = etapas.findIndex(e => e.estados.includes(estado))
  return (
    <ol className="etapas" aria-label={titulo}>
      {etapas.map((e, i) => {
        const situacao = encerrado ? 'futura' : i < atual ? 'feita' : i === atual ? 'atual' : 'futura'
        return (
          <li key={e.nome} className={`etapa ${situacao}`} aria-current={situacao === 'atual' ? 'step' : undefined}>
            <span className="marcador" aria-hidden="true">{situacao === 'feita' ? <Icone nome="check" tamanho={14} /> : i + 1}</span>
            <span className="nome">{e.nome}{situacao === 'atual' && rotulo && <small>{rotulo}</small>}</span>
          </li>
        )
      })}
    </ol>
  )
}

/** Diz o que fazer agora, explica o que impede de avançar e reúne os botões do passo atual. */
export function ProximaAcao({ texto, bloqueios, avisos, children }: {
  texto: ReactNode; bloqueios?: string[]; avisos?: string[]; children?: ReactNode
}) {
  return (
    <div className="proxima-acao">
      <div className="bloco-titulo">Próxima ação</div>
      <p>{texto}</p>
      {bloqueios && bloqueios.length > 0 && (
        <div className="erro" style={{ marginBottom: 8 }}><strong>O que impede de avançar</strong>
          <ul>{bloqueios.map(b => <li key={b}>{b}</li>)}</ul></div>
      )}
      {avisos && avisos.length > 0 && (
        <div className="aviso" style={{ marginBottom: 8 }}><strong>Atenção</strong>
          <ul>{avisos.map(a => <li key={a}>{a}</li>)}</ul></div>
      )}
      {Children.toArray(children).length > 0 &&
        <div className="botoes" style={{ justifyContent: 'flex-start', marginTop: 4 }}>{children}</div>}
    </div>
  )
}

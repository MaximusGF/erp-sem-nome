// Preferências de aparência do usuário, numa gaveta lateral. Cada escolha vale na hora e fica guardada neste navegador.
import { type Aparencia, mudarAparencia, useAparencia } from '../aparencia'
import Modal from './Modal'

type Grupo<K extends keyof Aparencia> = { chave: K; titulo: string; ajuda: string; opcoes: [Aparencia[K], string][] }

const GRUPOS: Grupo<keyof Aparencia>[] = [
  { chave: 'tema', titulo: 'Tema', ajuda: 'Automático acompanha o claro/escuro do aparelho; ou fixe um dos dois.',
    opcoes: [['auto', 'Automático'], ['claro', 'Claro'], ['escuro', 'Escuro']] },
  { chave: 'densidade', titulo: 'Densidade', ajuda: 'Compacta mostra mais linhas por tela; confortável dá mais respiro.',
    opcoes: [['confortavel', 'Confortável'], ['compacta', 'Compacta']] },
  { chave: 'texto', titulo: 'Tamanho do texto', ajuda: 'Aumenta textos, campos e tabelas de todas as telas.',
    opcoes: [['normal', 'Normal'], ['grande', 'Grande']] },
  { chave: 'painel', titulo: 'Menu da área', ajuda: 'Fixo deixa o painel da área aberto ao lado; recolhido abre só ao clicar numa área.',
    opcoes: [['fixo', 'Fixo'], ['recolhido', 'Recolhido']] },
  { chave: 'vidro', titulo: 'Efeito vidro', ajuda: 'Desligado, a barra superior e as janelas ficam opacas (mais leve em máquinas lentas).',
    opcoes: [[true, 'Ligado'], [false, 'Desligado (opaco)']] },
  { chave: 'movimento', titulo: 'Animações', ajuda: 'Reduzidas desligam transições e efeitos de movimento.',
    opcoes: [['padrao', 'Padrão'], ['reduzido', 'Reduzidas']] },
]

export default function Preferencias({ onFechar }: { onFechar: () => void }) {
  const ap = useAparencia()
  return (
    <Modal gaveta protegido={false} titulo="Preferências de aparência" onFechar={onFechar}>
      <p className="muted" style={{ marginTop: 0 }}>Valem só para você, neste navegador, e mudam na hora.</p>
      {GRUPOS.map(g => (
        <fieldset key={g.chave} className="preferencia">
          <legend>{g.titulo}</legend>
          <div className="segmentado">
            {g.opcoes.map(([valor, rotulo]) => (
              <label key={String(valor)} className={ap[g.chave] === valor ? 'marcado' : ''}>
                <input type="radio" name={`pref-${g.chave}`} checked={ap[g.chave] === valor}
                  onChange={() => mudarAparencia({ [g.chave]: valor } as Partial<Aparencia>)} />
                {rotulo}
              </label>
            ))}
          </div>
          <small>{g.ajuda}</small>
        </fieldset>
      ))}
      <div className="botoes"><button className="primario" onClick={onFechar}>Pronto</button></div>
    </Modal>
  )
}

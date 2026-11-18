// claude-2 — "olhinho" para mostrar/esconder a senha em QUALQUER campo de senha do sistema (login, troca de senha,
// cadastro de usuário, portal externo, segredos de integração), sem mexer em cada tela: o botão aparece sobre o fim do
// campo de senha que está com o foco. Não move o campo no DOM (o React continua dono dele); ao sair do campo, a senha
// volta a ficar escondida.
const ABERTO = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>'
const FECHADO = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9.9 5.2A10.4 10.4 0 0 1 12 5c6.4 0 10 7 10 7a17.6 17.6 0 0 1-3.2 4.1M6.6 6.6A17.4 17.4 0 0 0 2 12s3.6 7 10 7a9.7 9.7 0 0 0 5.4-1.6"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/><path d="M3 3l18 18"/></svg>'

export function iniciarOlhoSenha() {
  if (typeof document === 'undefined' || document.querySelector('.olho-senha')) return
  let alvo: HTMLInputElement | null = null
  let quadro = 0
  const botao = document.createElement('button')
  botao.type = 'button'
  botao.className = 'olho-senha'
  botao.tabIndex = -1
  botao.hidden = true

  const desenhar = () => {
    const visivel = alvo?.type === 'text'
    botao.innerHTML = visivel ? FECHADO : ABERTO
    botao.title = visivel ? 'Esconder a senha' : 'Mostrar a senha'
    botao.setAttribute('aria-label', botao.title)
  }
  const soltar = () => {
    cancelAnimationFrame(quadro)
    if (alvo && alvo.dataset.olho === '1') { alvo.type = 'password'; delete alvo.dataset.olho }
    alvo = null
    botao.hidden = true
  }
  // acompanha o campo (rolagem, janela que abre, teclado do celular) enquanto ele estiver com o foco
  const posicionar = () => {
    if (!alvo || !alvo.isConnected) { soltar(); return }
    const r = alvo.getBoundingClientRect()
    botao.hidden = r.width === 0
    botao.style.top = `${r.top + r.height / 2}px`
    botao.style.left = `${r.right - 4}px`
    quadro = requestAnimationFrame(posicionar)
  }

  document.addEventListener('focusin', e => {
    const t = e.target
    if (t instanceof HTMLInputElement && (t.type === 'password' || t.dataset.olho === '1') && !t.closest('.campo-senha')) {
      if (alvo !== t) { soltar(); alvo = t; desenhar(); posicionar() }
    } else if (t !== botao) soltar()
  })
  document.addEventListener('focusout', e => {
    if (e.target === alvo) setTimeout(() => { if (alvo && document.activeElement !== alvo) soltar() }, 0)
  })
  const segurarFoco = (e: Event) => e.preventDefault()  // tocar no olho não tira o foco do campo
  botao.addEventListener('mousedown', segurarFoco)
  botao.addEventListener('pointerdown', segurarFoco)
  botao.addEventListener('click', () => {
    if (!alvo) return
    const mostrar = alvo.type === 'password'
    alvo.type = mostrar ? 'text' : 'password'
    if (mostrar) alvo.dataset.olho = '1'
    else delete alvo.dataset.olho
    desenhar()
    alvo.focus()
  })
  document.body.appendChild(botao)
}

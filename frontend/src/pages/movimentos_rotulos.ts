// Nome legível dos status de pedidos e notas (só apresentação: a classe CSS continua sendo o código do status).
const ROTULO_STATUS: Record<string, string> = {
  ABERTO: 'Em aberto', APROVADO: 'Aprovado', CONCLUIDO: 'Concluído', ATENDIDO_PARCIAL: 'Atendido em parte',
  ATENDIDO: 'Atendido', ENCERRADO: 'Saldo encerrado', CANCELADO: 'Cancelado',
}
export const rotuloStatus = (s: string) => ROTULO_STATUS[s] ?? s.replace(/_/g, ' ')

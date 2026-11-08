# Guia de implantação e homologação

Para quem vai instalar, atualizar e homologar o ERP. A configuração de produção (HTTPS, cabeçalhos, backup,
retenção) está em [implantacao-producao.md](../implantacao-producao.md); a arquitetura, no
[documento do desenvolvedor](documento-desenvolvedor.md).

---

## 1. Ambientes

| Ambiente | Onde | Para quê |
|---|---|---|
| Local (Docker) | `docker compose up -d` na raiz; sistema em http://localhost:8080 | Desenvolvimento e testes locais |
| Homologação | Railway, projeto `erp-ijp` (Postgres + backend + frontend), `AMBIENTE=homologacao` | Teste pelos usuários com carga de dados em todos os fluxos |
| Produção | Servidor da empresa ou Railway com `AMBIENTE=producao` | Operação real; carga de demonstração desligada |

Produção e homologação são separadas: banco, segredos e endereço próprios. Nunca se restaura uma cópia de teste
sobre produção (a restauração pela aplicação só acontece em ambiente isolado).

## 2. Primeira instalação

1. Defina as variáveis do backend: `DATABASE_URL`, `SECRET_KEY`, `ENCRYPTION_KEY`, `ADMIN_PASSWORD`, `AMBIENTE`,
   `TZ=America/Manaus`. Os valores de homologação ficam só em `logs-validacao/railway-segredos.txt` (fora do git).
2. Suba os serviços. A primeira subida cria as tabelas e o administrador inicial com `ADMIN_PASSWORD`.
3. Entre como administrador e troque a senha. Cadastre empresas (coligadas), filiais e o perfil corporativo de
   cada filial (moeda, fuso, regime tributário com vigência).
4. Cadastre os perfis de acesso e os usuários reais (Administração do sistema → Usuários e acessos).
5. Configure parâmetros por área: contas contábeis, parâmetros financeiros, de estoque e de produção, certificados
   digitais (fiscal), convênios bancários.

## 3. Atualizar uma instalação com dados

A atualização nunca apaga dados.

```bash
# 1. publicar o código novo (exemplo no Railway)
railway up backend  --path-as-root --service backend  --detach
railway up frontend --path-as-root --service frontend --detach

# 2. conferir a subida
railway logs --service backend          # esperar "Application startup complete"

# 3. colunas novas ou alargadas em tabelas existentes (só adiciona/alarga, nunca remove)
railway ssh --service backend python tools/sincronizar_esquema.py            # mostra o que falta
railway ssh --service backend python tools/sincronizar_esquema.py --aplicar  # aplica
```

Tabelas novas são criadas na própria subida. O script de sincronização também recria as visões de consulta e o
dicionário de dados.

## 4. Carga de dados de homologação

```bash
railway ssh --service backend python tools/popular_testes.py
```

A carga é idempotente (pode rodar de novo sem duplicar) e deixa registros em vários estados em todos os módulos:
compras, estoque, financeiro, fiscal, RH, engenharia, qualidade, serviços, marketing/showroom/PLM/PMO, fluxos
F01–F18, governança de cadastros, IJP Intelligence etc. Ao terminar, mostra `N etapas OK, 0 com erro`. O
administrador técnico usado pela carga é desativado no fim.

<a id="usuarios-de-teste"></a>
### Usuários de teste (senha `Teste@2026`)

| Usuário | Papel |
|---|---|
| consultor@teste.local | Consultora comercial |
| vendedor@teste.local | Vendedor |
| comprador@teste.local | Compradora |
| aprovador@teste.local | Aprovador de compras |
| financeiro@teste.local | Financeiro |
| rh@teste.local | RH |
| diretor@teste.local | Diretor (aprovações de nível alto) |
| eng.gerente@, eng.lider@, eng.consultor@, eng.conferente@teste.local | Engenharia Bontempo |
| paulo.projetista@, carina@teste.local | Projetistas |
| gestor.obra@teste.local | Gestor de obra |
| rh.desenvolvimento@, avaliador@teste.local | Desenvolvimento de pessoas |
| marketing@teste.local | Gestora de marketing |
| showroom@teste.local | Operação de showroom (também atende a fila de serviços de TI da carga) |

Esses usuários não são administradores: cada um vê só o que o seu perfil permite, o que é parte do teste.

### Usuários por nível em cada módulo (senha `Teste@2026`)

Cada módulo tem quatro usuários, um por nível. O e-mail segue o padrão **`<nível>.<módulo>@teste.local`**, por
exemplo `diretor.financeiro@teste.local`, `gerente.compras@teste.local`, `analista.rh@teste.local`.

| Nível | O que pode no módulo |
|---|---|
| `analista` | Consultar, incluir, alterar, enviar e executar. Não aprova, não confere, não cancela e não exclui |
| `gestor` | O do analista, mais conferir, verificar, avaliar e inspecionar, cancelar e excluir |
| `gerente` | O do gestor, mais aprovar, autorizar, homologar, validar, publicar, liberar e decidir |
| `diretor` | Tudo do módulo, inclusive fechar, reabrir, estornar, encerrar, ver todos e dados sensíveis (como os dados médicos da SST) |

| Módulo (trecho do e-mail) | Sistema |
|---|---|
| `administracao` | Serviços globais: segurança, workflow, corporativo, documentos, LGPD, integrações, BI |
| `cadastros` | Cadastros e dados mestres |
| `comercial` | Comercial, CRM, formalização e serviços |
| `compras` | Compras e portal do fornecedor |
| `estoque` | Estoque, WMS e logística |
| `fiscal` | Fiscal |
| `financeiro` | Financeiro, tesouraria e bancário |
| `contabil` | Contabilidade e controladoria |
| `patrimonio` | Patrimônio |
| `rh` | RH, folha e desenvolvimento de pessoas |
| `qualidade` | Qualidade |
| `projetos` | Projetos e obras |
| `producao` | Produção e MRP |
| `manutencao` | Manutenção e facilities |
| `engenharia` | Engenharia de projetos (usa os perfis nativos: analista = consultor, gestor = líder, gerente = gerente, diretor = master) |
| `expansao` | Marketing, showroom, PLM, PMO, inovação, BPM e TI |
| `inteligencia` | IJP Intelligence |
| `juridico` | Jurídico e contratos |

Além do perfil do módulo, todos recebem a base comum (painel, central de tarefas, solicitações, relatórios e
linha do tempo). Gerente e diretor também aprovam tarefas do workflow e criam delegações. Na administração,
só o diretor altera usuários, perfis, coligadas e filiais; abaixo dele é só consulta.

Para testar a segregação, use dois níveis do mesmo módulo: o analista lança e o gerente aprova. Se o gerente
tentar aprovar o que ele mesmo lançou, o sistema recusa.

## 5. Roteiro de homologação

1. Siga o [roteiro de teste manual](roteiro-teste-manual.md) fase por fase; as fases 12.B a 12.O cobrem a v5/v6.
2. Para tentar quebrar o sistema, use os [casos de teste](casos-de-teste.md).
3. Registre cada defeito com tela, dados, mensagem e print, classificando a severidade (S1 a S4).
4. Critério de aceite de uma área: todos os passos do roteiro com o resultado esperado e nenhum defeito S1/S2
   aberto.

## 6. Verificação técnica

```bash
cd backend && .venv/Scripts/python -m pytest -q          # suíte completa (≈740 testes)
cd frontend && npx tsc --noEmit -p .                     # tipos do frontend
```

Os testes rodam em SQLite e recusam texto maior que o tamanho da coluna (como o Postgres faria) e nomes de tabela
duplicados entre módulos.

## 7. Operação

- **Backup:** automático no volume `/backups` do backend; copie para fora da máquina (ver implantação em
  produção, seção 3).
- **Rotinas agendadas:** Administração técnica → Rotinas (escalonar aprovações, efetivar mudanças
  organizacionais agendadas, avisar amostras atrasadas, alertas do BI etc.); acompanhe as execuções com erro.
- **Integrações:** Integrações → Monitor e Fluxos F01–F18 mostram eventos pendentes de entrega.
- **Senha do administrador:** é definida pelo próprio dono; a carga e as atualizações nunca a alteram.

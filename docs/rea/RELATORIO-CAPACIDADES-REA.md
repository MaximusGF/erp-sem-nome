# Relatório de capacidades da REA e inventário do TOTVS RM.NET

Data da coleta: 2026-10-20. Máquina: Windows 11 Pro 10.0.26200 (x64).
Alvo: `C:\TOTVS\RM.NET`, somente leitura. Nenhum binário foi executado ou alterado, e nenhum serviço, registro ou configuração foi mexido. O SHA-256 do `RM.exe` foi conferido antes e depois das análises e não mudou.

Arquivos deste diretório:

| Arquivo | Conteúdo |
|---|---|
| `RELATORIO-CAPACIDADES-REA.md` | Este relatório |
| `inventario-rm-net.csv` | Os 6.315 binários (.dll/.exe): caminho relativo, tamanho, versões, fabricante, .NET sim/não, nome e versão do assembly, arquitetura, assinatura Authenticode e assinante |
| `inventario-resumo.json` | Totais, fabricantes, camadas, mapa de módulos `RM.<prefixo>` e nomes de chaves de configuração, sem os valores |
| `evidencias/rea-inspect-managed-artifact-RM.exe.json` | Evidence REA da identidade PE/CLI do `RM.exe` |
| `evidencias/rea-inspect-managed-native-boundaries-RM.exe.json` | Evidence REA dos P/Invoke do `RM.exe` |

Os arquivos não contêm valores de configuração: hosts, portas, chaves de aplicação, certificados e URLs ficaram de fora. Os `.lic`, `.dat`, `.upd` e `.upg` não foram abertos.

---

## 1. Versão e estado da instalação

| Item | Estado verificado |
|---|---|
| Node.js | 22.19.0 (atende o mínimo da REA, `^22.19.0`) |
| npm | 11.6.0 |
| Claude Code | Extensão VS Code `anthropic.claude-code-2.1.304` (a 2.1.301 também está na pasta). O CLI `claude` não está no PATH. |
| REA instalada antes deste trabalho | **Não.** Não havia `rea` no PATH, pacote global, skill em `~/.claude/skills`, plugin (`installed_plugins.json` vazio) nem servidor MCP. O único MCP global é `n8n-fluxo`. |
| REA usada neste trabalho | `rea-agents@6.7.0` (npm, mantenedor `morluto`, repositório `github.com/morluto/rea`, publicado em 2026-10-18), instalado de forma isolada numa pasta temporária com `--ignore-scripts`. **Não** se rodou `rea setup` e não houve instalação global. Nenhuma configuração do Claude Code, VS Code, Codex, Gemini ou Copilot foi alterada. |
| Catálogo da versão (via `rea doctor`) | 153 comandos CLI, 207 ferramentas MCP, 6 prompts MCP, skill versão 42 |
| `rea doctor` | `healthy: false`. Node e host OK. Nenhum motor nativo (Hopper, Ghidra, IDA, JADX, Kuna). Registro MCP `missing` em todos os clientes detectados (claude_code em `~/.claude.json`, vscode, codex, copilot_cli, gemini_cli, antigravity). |
| Outras ferramentas | Presentes: .NET SDK 10.0.302, Python 3.14.0, Git 2.51.0, Docker, Chrome e Edge. Ausentes: Java/JDK, Ghidra, IDA, Hopper, JADX, apktool, adb, sqlite3, objdump, Rizin, Frida, tshark e Sysinternals sigcheck/strings. |

Todas as versões da REA no npm têm menos de duas semanas: a 5.0.0 saiu em 2026-10-07 e a 6.7.0 em 2026-10-18. O projeto é novo e muda rápido. Fixe a versão (`rea-agents@6.7.0`) em vez de usar `@latest`.

---

## 2. Catálogo de capacidades e resultado dos testes

Legenda de status:
- **OK-testado**: rodou aqui e devolveu o esperado num alvo de controle.
- **Parcial**: rodou, mas com limitação observada.
- **Ausente**: falta uma dependência; o `doctor` ou o `capabilities` confirma.
- **Host**: não suportado no Windows.
- **Não verificado**: existe no catálogo, mas não foi exercitado.

Alvos de controle usados nos testes:
- `Controle.Fiscal.dll`: biblioteca .NET 10 escrita para o teste, em versões v1.0.0 e v1.1.0. Tem uma classe, um método, um literal de string, uma constante e um `DllImport` conhecidos.
- Mini-app JavaScript de controle.
- HAR sintético com um POST.
- SQLite criado para o teste.
- `frontend/dist` deste ERP.

### 2.1 .NET (provedor `rea-dotnet-static`, embutido)

| Recurso | Comando CLI / ferramenta | Formatos | Dependências | Como verificar | Saída | Limitações | Status |
|---|---|---|---|---|---|---|---|
| Identidade PE/CLI e metadados | `inspect-managed-artifact <path>` | PE/CLI (.dll/.exe .NET Framework e .NET) | Nenhuma | `rea capabilities` mostra `available:true`; rodar no `Controle.Fiscal.dll` | Evidence JSON com SHA-256, cabeçalho PE/CLI, contagem de tabelas de metadados, assembly, `TargetFramework`, `AssemblyRef`, recursos, atributos | Não carrega o assembly, não resolve dependências pela CLR, não decompila C# | **OK-testado** (controle e `RM.exe`) |
| Membros, assinaturas, âncoras CIL, `ldstr`, arestas de chamada | `inspect-managed-members <path> [--type T]` | PE/CLI | Nenhuma | No controle, achou `CalculoIcms`, `Calcular` e o literal `"Base negativa"` | Tipos, métodos (com status do corpo), campos, `member_refs`, `call_edges`, `user_strings` e cobertura | 1) Limite de 64 MiB de representação: o `RM.Fin.Lan.Form.dll` (6,8 MB) falhou com `resource-limit`. 2) Uma constante `const string` não usada por `ldstr` não aparece, pelo comportamento do compilador. 3) Não produz C#. | **OK-testado** e **Parcial** em assemblies grandes |
| Fronteiras nativas (P/Invoke) | `inspect-managed-native-boundaries <path>` | PE/CLI | Nenhuma | No controle, achou `kernel32.dll!GetTickCount` | `module_refs`, `pinvoke_imports`, `native_implementations` | Lista só as declarações. Exports e endereços nativos exigem provedor nativo. | **OK-testado** |
| Comparação de builds | `compare-managed-members <left> <right>` | PE/CLI | Nenhuma | No controle v1 contra v2, achou o método `Reduzir` adicionado e o corpo de `Calcular` alterado | Membros adicionados, removidos e alterados, casados por tipo, nome e assinatura | Exige duas builds distintas | **OK-testado** |
| Verificação P/Invoke × nativo | `verify-managed-native-boundaries` | Evidence | Evidence nativa (Ghidra/IDA) | — | — | Depende do provedor nativo | **Ausente** |
| Importar reconstrução de decompilador | `import-managed-reconstruction` | Saída de decompilador | Decompilador externo (a REA não decompila C#) | — | — | — | **Não verificado** |
| Grafo de aplicação gerenciada | `project-managed-application-graph` | Evidence gerenciada | — | — | — | — | **Não verificado** |

### 2.2 Executáveis e bibliotecas em geral

| Recurso | Comando | Formatos | Dependências | Saída | Limitações | Status |
|---|---|---|---|---|---|---|
| Inspeção de artefato e "próximas sondagens" | `inspect-artifact <arquivo>` (MCP `inspect_artifact`, `inventory_artifact`) | Arquivo ou bundle macOS | Embutido | Observações e próximas sondagens | **Diretório é recusado** (`target_unavailable`). Só JS/Electron aceitam diretório. | **OK-testado** com arquivo |
| Recursos PE (versão, ícones, manifestos) | `inspect-pe-resources <path>` | PE32/PE32+ | Embutido | Identidades de recurso, faixas, hashes, grupos de ícone | Teto padrão de 64 MiB por arquivo | **OK-testado** (controle e `RM.exe`) |
| Extração segura | `extract-artifact` | Godot PCK, ASAR e contêineres | Embutido | Arquivos extraídos com proveniência | Grava em disco | **Não verificado** (não se aplica ao RM) |
| Layout ELF | `inspect-binary-layout` | ELF | pwntools (Linux) | — | Só ELF | **Host** (o RM é PE) |
| Go, Rust, WASM, IL2CPP, Flutter, EVM, firmware | `inspect-go-binary`, `inspect-rust-binary`, `inspect-wasm-artifact`, `inspect-il2cpp-metadata`, `identify-flutter-build`, `inspect-evm-interface`, `extract-firmware` | Específicos | Variam (WABT, Binwalk e outros) | — | Não se aplicam ao RM | **Não verificado** |

### 2.3 Análise nativa (pseudocódigo, assembly, strings, símbolos, xrefs)

| Recurso | Comando | Dependências | Status |
|---|---|---|---|
| Visão geral, busca, função, decompilação, xrefs, trace, instruções, bytes, call graph | `analyze --provider`, `search`, `function`, `decompile`, `xrefs`, `trace`, `instructions`, `read-bytes`, `search-bytes`; MCP `binary_overview`, `list_strings`, `get_call_graph` | Um destes: **Ghidra 12.1.x** (`GHIDRA_INSTALL_DIR`, mais JDK; suporte Windows experimental), **IDA** (`REA_IDA_MCP_CONFIG`) ou **Hopper** (macOS ou Linux) | **Ausente** (doctor: `missing_analysis_engine`) |
| objdump, Rizin, Cutter, GDB | `inspect-with-objdump`, `execute-rizin-command`, `cutter-command`, `debug-with-gdb`, `debug-with-rizin` | Ferramentas fornecidas pelo usuário (a REA não instala) | **Ausente** |
| Kuna, JEB | `decompile-jeb-item` e afins | `REA_KUNA_COMMAND`; cliente JEB (`REA_JEB_MCP_URL`) | **Ausente** |
| Instrumentação Frida | `instrument-with-frida` | Frida | **Ausente**. Também seria análise dinâmica de processo, fora do escopo autorizado. |

### 2.4 JavaScript, Electron, web e rede

| Recurso | Comando | Formatos | Dependências | Resultado do teste | Status |
|---|---|---|---|---|---|
| Reconstrução estática de app JS/Electron | `analyze-javascript-application <dir>` (MCP `analyze_javascript_application`) | Diretório, `.asar` | Node e npm | Mini-app de controle: achou o endpoint `/api/titulos`. `frontend/dist` deste ERP (bundle de 312 KB): **parou no limite interno de 300 s**, com evidência marcada como incompleta. | **OK-testado** em alvo pequeno e **Parcial** em bundle real |
| Comparação de versões e de fonte × bundle | `compare-application-versions`, `compare-source-to-bundle`, `compare-javascript-export-shapes` | Evidence JS | — | — | **Não verificado** |
| Fusíveis e página Electron | `inspect-electron-fuses`, `inspect-electron-page`, `capture-electron-scenario` | App Electron | Electron e CDP | — | **Não verificado** (o RM não é Electron) |
| Sites e comportamento de interface | `inspect-web-page`, `capture-browser-scenario`, `capture-web-screenshot`, `observe-web-execution`, `observe-web-session`, `discover-webmcp-tools` | Página viva via CDP | Navegador da família Chrome com CDP em loopback (Chrome e Edge **estão instalados**) | — | **Não verificado**. Exige abrir o navegador com porta de depuração. |
| Capturas de rede salvas | `inspect-web-network-capture <path> har\|mitmproxy\|saz\|qlog` | HAR, Fiddler SAZ, mitmproxy, qlog | Embutido para HAR | HAR de controle: achou `POST /api/titulos` → 201. Caminho absoluto obrigatório. Tem `--sensitive-value` para mascarar valores. | **OK-testado** |
| pcap e TShark | `inspect-pcap-capture`, `inspect-packet-capture` | pcap, pcapng | tshark e capinfos | — | **Ausente** |

### 2.5 Processos, Android, SQLite, macOS

| Recurso | Comando | Dependências | Status |
|---|---|---|---|
| Captura de comportamento de processo | `capture-process <scenario.json>`, `compare-process-captures` | README: Linux ou macOS com PTY nativo | **Host** (não testado). Também executaria o alvo, fora do escopo autorizado. |
| UI nativa | `capture-native-ui-scenario`, `observe-native-ui` | macOS | **Host** (`unsupported_host`) |
| APK | `inspect-android-package`, `inspect-android-class` e afins | JADX headless (`REA_JADX_MCP_JAR`) e JDK | **Ausente** |
| Dispositivo Android | `list-adb-devices`, `pull-adb-package` e afins | adb | **Ausente** |
| Recursos Android | `decode-android-resources` | apktool | **Ausente** |
| SQLite | `inspect-sqlite-database <path> [--table --row-limit]` | **Node 24.15+ ou 26+** (API `DatabaseSync.limits`) | **Ausente**. Testado: `capability_unavailable` com Node 22.19. |
| Mach-O, plist, assinatura Apple | `inspect-macho`, `inspect-plist`, `inspect-signature` | macOS | **Host** |

### 2.6 Evidências, sessões, exportação e reconstrução

| Recurso | Comando / ferramenta | Dependências | Status |
|---|---|---|---|
| Registro de Evidence por operação | Saída de todo comando: `evidence_id`, `subject.digest.sha256`, `provider`, `normalized_result`, `limitations` | — | **OK-testado** (todas as saídas acima) |
| Sessão e bundle de evidências | MCP `binary_session`, `open_binary`, `get_evidence_bundle`, `export_evidence_bundle`, `record_unknown`, `list_unknowns` | Servidor MCP ativo (`rea mcp`) registrado no cliente | **Requer configuração**. O MCP não está registrado. |
| Importar, exportar e comparar bundles | `evidence-import`, `evidence-export`, `compare`, `inspect-evidence-bundle` | Bundle exportado de uma sessão MCP | **Requer configuração**. Testado: um registro isolado é recusado ("Expected an Evidence bundle with records and manifest arrays"). |
| Reconstrução e cobertura | `build-reconstruction-obligation-ledger`, `evaluate-reconstruction-coverage`, `import-reference-source` | Evidence | **Não verificado** |
| Ambiente reproduzível a partir de captura | `environment-serve`, `environment-export` | Manifesto e captura | **Não verificado** |
| Servidor MCP | `rea mcp` (stdio), `rea mcp --http`, `rea setup`, `rea mcp doctor` | `rea setup` grava a configuração do cliente, com backup | **Não instalado** (decisão deste trabalho; ver seção 6) |

---

## 3. Inventário de `C:\TOTVS\RM.NET`

### 3.1 Números gerais

| Item | Valor |
|---|---|
| Arquivos | 6.369 (3.446 MB) |
| Binários `.dll`/`.exe` | 6.315, dos quais **6.267 são .NET** e 48 nativos |
| Assinatura Authenticode | 6.313 `Valid` (6.311 de **TOTVS S.A.** e 2 de Microsoft Windows) e 2 `NotSigned` |
| Pastas | raiz (2.636 binários), `UPDATE_LastVersion` (2.954), satélites de idioma `pt-BR`, `pt` e `es` (cerca de 240 cada), `runtimes/win-{x86,x64,arm64}`, `X86` e `X64` (só `SQLite.Interop.dll`) |
| `UPDATE_LastVersion` | Os 2.509 binários com o mesmo nome na raiz têm a mesma FileVersion, e uma amostra de SHA-256 deu idêntica. É uma cópia de staging do atualizador, **não** outra build. Por isso a comparação de builds não se aplica aqui. |
| Versão do produto | `RM` **12.1.2606.x**: 1.408 assemblies em 12.1.2606.1 e patches 12.1.2606.105 a 138. Restam 68 assemblies em 12.1.2310.1. |
| Assemblies `RM.*` na raiz | 1.822, sendo 16 executáveis |

### 3.2 Executáveis RM na raiz

`RM.exe` (cliente), `RM.Atualizador.exe`, `RM.Atualizador.GetLog.exe`, `RM.Atualizador.LogViewer.exe`, `RM.Update.exe`, `RM.UpdateConfig.exe`, `RM.AliasManager.exe`, `RM.Rpt.Executor.exe`, `RM_REL_Viewer.exe` (nativo), `RM.Script.Executor.exe`, `RM.TotvsAudit.exe`, `RM.Bis.CuboViewer.exe`, `RM.DescaracterizadorBaseDados(.ConsoleApp).exe`, `RM.Eng.StressAgent.exe`, `RM.Eng.StressClient.exe`, `RM.TstExec.Executor.exe` e `TotvsWSClient.exe`. Há ainda os suplementos Office (VSTO) `TotvsExcel2007`, `TotvsWord2007`, `RM.Fin.FluxoCaixa.API` e `RM.Glb.PlanilhaNet.API`.

### 3.3 Componentes de terceiros (pelo `CompanyName`)

Na raiz, são 268 assemblies DevExpress (v24.1), cerca de 230 Microsoft e outros de SAP/Business Objects (Crystal Reports), Infragistics, Serilog, Xbim (BIM), Google, CoreWCF, Neurotechnology (biometria), SpreadsheetGear, Aspose.Tasks, AWS S3, Adyen e CyberSource (pagamentos), HL7 e Firely FHIR (saúde), Bematech (automação comercial), Newtonsoft.Json e AutoMapper. A lista completa está no CSV.

Os 19 nativos da raiz incluem `DllInscE32.dll` (provavelmente validação de inscrição estadual; não verificado), DLLs de leitores biométricos (`GrFingerX`, `VFinger`, `UsbApi` e afins), `dsofile`, `msvcr71`/`msvcp71`, `xmogrt.dll` e `RM_REL_Viewer.exe`.

### 3.4 Configuração (somente nomes de chaves)

| Arquivo | Runtime | Chaves |
|---|---|---|
| `RM.exe.config`, `RM.AliasManager`, `RM.TotvsAudit`, `RM.Atualizador.LogViewer` | .NET Framework 4.6 (`supportedRuntime`) | `CONFIGGLOBALADDRESS`, `CONFIGGLOBALAPPKEY` |
| `RM.Atualizador.exe.config`, `RM.Script.Executor.exe.config` | .NET Framework 4.6 | `Host`, `Port`, `JobServer3Camadas`, `EnableSecurity`, `EnableCompression`, `CERTIFICATEFINDVALUE`, `LibPath`, `ActionsPath`, `LocalizationLanguage`, `EnableDynamicLocalization` |
| `RM.Fin.FluxoCaixa.API.dll.config`, `RM.Glb.PlanilhaNet.API.dll.config` | — | As chaves acima mais `API_BASEURL`, `HTTP_BASEURL`, `UPDATESERVER` e 9 chaves `rmsaude_*` |
| `RM.ini`, `RM.exe.ini` | — | `[.NET Framework Debugging Control]`: `GenerateTrackingInfo`, `AllowOptimize` |

### 3.5 Módulos instalados (prefixo `RM.<X>`)

A interpretação vem da nomenclatura pública da linha RM. Só "BI" e "Relatórios" foram confirmados pelo nome dos executáveis. As demais são **prováveis** e a tabela completa está em `inventario-resumo.json`.

| Prefixo | Binários | Provável módulo | Relação com o ERP próprio |
|---|---|---|---|
| `RM.Fin` | 87 | Financeiro (Fluxus) | **Financeiro** |
| `RM.Ctb` | 57 | Contabilidade (Saldus) | **Contábil** |
| `RM.Fis` | 75 | Fiscal (Liber) | **Fiscal** |
| `RM.Mov` / `RM.Est` / `RM.Cmp` | 43 / 40 / 21 | Movimentos e faturamento / Estoque / Compras (Nucleus) | **Comercial** e **Compras** |
| `RM.Fop` / `RM.Rhu` / `RM.Pto` / `RM.Smt` | 89 / 90 / 94 / 28 | Folha (Labore) / RH (Vitae) / Ponto (Chronus) / SST | **RH** |
| `RM.Pat` | 55 | Patrimônio (Bonum) | Patrimônio |
| `RM.Glb` / `RM.Lib` | 67 / 53 | Global (cadastros compartilhados) / framework | Cadastros e core |
| `RM.CRM`, `RM.Ctr`, `RM.Prj`, `RM.PCP`, `RM.Mnt`, `RM.Imb`, `RM.Sau*`, `RM.Edu*`, `RM.Bib` e outros | — | CRM, contratos, projetos e obras, produção, manutenção, imobiliário, saúde, educacional, biblioteca | Fora do escopo dos seis módulos |

Ter os binários instalados **não** significa que a empresa licenciou o módulo. O cliente RM é distribuído com o pacote completo.

---

## 4. Evidências da aplicação da REA no RM

### 4.1 `RM.exe` (REA: `inspect-managed-artifact`, `inspect-managed-native-boundaries`, `inspect-pe-resources`, `inspect-managed-members`)

- PE32, IL-only, `anycpu`, sem strong name, sem ReadyToRun. `TargetFramework` **.NET Framework 4.8**. Assembly `RM` 12.1.2606.117. SHA-256 `20b5c637…eb2e`.
- `AssemblyRef` (32): DevExpress v24.1 (XtraGrid, XtraBars, XtraEditors, RichEdit), MetroFramework, **Microsoft.Web.WebView2** (WinForms), Newtonsoft.Json, **System.ServiceModel** (WCF), System.Web, System.Windows.Forms e os assemblies `RM.Lib`, `RM.Lib.Client`, `RM.Lib.WinForms`, `RM.Lib.Chromium`, `RM.Lib.Monitoring.Tracklog`, `RM.Lib.Nps.Client` e `RM.Lib.Version`.
- P/Invoke: só `shell32!Shell_NotifyIcon`, `kernel32!AllocConsole` e `gdi32!AddFontMemResourceEx`.
- Metadados: 51 tipos, 739 métodos, 9.331 arestas de chamada, cobertura `complete`.

### 4.2 Arquitetura da instalação

Pelos nomes de assembly:

| Sufixo | Quantidade |
|---|---|
| `*.Intf` | 728 |
| `*.Form` | 591 |
| `*.IService` | 157 |
| `*.IServer` | 36 |
| `*.Server` / `*.Service` | **apenas 2** |

Somado às chaves `Host`/`Port`/`JobServer3Camadas` e à referência a WCF, isso indica que **esta pasta é o cliente "smart client" de uma arquitetura em 3 camadas**: telas (`Form`), contratos e estruturas de dados (`Intf`) e contratos de serviço (`IService`). O servidor de aplicação (RM.Host), onde fica a maior parte do processamento, **não está nesta pasta**. Esta é uma inferência por nomenclatura e configuração, não uma prova. Não se examinou o servidor.

Amostra do Financeiro com `inspect-managed-members` (somente contagens):

| Assembly | Tipos | Métodos (com corpo / sem corpo) | Arestas de chamada | Literais `ldstr` | Cobertura |
|---|---|---|---|---|---|
| `RM.Fin.Baixa.IService.dll` | 10 | 219 (219 / 0) | 32 | 1 | complete |
| `RM.Fin.Lan.IService.dll` | 477 (32 interfaces) | 6.146 (5.561 / 585) | 3.467 | 530 | complete |
| `RM.Fin.Lan.Intf.dll` | 632 (60 interfaces) | 15.787 (15.160 / 627) | 46.711 | 3.074 | complete |
| `RM.Fin.Lan.Form.dll` | — | — | — | — | **unavailable** (limite de 64 MiB) |

Os assemblies `Intf` e `IService` têm muitos métodos com corpo, compatíveis com DTOs, acessores e DataSets tipados. A natureza desses corpos **não foi examinada**: o conteúdo dos métodos e os literais não foram abertos nem reproduzidos (ver seção 5).

---

## 5. Limitações técnicas e de escopo

1. **Regras de negócio não saem desta pasta.** O cliente contém sobretudo UI e contratos. A lógica de servidor e os dados (banco do RM) não estão aqui. Metadados, nomes e literais não revelam regras de cálculo, parametrizações nem exceções.
2. **Licença e propriedade intelectual.** O código do RM é da TOTVS S.A. (todos os binários estão assinados por ela) e é protegido pela Lei 9.609/1998. Este trabalho ficou em metadados de identificação, dependências e contagens agregadas. **Não** houve decompilação, extração de corpos de método nem cópia de literais ou telas. O contrato de licença da empresa com a TOTVS não foi lido; confirme com o jurídico antes de qualquer análise mais profunda. Esta é a mesma linha já adotada no projeto: as regras do ERP vêm da legislação.
3. **A REA não decompila C#.** Para .NET ela entrega metadados, assinaturas, âncoras CIL, chamadas e literais.
4. **Limite de 64 MiB de representação** em `inspect-managed-members`: assemblies `Form` grandes ficam sem cobertura.
5. **Timeout de 300 s** em `analyze-javascript-application` para bundles da ordem de 300 KB.
6. **Análise nativa indisponível** (sem Ghidra, IDA ou Hopper). Só afetaria 48 DLLs nativas, quase todas de terceiros (biometria, runtime C), sem relação com os seis módulos.
7. **Análise dinâmica não executada.** `capture-process` não é suportado no Windows, e executar o RM sairia do escopo autorizado.
8. **Sem sessão MCP**, não existe bundle de evidências consolidado. Cada saída CLI é um registro Evidence individual, com SHA-256 do alvo.
9. As assinaturas foram verificadas com `Get-AuthenticodeSignature`. A cadeia e a revogação seguem a política padrão do Windows.

---

## 6. Recursos ausentes ou que exigem configuração

| Recurso | O que falta | Como habilitar | Vale para este projeto? |
|---|---|---|---|
| Servidor MCP da REA no Claude Code (sessões, bundles, unknowns) | Registro do cliente | `npx rea-agents@6.7.0 setup` (interativo, revisa as mudanças e faz backup de `~/.claude.json`). Depois, reinicie o VS Code e rode `rea doctor`. | Útil para auditoria das análises. Não é necessário para o ERP. |
| SQLite | Node 24.15+ | Instalar Node 24 LTS (via nvm-windows) e manter o 22 para o restante | Sim: para inspecionar bancos SQLite do próprio ERP ou de fornecedores |
| Nativo (Ghidra) | Ghidra 12.1.x e JDK 21 | Instalar e definir `GHIDRA_INSTALL_DIR`. Suporte Windows experimental. | Baixo |
| IDA, Hopper, JEB, Kuna | Licenças comerciais e instalação | Ver `docs/ida-provider.md` no repositório da REA | Não |
| Android | JADX-headless-mcp 0.7.1, JDK, adb, apktool | Variáveis `REA_JADX_MCP_JAR` e outras | Não, a menos que surja um app móvel |
| pcap | Wireshark (tshark e capinfos) | Instalar Wireshark | Opcional (diagnóstico de integrações) |
| Captura de navegador | Chrome ou Edge com `--remote-debugging-port` em loopback | Abrir um perfil separado com CDP | Sim, para testar **as telas do próprio ERP** |

---

## 7. Recomendações para o próximo estágio

1. **Não use os binários do RM como fonte de regras.** Use a instalação só como **mapa de escopo**: quais módulos e funções existem, como a tabela 3.5. As regras continuam vindo da legislação, de normas e manuais oficiais (SEFAZ, RFB, eSocial, CPC/CFC) e do conhecimento operacional dos usuários.
2. **Para migrar dados RM → ERP**, use os dados que pertencem à empresa por canais suportados: consultas SQL no banco do RM com autorização do responsável, exportações, relatórios ou as APIs REST documentadas pela TOTVS (a configuração já referencia `API_BASEURL`). Isso é interoperabilidade com os próprios dados, não engenharia reversa do produto.
3. **Use a REA no que agrega ao ERP:**
   - `inspect-web-network-capture` em HARs do próprio frontend, para documentar a API.
   - `analyze-javascript-application` e `compare-application-versions` no `frontend/dist` entre releases. Antes, reduza o bundle com code-splitting, porque o bundle atual atinge o timeout.
   - `inspect-sqlite-database`, depois de instalar o Node 24.
   - `compare-managed-members` e `inspect-managed-native-boundaries` em DLLs .NET de **fornecedores com quem houver integração** e autorização (por exemplo, SDKs de TEF ou de impressora fiscal).
4. **Dependências técnicas antes de ampliar os seis módulos.** Comercial, Financeiro, Contábil, Fiscal e Folha já estão implementados; Compras está parcial. Do README e do código atual, faltam:
   - Migrações com **Alembic** (hoje se usa `create_all`). É pré-requisito para evoluir o esquema sem perder dados.
   - **Perfis de acesso por módulo e trilha de auditoria** (o módulo `seguranca` existe; falta auditoria de alterações). São transversais e devem vir antes de novas telas.
   - Cadastros compartilhados, empresa/filial (`X-Filial-Id`) e centro de custo já existem. Revisar a consistência multiempresa antes da integração fiscal.
   - Integrações externas com certificado A1: SEFAZ, eSocial, CNAB/PIX e SPEDs.
   - Pendências por módulo: cotação e solicitação de compras; Vitae, Chronus e SST no RH; relatórios legais.
5. **Correção no README do ERP.** A tabela atribui "Bis" ao patrimônio. No RM, `RM.Bis` é BI (`RM.Bis.CuboViewer.exe`) e patrimônio é `RM.Pat` (provavelmente RM Bonum).

---

## 8. Recursos utilizáveis imediatamente

| Imediato (testado nesta máquina) | Exige configuração |
|---|---|
| `inspect-managed-artifact`, `inspect-managed-members`, `inspect-managed-native-boundaries`, `compare-managed-members`, `inspect-pe-resources`, `inspect-artifact` (arquivo), `inspect-web-network-capture` (HAR), `analyze-javascript-application` (alvos pequenos), `doctor`, `capabilities`, `providers` | MCP no Claude Code (`setup`), SQLite (Node 24.15+), captura de navegador (CDP), análise nativa (Ghidra, IDA ou Hopper), Android (JADX, JDK, adb, apktool), pcap (tshark), bundles e sessões de evidência (MCP) |

Para usar a REA sem instalar nada global, rode a versão fixa via npx:

```bash
npx -y rea-agents@6.7.0 inspect-managed-artifact "C:/caminho/arquivo.dll" --format json
```

---

## 9. Referências

- Repositório oficial: https://github.com/morluto/rea (README, `docs/cli.md`, `docs/mcp-contracts.md`, `docs/installation.md`)
- Pacote npm: https://www.npmjs.com/package/rea-agents (versão 6.7.0, mantenedor `morluto`)
- Site: https://rea.tools
- Saídas locais desta versão: `rea --help`, `rea doctor --json`, `rea capabilities --json`, `rea providers --json` e `rea <comando> --help`
- Lei 9.609/1998 (proteção de programa de computador no Brasil)

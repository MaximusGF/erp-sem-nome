# IJP Ponto — app Android do tablet de ponto (claude-2)

O app é a tela do tablet do ERP (`/totem`) empacotada com Capacitor 8.6.0. O colaborador cadastra o rosto no
sistema web (Meu espaço › Ponto facial); o tablet só bate o ponto. O reconhecimento é feito no sistema web (OpenCV).

## Primeira abertura no tablet
1. Permitir a câmera.
2. **Endereço do sistema**: `https://erp-grupo-ijp.up.railway.app` (produção, depois do deploy do ponto facial) ou,
   no teste local, `http://<ip-do-computador>:5182`.
3. **Código do tablet**: gerado pelo RH em RH › Ponto facial › Tablets (aparece uma vez).

## Gerar o APK (Windows)
Pré-requisitos: Node, Android SDK (`%LOCALAPPDATA%\Android\Sdk`, plataforma 36) e **JDK 21**.

```
cd tablet-ponto
npm install
set JAVA_HOME=<pasta do JDK 21>
npm run apk
```
Saída: `android/app/build/outputs/apk/debug/app-debug.apk` (assinado com a chave de depuração desta máquina —
para atualizar o app no tablet, gerar sempre na mesma máquina, ou criar uma chave própria de assinatura).

## O que o app faz além da página web
- Tela cheia e tela sempre ligada (MainActivity).
- Chamadas ao sistema pela camada nativa (CapacitorHttp): sem CORS, funciona com qualquer endereço.
- HTTP simples permitido (rede local de teste); em produção usar HTTPS.

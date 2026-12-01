# AutoBrowser — pacote para gerar EXE Windows

Este projeto foi preparado para compilar o aplicativo em um runner Windows do GitHub Actions.
O executável usa o Microsoft Edge instalado no Windows, evitando incluir um Chromium separado.

## Como gerar o EXE
1. Crie um repositório no GitHub e envie o conteúdo desta pasta.
2. Abra a aba **Actions** do repositório.
3. Se solicitado, habilite workflows.
4. Selecione **Build AutoBrowser for Windows** e clique em **Run workflow**.
5. Aguarde a conclusão.
6. Abra a execução concluída, vá em **Artifacts** e baixe `AutoBrowser-Windows`.
7. Extraia o ZIP e execute `AutoBrowser.exe`.

## Requisitos no computador de destino
- Windows 10/11 64-bit.
- Microsoft Edge instalado.
- Conexão com internet para acessar sites.

## Limites de uso
O app executa testes funcionais de um caso por vez, com dados de teste conhecidos.
Use somente em sites próprios ou autorizados. Não automatiza adivinhação de senhas/respostas secretas,
nem contorna CAPTCHA, autenticação ou limites de acesso.

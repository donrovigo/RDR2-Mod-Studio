# 🤠 RDR2 Mod Studio (v1.8.0)

**Suíte completa, gratuita e em Português-BR para gerenciar mods, diagnosticar erros e otimizar o Red Dead Redemption 2 (Modo História) no PC.**

---

## ✨ Principais Recursos

- **🧭 Primeiros Passos (Guia Interativo):** checklist automático que verifica o que já está configurado no seu PC, com barra de progresso e botões de ajuda **`?`** em todas as telas.
- **📦 Início & Jogo:** auto-detecção da pasta do RDR2 (Steam, Epic ou Rockstar), verificação de saúde da base (`ScriptHookRDR2.dll`, `dinput8.dll`, `lml`) e sincronização com ModManager.
- **📥 Mods & Downloads:**
  - **Ferramentas Base do GitHub** em 1 clique (grátis, sem login e sem navegador).
  - **Integração Nexus Mods (Opcional):** lista *Em Alta*, changelogs, suporte a links `nxm://` e Personal API Key salva apenas localmente.
  - **Instalador Local (`.zip`, `.rar`, `.7z`):** com **Modo Live Seguro** (bloqueia conteúdo +18 e pasta `stream` solta), **Perfis 1-Clique**, **Estilos de Gameplay** e **Calibrador Dia/Noite & Teclas**.
- **🩺 Doutor & Erros:**
  - **🔎 Buscar Bugs & Soluções:** pesquisa instantânea para *Bug da Sadie (Epílogo)*, *Travamento no Tiroteio (Modo Tiroteio Liso)*, *Erro 17*, *Unknown Error FFFFFFFF*, *ERR_GFX_STATE*, *Tela Preta*, *Saint Denis* e conflitos de LML/ASI.
  - **Quarentena Externa & Cofre de Saves:** isola mods problemáticos sincronizando o `mods.xml` e faz backup preventivo antes de alterar pastas.
- **📊 PC & VRAM:** scanner de CPU/GPU/RAM, gravador de benchmark com relatório completo + geração de **Card PNG** e calibrador de `system.xml` por VRAM (4, 6, 8 ou 12 GB).
- **🛡️ Blindagem de 10s (Opcional — apenas para Erro 17):** vem desativada por padrão; quando necessária, aguarda 10s após o carregamento dos scripts no Modo História para isolar apenas os executáveis do jogo (mantendo OBS, Discord e navegador online) e desativa automaticamente ao fechar o `RDR2.exe`.
- **🔄 Auto-Update & Rollback:** verificação automática de novas versões via GitHub Releases.

---

## 🚀 Como Instalar

1. Baixe o **`RDR2_ModStudio_Setup_v1.8.0.exe`** na aba **[Releases](https://github.com/donrovigo/RDR2-Mod-Studio/releases/latest)**.
2. Execute o instalador *(se o Windows SmartScreen aparecer, clique em **Mais informações → Executar assim mesmo**)*.
3. Siga a aba **Primeiros Passos** dentro do programa.

> ⚠️ **Aviso:** Utilize mods **apenas no Modo História (offline)**. Nunca entre no Red Dead Online com arquivos de mod na pasta do jogo.

---

## 🛠️ Compilar do Código-Fonte

    Gerar_Instalador_Completo.bat

Requisitos: Python 3.10+ (`pyinstaller`, `customtkinter==5.2.2`, `pillow`, `pystray`) e Inno Setup 6.

---

## 💚 Apoiar o Projeto

Se o **RDR2 Mod Studio** ajudou na sua jogatina:
- ⭐ Deixe uma estrela aqui no repositório!
- 💚 Apoie via LivePix: **[livepix.gg/donrovigo](https://livepix.gg/donrovigo)**
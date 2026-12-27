# 🤠 RDR2 Mod Studio

![Versão](https://img.shields.io/badge/vers%C3%A3o-v1.8.0-e11d48?style=for-the-badge)
![Plataforma](https://img.shields.io/badge/Windows-10%20%2F%2011-0ea5e9?style=for-the-badge)
![Idioma](https://img.shields.io/badge/idioma-Portugu%C3%AAs--BR-10b981?style=for-the-badge)

**Suíte completa, gratuita e em Português-BR para instalar mods, diagnosticar erros e otimizar o Red Dead Redemption 2 (Modo História) no PC.**

<br>

## 🧭 Visão Geral (6 Abas Limpas)

| Aba | O que faz |
| :--- | :--- |
| **🧭 Primeiros Passos** | Guia sequencial interativo que verifica seu PC e mostra o que já está pronto |
| **📦 Início & Jogo** | Auto-detecção do `RDR2.exe` (Steam/Epic/Rockstar) e saúde da base de mods |
| **🛡️ Blindagem (10s)** | Trava **opcional** no Firewall para casos persistentes de **Erro 17** |
| **📥 Mods & Downloads** | Ferramentas do GitHub, Nexus (opcional), Instalador Local, Perfis, Estilos e Dia/Noite |
| **🩺 Doutor & Erros** | Busca de Bugs & Soluções (Sadie, Tiroteio, `FFFFFFFF`, etc.) + Quarentena |
| **📊 PC & VRAM** | Scanner de hardware, Benchmark com **Card PNG** e calibrador de `system.xml` |

<br>

---

<br>

## ✨ Principais Recursos

### 🧭 Guia Interativo + Ajuda `(?)`

- Checklist automático com barra de progresso real.

- Botões **`?`** em todas as telas explicando **o que é**, **quando usar** e uma **dica rápida**.

<br>

### 📥 Mods & Downloads

- **Ferramentas Base do GitHub:** baixe e instale `dinput8.dll` e `ScriptHookRDR2DotNet` em 1 clique, **sem login e sem API Key**.

- **Integração Nexus Mods (Opcional):** mods *Em Alta*, changelogs, suporte automático a links `nxm://` e Personal API Key salva apenas localmente.

- **Instalador Local (`.zip`, `.rar`, `.7z`):** com **Modo Live Seguro** (bloqueia conteúdo +18 e pasta `stream` solta), **Perfis 1-Clique**, **Estilos de Gameplay** e **Calibrador Dia/Noite & Teclas**.

<br>

### 🩺 Doutor de Erros & Busca de Soluções

- **🔎 Buscar Bugs & Soluções:** pesquise e resolva em 1 clique:
  - *Bug da Missão da Sadie (Epílogo / Pronghorn)*
  - *Travamento no Tiroteio (Modo Tiroteio Liso)*
  - *Erro 17*, *Unknown Error `FFFFFFFF`*, *`ERR_GFX_STATE`*
  - *Tela Preta / `lml/stream`*, *Saint Denis / VRAM* e conflitos de LML/ASI

- **Quarentena Externa & Cofre de Saves:** isola mods problemáticos sincronizando o `mods.xml` e cria backup preventivo antes de mexer nas pastas.

<br>

### 📊 PC, Benchmark & VRAM

- Scanner de **CPU, GPU, VRAM e RAM**.

- Gravador de benchmark durante o jogo com relatório completo e geração de **Card PNG**.

- Calibrador rápido do `system.xml` por VRAM (**4 GB**, **6 GB**, **8 GB** ou **12 GB**).

<br>

### 🛡️ Blindagem de 10s (Opcional — apenas se der Erro 17)

- Vem **desativada por padrão**.

- Quando necessária, aguarda **10 segundos** após o carregamento dos scripts no Modo História e bloqueia apenas os executáveis do jogo (**OBS, Discord e navegador continuam 100% online**).

- Desativa automaticamente ao fechar o `RDR2.exe`.

<br>

---

<br>

## 🚀 Como Instalar

1. Baixe o **`RDR2_ModStudio_Setup_v1.8.0.exe`** na aba **[Releases](https://github.com/donrovigo/RDR2-Mod-Studio/releases/latest)**.

2. Execute o instalador *(caso o Windows SmartScreen apareça, clique em **Mais informações → Executar assim mesmo**)*.

3. Siga a aba **Primeiros Passos** dentro do programa.

> ⚠️ **Aviso importante:** Utilize mods **apenas no Modo História (offline)**. Nunca entre no Red Dead Online com arquivos de mod na pasta do jogo.

<br>

---

<br>

## 🛠️ Compilar do Código-Fonte

    Gerar_Instalador_Completo.bat

**Requisitos:** Python 3.10+ (`pyinstaller`, `customtkinter==5.2.2`, `pillow`, `pystray`) e Inno Setup 6.

<br>

---

<br>

## 💚 Apoiar o Projeto

Se o **RDR2 Mod Studio** ajudou na sua jogatina:

- ⭐ Deixe uma estrela aqui no repositório!

- 💚 Apoie via LivePix: **[livepix.gg/donrovigo](https://livepix.gg/donrovigo)**
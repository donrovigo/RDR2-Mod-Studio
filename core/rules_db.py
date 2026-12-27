GITHUB_REPO = "donrovigo/RDR2-Mod-Studio"
APP_NAME = "RDR2 Mod Studio"
APP_VERSION = "v1.8.0"

DONATE_CONFIG = {
    "livepix_url": "https://livepix.gg/donrovigo",
    "titular": "Don Rovigo Oficial",
    "support_page": "https://github.com/donrovigo/RDR2-Mod-Studio"
}

AFFILIATE_CONFIG = {
    "tag_amazon": "rdr2modstudioapp-20",
    "link_ram_32gb": "https://www.amazon.com.br/s?k=memoria+ram+32gb+ddr4&tag=rdr2modstudioapp-20",
    "link_gpu_12gb": "https://www.amazon.com.br/s?k=rtx+4060+ti+16gb&tag=rdr2modstudioapp-20",
    "link_ssd_nvme": "https://www.amazon.com.br/s?k=ssd+nvme+1tb&tag=rdr2modstudioapp-20"
}

CONFLICT_GROUPS = [
    {"name": "Clima e Iluminação", "items": ["-Fuck That's Beautiful-", "VESTIGIA", "Seasons", "VisualRedemption"], "msg": "Use apenas 1 mod principal de clima/iluminação no LML."},
    {"name": "Sangue e Desmembramento", "items": ["WhyEm's BloodLust", "WhyEm's BloodCrave", "WhyEm's BloodBath"], "msg": "Use apenas 1 preset de sangue (para 6 GB VRAM, prefira BloodCrave 1.2)."},
    {"name": "Memory Pool / GameConfig", "items": ["Kaptain's GameConfig", "StutterFix", "GameConfig"], "msg": "Evite misturar mais de um gameconfig.xml."},
    {"name": "Sobrecarga de IA em Tiroteio", "items": ["PedDamageOverhaul.asi", "EnemyHealing.asi", "RealisticNPCBehavior.asi"], "msg": "Os 3 juntos disputam a IA dos NPCs em combates."}
]

CATEGORIES = {
    "01 - Base e Ferramentas": ["Rampage", "TPU", "1907 Workers", "NPC Despawn", "Pool Booster", "Stutter", "ASI-Loader", "ScriptHook"],
    "02 - Graficos e Clima": ["Clear Dead Eye", "Dynamic Seasons", "MapRedesign", "Gun Metal", "Blood", "VESTIGIA", "Beautiful"],
    "03 - Combate e Armas": ["Bandit_Hideouts", "Bounties", "Duels", "Hitmarkers", "Gun Tricks", "Garand", "Ped Damage", "Dynamite", "Winchester", "RWS_"],
    "04 - Imersao e Mundo Vivo": ["AutoLooting", "Banks", "Bath Girls", "Buyable", "Company", "Dog", "Drag", "Fearless", "Hunting", "Scenarios", "Jobs", "Kick", "Longer Days", "Masked", "PlayerCleaner", "Realistic NPC", "Satchel", "Speed Limits", "Selling", "Shove", "Smoking", "Stable Cam", "Lantern", "Wash"],
    "05 - Roupas e Catalogo": ["Catalogue"]
}

GAMEPLAY_PRESETS = [
    {"id": "entusiasta", "nome": "Entusiasta Ultra Pro (12 GB+ VRAM)", "tagline": "Fidelidade gráfica máxima para PCs High-End", "impacto": "Alto consumo • 12 GB+ VRAM", "cor": "#A855F7",
     "mods": [("Terrain Textures Overhaul (4K)", "Solo, lama e estradas em 4K."), ("Terrain Parallax Unblurred (TPU)", "Profundidade 3D no terreno."), ("VESTIGIA 2.0 / Visual Redemption", "Clima volumetrico e ceu 4K."), ("WhyEm's BloodBath (1.6)", "Volume maximo de sangue."), ("Gun Metal Rework PBR", "Acabamento metalico realista.")]},
    {"id": "imersivo", "nome": "O Pistoleiro Autêntico", "tagline": "Imersão sem quebrar a campanha original", "impacto": "Baixo impacto", "cor": "#10B981",
     "mods": [("Smoking Complete", "Fumar livremente em qualquer ação."), ("Stash That Lantern", "Prender lanterna no cinto (R)."), ("Remove Satchel", "Ocultar bolsa tiracolo."), ("Immersive Scenarios", "Sentar e interagir como NPC."), ("Longer Days", "Dia longo e noite rápida."), ("Masked", "Máscara funcional contra a lei.")]},
    {"id": "combate", "nome": "Realismo Brutal & Sobrevivência", "tagline": "Física de tiros, duelos e emboscadas", "impacto": "Médio impacto de CPU", "cor": "#EF4444",
     "mods": [("Ped Damage Overhaul (PDO)", "Reações realistas aos tiros."), ("WhyEm's BloodCrave (1.2)", "Sangue realista equilibrado."), ("Immersive Duels", "Duelos de saque rapido."), ("Bandit Hideouts", "140+ esconderijos."), ("Gun Tricks", "Giros de revolver.")]},
    {"id": "streamer", "nome": "Streamer & 60 FPS Estável", "tagline": "Foco em estabilidade para OBS e 6 GB VRAM", "impacto": "Leve • Anti-travamento", "cor": "#3B82F6",
     "mods": [("Map Redesign (Dark)", "Mapa escuro e limpo."), ("Colorful Weapon Icons", "Ícones coloridos na roda."), ("Clear Dead-Eye", "Sem filtro amarelo forte."), ("Fearless Horses", "Cavalo não te derruba fácil."), ("Infinite Satchel Size", "Inventário ilimitado sem RDO.")]}
]

MOD_TIPS = {
    "Rampage.asi": ("Menu Trainer Completo", "F5", "Spawn, teleporte, clima e testes."),
    "longer_days.asi": ("Ciclo Dia/Noite", "Configurável", "Ajuste na aba Calibrador de Tempo."),
    "StashThatLantern2.8.asi": ("Lanterna no Cinto", "Recarregar (R)", "Prende a lanterna acesa no cinto."),
    "ImmersiveDuels.asi": ("Duelos Clássicos", "Antagonizar + RB/Q", "Desafia NPC armado para duelo."),
    "GunTricks.asi": ("Giros de Revolver", "2x Coldre", "Malabarismos antes de guardar."),
    "SmokingComplete.asi": ("Fumar Livremente", "Menu de Fumo", "Fumar andando, a cavalo ou em combate."),
    "PedDamageOverhaul.asi": ("Balística Realista", "Automático", "Reações físicas por área atingida."),
    "Clear Dead Eye.asi": ("Dead-Eye Limpo", "Olhos da Morte", "Tira o filtro amarelo apos 1s."),
    "FearlessHorses.asi": ("Cavalo Corajoso", "Automático", "Não entra em pânico facilmente."),
    "RemoveSpeedLimits.asi": ("Sem Limite de Velocidade", "Automático", "Permite correr em cidades e acampamentos."),
    "Masked.asi": ("Máscara Eficiente", "Automático", "Evita reconhecimento instantâneo.")
}

LIVE_UNSAFE_PREFIXES = ("CompanyForTheNight",)
BASE_SKIP_EXTRACT = {"ScriptHookRDR2.dll", "dinput8.dll", "version.dll", "vfs.dll", "EasyHook.dll", "EasyHook64.dll", "EasyLoad64.dll"}

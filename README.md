# Radatz Academy BR · Website

Site estático em português da **Radatz Academy BR** (OpenDSS, Python, BDGD e sistemas de potência), construído com o **Radatz Academy Design System v1.0 (Obsidian / Steel / Crimson)** sem dependências de CDN em produção e pronto para **Cloudflare Workers Static Assets**.

## Início Rápido

Nenhuma etapa de build ou instalação de Node.js é necessária. Python 3 é utilizado apenas para prévia local e validação de integridade.

### Prévia local (espelha o roteamento estático da Cloudflare)

```bash
python scripts/serve.py
```

Abra `http://127.0.0.1:8000/` no navegador. O servidor aplica `public/_redirects`, `public/_headers`, URLs limpas com barra final e `public/404.html`.

### Validar links, assets e configuração Cloudflare

```bash
python scripts/check_site.py
```

A mesma validação roda automaticamente no GitHub Actions (`.github/workflows/ci.yml`) em cada push e pull request.

## Estrutura do Repositório

```text
.
├── .github/workflows/ci.yml   # Validação automatizada de links, assets e config Cloudflare
├── docs/
│   ├── deployment.md          # Guia de deploy Cloudflare e checklist de pré-lançamento
│   └── design-system/         # Vitrine interativa do Design System (referência, não publicada)
├── public/                    # Raiz estática publicada pela Cloudflare (wrangler.jsonc)
│   ├── _headers               # Cabeçalhos de segurança, noindex de prévia e cache
│   ├── _redirects             # Redirecionamentos 301 de borda
│   ├── 404.html               # Página 404 personalizada em português
│   ├── favicon.svg            # Monograma SVG RA (preto e vermelho)
│   ├── robots.txt             # Regra de indexação (atualmente prévia privada)
│   ├── index.html             # Landing page principal da Radatz Academy BR
│   └── assets/
│       ├── css/               # Folha de estilo unificada zero-CDN
│       ├── fonts/             # Fontes variáveis locais (Inter e JetBrains Mono)
│       ├── images/            # Imagens locais (retrato do professor Paulo Radatz)
│       └── js/                # Script leve de animações, flashlight glow e FAQ
├── scripts/
│   ├── check_site.py          # Validador de integridade zero-dependências
│   └── serve.py               # Servidor local compatível com Cloudflare
└── wrangler.jsonc             # Configuração Cloudflare Workers Static Assets
```

## Deploy na Cloudflare

`wrangler.jsonc` configura a Cloudflare automaticamente para servir `public/` como site estático zero-build (`assets.directory: "./public"`, `html_handling: "auto-trailing-slash"`, `not_found_handling: "404-page"`).

Conecte este repositório em **Cloudflare Dashboard → Workers & Pages → + Create application → Import a repository** e clique em **Deploy**.

Consulte [docs/deployment.md](docs/deployment.md) para domínio personalizado, Wrangler CLI e checklist completo de lançamento público.

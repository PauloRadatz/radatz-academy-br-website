# Deploy na Cloudflare (Workers Static Assets)

Este repositório é um site estático **zero-build** configurado para **Cloudflare Workers Static Assets** via `wrangler.jsonc`, servindo todos os arquivos a partir de `public/`.

## 1. Conectar o GitHub no Dashboard da Cloudflare

1. Acesse [dash.cloudflare.com](https://dash.cloudflare.com/) → **Workers & Pages** → **+ Create application** → **Import a repository**.
2. Selecione `PauloRadatz/radatz-academy-br-website`.
3. A Cloudflare lerá `wrangler.jsonc` automaticamente (`name: "radatz-academy-br-website"`, `assets.directory: "./public"`):
   - Deixe **Build command** vazio (não há etapa de build).
   - Mantenha **Path** como `/`.
4. Clique em **Deploy**.

A Cloudflare fará automaticamente:
- Deploy contínuo da branch `main` em `https://radatz-academy-br-website.<seu-subdominio>.workers.dev` e URLs de prévia para branches e pull requests.
- Entrega gratuita de arquivos estáticos sem limite de requisições.
- Aplicação dos cabeçalhos HTTP de segurança e cache definidos em `public/_headers`.
- Execução dos redirecionamentos `301` definidos em `public/_redirects`.
- Entrega de `public/404.html` com status HTTP `404` para rotas inexistentes (`not_found_handling: "404-page"`).

*(Também compatível com **Cloudflare Pages** clássico: deixe Build command vazio e defina Build output directory como `public`.)*

## 2. Opcional: Prévia e Deploy via CLI com Wrangler

```bash
npx wrangler dev
npx wrangler deploy
```

## 3. Domínio Personalizado e Redirecionamento Canônico

Quando o domínio próprio estiver pronto:
1. Adicione o domínio raiz e o subdomínio `www.` em **Settings → Domains & Routes → + Add → Custom domain**.
2. Crie um **Single Redirect** na Cloudflare redirecionando `www.<seu-dominio>/*` → `https://<seu-dominio>/$1` (`301`).

## 4. Checklist de Pré-Lançamento (Prévia Privada → Público)

O repositório inicia em **modo prévia privada / staging** para evitar indexação acidental no subdomínio temporário `.workers.dev`. Antes de publicar oficialmente no domínio final:

- [x] **Liberar indexação nos buscadores:**
  - Alterar `public/robots.txt` de `Disallow: /` para `Allow: /`.
  - Remover `X-Robots-Tag: noindex, nofollow` de `public/_headers`.
  - Remover `<meta name="robots" content="noindex,nofollow">` de `public/index.html` e das páginas de curso (manter em `public/404.html`).
  - Adicionar tags Open Graph e Twitter Card em todas as páginas públicas.
- [x] **Domínio oficial (`https://radatzacademy.com.br`) + SEO completo:**
  - `public/sitemap.xml` com as 20 URLs canônicas públicas.
  - `public/robots.txt` apontando para `https://radatzacademy.com.br/sitemap.xml`.
  - Tags `canonical`, `og:url`, `og:image` e `twitter:image` absolutas em todas as páginas públicas.
- [ ] **Atualizar links cruzados em `pauloradatz-website`:**
  - Substituir a URL temporária da Radatz Academy BR pela URL final em `pauloradatz-website` (`public/_redirects`, `public/index.html`, `public/pt/index.html`, `public/pt/recursos/index.html`, `public/cursos-proprios/index.html`).
- [ ] **Revisar links de checkout Hotmart:**
  - Testar os botões **Quero à vista** (`R$ 997`), **Quero parcelado** (`12x R$ 119`) e **MATRICULE-SE AGORA**.
- [ ] **Executar validação final:**
  - Rodar `python scripts/check_site.py` e confirmar zero erros.


## 5. Recuperar um deploy quando a integração Git estiver desconectada

No Worker existente, abra **Settings → Builds → Manage**. No GitHub, confirme que o app **Cloudflare Workers and Pages** tem acesso a `radatz-academy-br-website`, mantendo a opção **Only select repositories** e preservando os demais repositórios já autorizados. Após um novo deploy de `main`, confira a versão ativa em **Deployments** e teste [o sitemap público](https://radatzacademy.com.br/sitemap.xml). Não é necessário alterar o DNS.

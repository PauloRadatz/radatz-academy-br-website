# Radatz Academy BR — Design System v1.0 (Obsidian / Steel / Crimson)

Referência visual interativa do sistema de design da **Radatz Academy BR**, inspirado na arquitetura editorial de `design_system9.html` (Digital Architect + animações Gemini/Onyx) e adaptado para uma paleta de **preto obsidian, cinza arquitetural e vermelho crimson**.

> **Nota:** Esta pasta (`docs/design-system/`) serve apenas como documentação visual e laboratório de componentes — **não é enviada ao deploy público da Cloudflare**. O site em produção dentro de `public/` utiliza a folha de estilo única zero-CDN em `public/assets/css/academy-design-system.css`, o script leve em `public/assets/js/academy-design-system.js` e as fontes variáveis locais em `public/assets/fonts/`.

## Arquivos

- `design_system.html` — Vitrine interativa completa: Hero demonstrativa com lettering transparente e stack 3D, escala tipográfica completa (`h1`–`h6` + corpo/labels), sistema de cores (Hex/RGB/HSL, opacidade, gradientes, semântica e contraste WCAG), componentes interativos (buttons, inputs, cards, navbars, sections, modal, badges, tooltips, accordion), iconografia e laboratório de animações.
- `tailwind-config.js` — Configuração Tailwind CDN com as escalas `obsidian`, `steel` e `crimson`.
- `academy-design-system.css` — Tokens CSS, lettering transparente, grids arquiteturais, beam buttons, flashlight cards, modal, tooltips e fallback de `prefers-reduced-motion`.
- `academy-design-system.js` — `IntersectionObserver` de surgimento, rastreamento de cursor para cards flashlight, modal acessível, acordeão e cópia de tokens de cor.

## Tokens Principais

| Papel | Token | Hex |
| --- | --- | --- |
| Dark Base (Obsidian) | `--ra-black-950` | `#0A0A0B` |
| Dark Surface (Carbon) | `--ra-black-900` | `#141416` |
| Light Architectural Base | `--ra-base` | `#F1F1F2` |
| Light Surface | `--ra-surface` | `#FFFFFF` |
| Hairline Border Light | `--ra-border-light` | `#D4D4D8` |
| Ink Primary | `--ra-ink` | `#111113` |
| Accent Primary (Crimson) | `--ra-red-600` | `#DC2626` |
| Accent Deep (Hover / AA Text) | `--ra-red-700` | `#B91C1C` |
| Accent Bright (On Dark) | `--ra-red-500` | `#EF4444` |

## Como Visualizar

Abra `docs/design-system/design_system.html` diretamente no navegador para explorar tokens, componentes e animações.

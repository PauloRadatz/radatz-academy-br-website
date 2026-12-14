---
name: generate-course-pages
description: >-
  Generate and maintain independent PT-BR course detail pages under public/cursos/<slug>/
  for the Radatz Academy BR website from the master CSV (lista_cursos_atualizada.csv),
  per-course combined Markdown files (*_combined.md), and course cover PNGs in Capas/,
  following the Obsidian / Steel / Crimson Design System and linking each course inside
  public/index.html #trilhas. Use whenever the user asks to create, regenerate, audit,
  or update one or all Radatz Academy BR course pages.
---

# Generate Radatz Academy BR Course Pages

Creates standalone, zero-CDN Cloudflare-ready course pages in `public/cursos/<slug>/index.html` using the verified 3-block architecture modeled on `public/cursos/fundamentos-opendss/index.html` and the **Obsidian / Steel / Crimson** stylesheet (`public/assets/css/academy-design-system.css`).

## Source Inputs

Default paths are configured in [references/course-mapping.json](./references/course-mapping.json):

1. **Master CSV:** `G:\My Drive\RadatzAcademyBR\02-marketing\01-Franco_Paulo\knowledge_base\lista_cursos_atualizada.csv`
   - Columns used: `Curso`, `course_id`, `Duracao (minutos)`, `Num. Aulas`, `descricao_curta`, `descricao`, `objetivos`.
   - Encoded in Windows-1252 (`cp1252`); the generator repairs known Greek symbol loss (`1? e 3?` → `1φ e 3φ`, `modelo ?` → `modelo π`, `?/Y` → `Δ/Y`).
2. **Per-course Markdown:** `G:\My Drive\RadatzAcademyBR\02-marketing\01-Franco_Paulo\knowledge_base\<course_id>_combined.md`
   - Supplies the structured module list (`module_id`, `module_title`) and lesson list (`lesson_id`, `lesson_title`, `duration`).
   - Used as fallback for total lesson count and duration when CSV cells are empty.
3. **Course Covers:** `G:\My Drive\RadatzAcademyBR\Capas\<cover>.png`
   - Copied into `public/assets/images/course-<slug>.png` (existing local covers are preserved unless `--overwrite-covers` is passed).

## Page Architecture (3 Blocks · Full Design System v1.0 Parity)

Every generated course page mirrors `docs/design-system/design_system.html` using zero-CDN local assets (`Space Grotesk`, `Inter`, `JetBrains Mono`, `.noise-overlay`, `.arch-guides`) across 3 focused content sections (plus sticky header, marquee ribbon, compact subscription CTA, and footer):

1. **Hero (Obsidian Dark):** Animated grid + crimson aura + giant `.hero-watermark` transparent outline text, breadcrumb, trail badge, masked-reveal `Space Grotesk` `<h1>` (`data-hero-reveal`), `descricao_curta`, clean single-value metric chips (`34 aulas`, `2h 48min`, `8 módulos` — no secondary subtitles underneath), crimson `.btn-primary` + spinning conic `.beam-ring` CTA, **3D kinetic card stack** (`.course-cover-stack`) framing the official cover, and a bottom `.course-marquee` ribbon.
2. **Descrição do curso + Objetivos (Light Architectural Grid):** Split section header with `.text-outline` transparent lettering accent, full `descricao` card with `.glow-card`, and numbered `objetivos` cards from the CSV.
3. **Estrutura do curso (Obsidian Dark Grid):** Expandable `.module-card.glow-card` accordions (`M01`–`Mnn`, first module open by default, plus *Expandir todos* button) listing module titles, lesson counts, durations, and clean lesson titles.

## Workflow

### Step 1 — Audit source readiness

Always run the audit first to detect missing covers, missing `*_combined.md`, missing CSV fields, or corrupted/mismatched `course_id` files:

```powershell
py .agents/skills/generate-course-pages/scripts/build_course_page.py --audit
```

- If a `*_combined.md` reports `md_course_id_mismatch(...)`, **stop and inform the user** — never publish another course's syllabus.
- If a course is missing a cover or `.md`, ask the user whether to skip it for now or pass `--allow-incomplete` (which renders a clean typographic fallback card or omits the empty section).

### Step 2 — Generate page(s) and link in Home `#trilhas`

- **Single course:**
  ```powershell
  py .agents/skills/generate-course-pages/scripts/build_course_page.py --course <course_id> --link-home
  ```
- **All ready courses in batch:**
  ```powershell
  py .agents/skills/generate-course-pages/scripts/build_course_page.py --all-ready --link-home
  ```
- Preview first without writing files by appending `--dry-run`.
- If adding a brand-new course not yet listed, add its entry to [references/course-mapping.json](./references/course-mapping.json) first.

### Step 3 — Polish Brazilian Portuguese diacritics & copy

Because YAML frontmatter inside `*_combined.md` often strips Portuguese accents (e.g., `Introducao ao Curso`, `Simulacoes Estaticas`, `Tensao`, `Potencia`, `Programacao`), inspect each newly generated `public/cursos/<slug>/index.html` and:

1. Restore accurate PT-BR diacritics on every module title and lesson title (`Introdução`, `Simulações`, `Tensão`, `Potência`, `Equações`, `Programação`, `Elétricos`, `Trifásicos`, `Módulo`, etc.).
2. Verify no stray `?` character remains from `cp1252` decoding in titles, descriptions, or objectives.
3. Verify the Home page (`public/index.html`) kept the exact original course title inside `<li><a class="trail-course-link" href="/cursos/<slug>/">...</a></li>` with no extra metadata text added.

### Step 4 — Validate integrity and preview locally

Run the repository integrity checker and confirm zero errors:

```powershell
py scripts/check_site.py
```

Preview locally with Cloudflare-compatible routing (and cache disabled):

```powershell
py scripts/serve.py
```

Check `http://127.0.0.1:8000/#trilhas` and each new `http://127.0.0.1:8000/cursos/<slug>/` route.

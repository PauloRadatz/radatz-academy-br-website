#!/usr/bin/env python3
"""Generate independent course pages for Radatz Academy BR.

Reads:
  1. Master CSV (lista_cursos_atualizada.csv)
  2. Per-course combined Markdown (<course_id>_combined.md)
  3. Cover PNGs from Capas/
  4. references/course-mapping.json

Generates:
  - public/cursos/<slug>/index.html (Obsidian / Steel / Crimson 3-block course layout)
  - public/assets/images/course-<slug>.png
  - Optionally links the course inside #trilhas in public/index.html (--link-home)

Usage:
  py .agents/skills/generate-course-pages/scripts/build_course_page.py --audit
  py .agents/skills/generate-course-pages/scripts/build_course_page.py --course simulacao_fluxo_potencia_estatico --link-home
  py .agents/skills/generate-course-pages/scripts/build_course_page.py --all-ready --link-home
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import pathlib
import re
import shutil
import sys
from dataclasses import dataclass, field

SKILL_DIR = pathlib.Path(__file__).resolve().parent.parent
REPO_ROOT = SKILL_DIR.parent.parent.parent
PUBLIC_DIR = REPO_ROOT / "public"
MAPPING_PATH = SKILL_DIR / "references" / "course-mapping.json"

# Known Windows-1252 symbol loss repairs in CSV text
CP1252_SYMBOL_FIXES: list[tuple[str, str]] = [
    ("(1? e 3?)", "(1φ e 3φ)"),
    ("modelo ? do elemento Line", "modelo π do elemento Line"),
    ("(Y/Y e ?/Y)", "(Y/Y e Δ/Y)"),
    ("(?/Y 1 e ?/Y 11)", "(Δ/Y 1 e Δ/Y 11)"),
    ("Fotovoltáicos", "Fotovoltaicos"),
]


@dataclass
class Lesson:
    lesson_id: str
    title: str
    order: int
    duration_hms: str
    duration_seconds: int

    @property
    def display_num(self) -> str:
        return self.lesson_id.replace("_", ".")

    @property
    def display_duration(self) -> str:
        parts = self.duration_hms.split(":")
        if len(parts) == 3 and parts[0] == "00":
            return f"{parts[1]}:{parts[2]}"
        return self.duration_hms


@dataclass
class Module:
    module_id: str
    title: str
    lessons: list[Lesson] = field(default_factory=list)

    @property
    def number(self) -> int:
        m = re.search(r"\d+", self.module_id)
        return int(m.group(0)) if m else 0

    @property
    def total_minutes(self) -> int:
        total_sec = sum(ls.duration_seconds for ls in self.lessons)
        return max(1, round(total_sec / 60)) if total_sec > 0 else 0


def decode_csv_text(path: pathlib.Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def clean_csv_value(val: str | None) -> str:
    if not val:
        return ""
    s = val.strip()
    while len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        s = s[1:-1].strip()
    for bad, good in CP1252_SYMBOL_FIXES:
        s = s.replace(bad, good)
    return s


def load_csv_courses(csv_path: pathlib.Path) -> dict[str, dict[str, str]]:
    text = decode_csv_text(csv_path)
    out: dict[str, dict[str, str]] = {}
    for row in csv.DictReader(text.splitlines()):
        cid = (row.get("course_id") or "").strip()
        if cid:
            out[cid] = {k: clean_csv_value(v) for k, v in row.items() if k is not None}
    return out


def parse_hms_seconds(hms: str) -> int:
    m = re.match(r"^(\d+):(\d+):(\d+)$", hms.strip())
    if not m:
        return 0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))


def parse_combined_md(md_path: pathlib.Path) -> tuple[str | None, list[Module]]:
    text = md_path.read_text(encoding="utf-8", errors="replace")
    header_cid_m = re.search(r"\*\*Curso:\*\*\s*`([^`]+)`", text)
    header_cid = header_cid_m.group(1).strip() if header_cid_m else None

    # Parse YAML frontmatter blocks emitted per lesson (only key: value lines, never crossing horizontal rules)
    block_pattern = re.compile(
        r"^---\s*\r?\n((?:[a-z_]+:[^\n]*\r?\n)+)---\s*$",
        flags=re.MULTILINE,
    )
    modules_map: dict[str, Module] = {}
    modules_order: list[str] = []

    for block_match in block_pattern.finditer(text):
        block = block_match.group(1)
        if "lesson_id:" not in block or "module_id:" not in block:
            continue

        def grab(key: str) -> str:
            m = re.search(rf'^{key}:\s*"?(.*?)"?\s*$', block, flags=re.MULTILINE)
            return m.group(1).strip() if m else ""

        mid = grab("module_id")
        mtitle = grab("module_title")
        lid = grab("lesson_id")
        ltitle = grab("lesson_title")
        lorder_raw = grab("lesson_order")
        dur_hms = grab("duration") or "00:00:00"
        if not mid or not lid:
            continue

        if mid not in modules_map:
            modules_map[mid] = Module(module_id=mid, title=mtitle)
            modules_order.append(mid)

        modules_map[mid].lessons.append(
            Lesson(
                lesson_id=lid,
                title=ltitle,
                order=int(lorder_raw) if lorder_raw.isdigit() else 0,
                duration_hms=dur_hms,
                duration_seconds=parse_hms_seconds(dur_hms),
            )
        )

    modules = [modules_map[k] for k in modules_order]
    for mod in modules:
        mod.lessons.sort(key=lambda ls: ls.order)
    return header_cid, modules


def format_duration_pt(total_minutes: int) -> str:
    if total_minutes <= 0:
        return "Em breve"
    hours, mins = divmod(total_minutes, 60)
    if hours == 0:
        return f"{mins} min"
    if mins == 0:
        return f"{hours}h"
    return f"{hours}h {mins:02d}min"


def split_description_paragraphs(description: str) -> list[str]:
    """Split a long single-block course description into clean readable paragraphs."""
    if "\n\n" in description:
        return [p.strip() for p in description.split("\n\n") if p.strip()]
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", description) if s.strip()]
    if len(sentences) <= 2:
        return [description]
    # Group into 2-sentence paragraphs for crisp editorial readability
    paragraphs: list[str] = []
    i = 0
    while i < len(sentences):
        remaining = len(sentences) - i
        take = 2 if remaining != 3 else 2
        if remaining == 1 and paragraphs:
            paragraphs[-1] = f"{paragraphs[-1]} {sentences[i]}"
            break
        paragraphs.append(" ".join(sentences[i : i + take]))
        i += take
    return paragraphs


def parse_objectives(raw_obj: str) -> list[str]:
    if not raw_obj:
        return []
    items = [item.strip().rstrip(".") for item in raw_obj.split(";") if item.strip()]
    return items


def render_course_html(
    *,
    entry: dict,
    csv_row: dict[str, str],
    modules: list[Module],
    cover_web_path: str | None,
    asset_version: str,
) -> str:
    title = csv_row.get("Curso") or entry["home_title"]
    short_desc = csv_row.get("descricao_curta") or ""
    full_desc = csv_row.get("descricao") or ""
    objectives = parse_objectives(csv_row.get("objetivos") or "")

    # Lesson & duration totals: prefer CSV if present, otherwise derive from MD
    md_lessons = sum(len(m.lessons) for m in modules)
    md_minutes = round(sum(ls.duration_seconds for m in modules for ls in m.lessons) / 60) if modules else 0
    num_lessons = int(csv_row["Num. Aulas"]) if csv_row.get("Num. Aulas", "").isdigit() else md_lessons
    total_minutes = int(csv_row["Duracao (minutos)"]) if csv_row.get("Duracao (minutos)", "").isdigit() else md_minutes
    num_modules = len(modules)

    duration_label = format_duration_pt(total_minutes)
    lessons_label = f"{num_lessons} aulas" if num_lessons else "Em atualização"
    modules_label = f"{num_modules} módulos" if num_modules != 1 else "1 módulo"

    if not short_desc and full_desc:
        first_sentence = re.split(r"(?<=[.!?])\s+", full_desc)[0].strip()
        short_desc = first_sentence

    meta_desc = (
        f"{title} na Radatz Academy BR: {lessons_label}, {duration_label} "
        f"e {modules_label}. {short_desc}"
        if num_modules
        else f"{title} na Radatz Academy BR: {lessons_label} e {duration_label}. {short_desc}"
    )

    e = html.escape
    area_word = (entry.get("outline_label") or csv_row.get("Area") or entry["trail_badge"].split("·")[0]).strip()
    watermark_word = area_word.upper()

    # 1. Cover 3D Kinetic Card Stack (or clean fallback card if cover missing)
    if cover_web_path:
        cover_html = f"""          <div>
            <div class="course-cover-stack">
              <div class="course-cover-layer course-cover-layer-crimson" aria-hidden="true"></div>
              <div class="course-cover-layer course-cover-layer-steel" aria-hidden="true"></div>
              <figure class="course-cover-frame glow-card">
                <img src="{e(cover_web_path)}" alt="Capa do curso {e(title)} — Radatz Academy BR" width="1024" height="1024">
              </figure>
            </div>
          </div>"""
    else:
        cover_html = f"""          <div>
            <div class="course-cover-stack">
              <div class="course-cover-layer course-cover-layer-crimson" aria-hidden="true"></div>
              <div class="course-cover-layer course-cover-layer-steel" aria-hidden="true"></div>
              <figure class="course-cover-frame glow-card" style="padding:2rem;text-align:center;">
                <div style="padding:2.5rem 1.25rem;border:1px solid rgba(255,255,255,0.1);border-radius:10px;background:#0a0a0b;">
                  <span class="label">{e(entry['trail_badge'])}</span>
                  <p style="font-size:1.35rem;font-weight:700;color:#fff;margin-top:0.5rem;">{e(title)}</p>
                </div>
              </figure>
            </div>
          </div>"""

    # 2. Metrics block (single clean primary value per card, no secondary subtitles)
    metric_cards = [
        f"""              <div class="course-metric glow-card">
                <strong>{e(lessons_label)}</strong>
              </div>""",
        f"""              <div class="course-metric glow-card">
                <strong>{e(duration_label)}</strong>
              </div>""",
    ]
    if num_modules:
        metric_cards.append(
            f"""              <div class="course-metric glow-card">
                <strong>{e(modules_label)}</strong>
              </div>"""
        )

    # 3. Description paragraphs
    desc_paragraphs = split_description_paragraphs(full_desc)
    desc_html = "\n".join(f"          <p>{e(p)}</p>" for p in desc_paragraphs)

    # 4. Objectives block (optional if CSV lacks objectives)
    objectives_html = ""
    if objectives:
        obj_cards = []
        for idx, obj in enumerate(objectives, start=1):
            extra_cls = " objective-card-full" if (idx == len(objectives) and len(objectives) % 2 == 1) else ""
            obj_cards.append(
                f"""            <div class="objective-card{extra_cls} glow-card">
              <span class="objective-num">{idx:02d}</span>
              <p>{e(obj)}</p>
            </div>"""
            )
        objectives_html = f"""
        <div id="objetivos" class="course-objectives-block">
          <div class="label">Objetivos</div>
          <h3>O que você vai <span class="accent">aprender</span></h3>
          <div class="objectives-grid">
{chr(10).join(obj_cards)}
          </div>
        </div>"""

    # 5. Modules & lessons structure block
    modules_section_html = ""
    if modules:
        mod_blocks = []
        for idx, mod in enumerate(modules, start=1):
            is_open = idx == 1
            open_cls = " is-open" if is_open else ""
            aria_exp = "true" if is_open else "false"
            lesson_count = len(mod.lessons)
            lesson_word = "aula" if lesson_count == 1 else "aulas"
            mod_sub = f"{lesson_count} {lesson_word} · {mod.total_minutes} min" if mod.total_minutes else f"{lesson_count} {lesson_word}"

            lesson_rows = []
            for ls in mod.lessons:
                lesson_rows.append(
                    f"""                <li class="lesson-row">
                  <span class="lesson-num">{e(ls.display_num)}</span>
                  <div class="lesson-info"><strong>{e(ls.title)}</strong></div>
                  <span class="lesson-duration">{e(ls.display_duration)}</span>
                </li>"""
                )

            mod_prefix = "Módulo Opcional" if mod.module_id.upper() == "MOP" else f"Módulo {mod.number or idx}"
            mod_blocks.append(
                f"""          <article class="module-card glow-card{open_cls}">
            <button type="button" class="module-trigger" aria-expanded="{aria_exp}" aria-controls="mod-{idx}">
              <span class="module-trigger-left">
                <span class="module-code">{e(mod.module_id)}</span>
                <span class="module-heading">
                  <strong>{mod_prefix} — {e(mod.title)}</strong>
                  <small>{e(mod_sub)}</small>
                </span>
              </span>
              <span class="module-chevron" aria-hidden="true">+</span>
            </button>
            <div id="mod-{idx}" class="module-body">
              <ol class="lesson-list">
{chr(10).join(lesson_rows)}
              </ol>
            </div>
          </article>"""
            )

        modules_section_html = f"""
    <!-- 3. ESTRUTURA DO CURSO ({num_modules} MÓDULOS) -->
    <section id="estrutura" class="sec-dark on-dark ra-reveal">
      <div class="dark-grid-layer" aria-hidden="true"></div>
      <div class="container">
        <div class="curriculum-header">
          <div>
            <div class="label">Estrutura do curso</div>
            <h2 class="sec-title">Módulos e <span class="accent">aulas</span></h2>
            <p class="sec-sub">O curso está organizado em {e(modules_label)} sequenciais, totalizando {e(lessons_label)} e {e(duration_label)} de conteúdo.</p>
          </div>
          <div class="curriculum-controls">
            <span class="curriculum-summary-pill">{e(modules_label)} · {e(lessons_label)} · {e(duration_label)}</span>
            <button type="button" class="curriculum-toggle-all" data-toggle-modules aria-expanded="false">Expandir todos</button>
          </div>
        </div>

        <div class="module-list">
{chr(10).join(mod_blocks)}
        </div>
      </div>
    </section>"""

    nav_obj_link = '\n        <a href="#objetivos">Objetivos</a>' if objectives else ""
    nav_mod_link = '\n        <a href="#estrutura">Estrutura do curso</a>' if modules else ""
    mob_obj_link = '\n      <a href="#objetivos">Objetivos</a>' if objectives else ""
    mob_mod_link = '\n      <a href="#estrutura">Estrutura do curso</a>' if modules else ""
    hero_sec_cta = (
        '\n              <a href="#estrutura" class="beam-ring">\n'
        '                <span class="beam-ring-spinner" aria-hidden="true"></span>\n'
        '                <span class="beam-ring-inner">Ver estrutura do curso</span>\n'
        '              </a>'
        if modules
        else ""
    )

    marquee_items_parts = [f'<span class="marquee-item"><strong>{e(title)}</strong></span>']
    if num_modules:
        marquee_items_parts.append(f'<span class="marquee-item">{e(modules_label)}</span>')
    marquee_items_parts.append(f'<span class="marquee-item"><strong>{e(lessons_label)}</strong></span>')
    marquee_items_parts.append(f'<span class="marquee-item">{e(duration_label)}</span>')
    marquee_items_parts.append(f'<span class="marquee-item">{e(entry["trail_badge"])}</span>')
    marquee_items_parts.append('<span class="marquee-item"><strong>Radatz Academy BR</strong></span>')
    marquee_track = "\n          ".join(
        f'{item}\n          <span class="marquee-dot"></span>' for item in marquee_items_parts
    )

    site_url = "https://radatzacademy.com.br"
    canonical_url = f"{site_url}/cursos/{entry['slug']}/"
    og_image_path = cover_web_path or "/assets/images/paulo-radatz-professor.jpg"
    og_image_url = f"{site_url}{og_image_path}"
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="description" content="{e(meta_desc)}">
  <link rel="canonical" href="{e(canonical_url)}">
  <meta property="og:type" content="website">
  <meta property="og:locale" content="pt_BR">
  <meta property="og:site_name" content="Radatz Academy BR">
  <meta property="og:url" content="{e(canonical_url)}">
  <meta property="og:title" content="{e(title)} — Radatz Academy BR">
  <meta property="og:description" content="{e(meta_desc)}">
  <meta property="og:image" content="{e(og_image_url)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{e(title)} — Radatz Academy BR">
  <meta name="twitter:description" content="{e(meta_desc)}">
  <meta name="twitter:image" content="{e(og_image_url)}">
  <title>{e(title)} — Radatz Academy BR</title>
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="/assets/css/academy-design-system.css?v={e(asset_version)}">
</head>
<body id="topo">
  <a class="skip-link" href="#conteudo">Ir para o conteúdo principal</a>
  <div class="noise-overlay" aria-hidden="true"></div>
  <div class="arch-guides" aria-hidden="true"></div>

  <!-- STICKY HEADER -->
  <header class="site-header">
    <div class="header-inner">
      <a class="brand" href="/" aria-label="Radatz Academy BR — Página inicial">
        <span class="brand-mark" aria-hidden="true">R<em>A</em></span>
        <span>Radatz Academy BR</span>
      </a>

      <nav class="site-nav" aria-label="Navegação do curso">
        <a href="/#trilhas">← Todas as trilhas</a>
        <a href="#descricao">Descrição</a>{nav_obj_link}{nav_mod_link}
      </nav>

      <div class="header-actions">
        <a class="header-cta" href="/#preco">Matricule-se</a>
        <button class="nav-toggle" type="button" aria-label="Abrir menu de navegação" aria-expanded="false" aria-controls="mobile-menu">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">
            <line x1="4" y1="7" x2="20" y2="7"></line>
            <line x1="4" y1="12" x2="20" y2="12"></line>
            <line x1="4" y1="17" x2="20" y2="17"></line>
          </svg>
        </button>
      </div>
    </div>

    <div id="mobile-menu" class="mobile-menu" role="navigation" aria-label="Menu móvel">
      <a href="/#trilhas">← Todas as trilhas</a>
      <a href="#descricao">Descrição</a>{mob_obj_link}{mob_mod_link}
      <a href="/#preco">Matricule-se</a>
    </div>
  </header>

  <main id="conteudo" tabindex="-1">

    <!-- 1. HERO: DESCRIÇÃO CURTA + MÉTRICAS + PILHA 3D DA CAPA -->
    <section class="course-hero on-dark">
      <div class="hero-grid" aria-hidden="true"></div>
      <div class="hero-glow" aria-hidden="true"></div>
      <div class="hero-watermark" aria-hidden="true">{e(watermark_word)}</div>
      <div class="container">
        <nav class="course-breadcrumb" aria-label="Caminho do curso">
          <a href="/">Início</a>
          <span class="sep" aria-hidden="true">/</span>
          <a href="/#trilhas">{e(entry['trail_breadcrumb'])}</a>
          <span class="sep" aria-hidden="true">/</span>
          <span aria-current="page">{e(title)}</span>
        </nav>

        <div class="course-hero-grid">
          <div>
            <div class="course-hero-badges">
              <div class="label">{e(entry['trail_badge'])}</div>
            </div>

            <h1 data-hero-reveal>
              <span class="text-reveal-wrapper"><span class="text-reveal-content">{e(title)}</span></span>
            </h1>
            <p class="course-hero-lead">{e(short_desc)}</p>

            <div class="course-metrics">
{chr(10).join(metric_cards)}
            </div>

            <div class="course-hero-actions">
              <a href="/#preco" class="btn-primary">MATRICULE-SE AGORA</a>{hero_sec_cta}
            </div>
          </div>

{cover_html}
        </div>
      </div>
    </section>

    <!-- MARQUEE RIBBON (Design System v1.0) -->
    <div class="course-marquee" aria-hidden="true">
      <div class="marquee-container">
        <div class="marquee-content">
          {marquee_track}
        </div>
        <div class="marquee-content">
          {marquee_track}
        </div>
      </div>
    </div>

    <!-- 2. DESCRIÇÃO DO CURSO + OBJETIVOS (DO CSV) -->
    <section id="descricao" class="sec-light course-sec-grid on-light ra-reveal">
      <div class="container">
        <div class="course-sec-head">
          <div>
            <div class="label">Sobre o curso</div>
            <h2 class="sec-title" style="margin-bottom:0;">Descrição <span class="accent">do curso</span></h2>
          </div>
          <span class="course-sec-outline text-outline" aria-hidden="true">{e(area_word)}</span>
        </div>

        <div class="course-overview-card glow-card">
{desc_html}
        </div>{objectives_html}
      </div>
    </section>
{modules_section_html}

    <!-- CTA COMPACTO -->
    <section class="sec-dark on-dark course-cta-strip ra-reveal">
      <div class="dark-grid-layer" aria-hidden="true"></div>
      <div class="cta-final-glow" aria-hidden="true"></div>
      <div class="hero-watermark" aria-hidden="true">RADATZ ACADEMY</div>
      <div class="container">
        <div class="label">Assinatura anual</div>
        <h2 class="sec-title">Acesse este e todos os <span class="accent">22 cursos</span></h2>
        <p>O curso {e(title)} faz parte da assinatura anual do Radatz Academy BR, com acesso imediato à plataforma, materiais de apoio, grupo exclusivo e encontros ao vivo.</p>
        <div class="course-cta-actions">
          <a href="/#preco" class="btn-primary">MATRICULE-SE AGORA</a>
          <a href="/#trilhas" class="beam-ring">
            <span class="beam-ring-spinner" aria-hidden="true"></span>
            <span class="beam-ring-inner">← Ver todas as trilhas</span>
          </a>
        </div>
      </div>
    </section>

  </main>

  <!-- FOOTER -->
  <footer class="site-footer">
    <p>© 2026 Radatz Academy BR. Todos os direitos reservados.</p>
  </footer>

  <script src="/assets/js/academy-design-system.js?v={e(asset_version)}" defer></script>
</body>
</html>
"""


def link_course_in_home(entry: dict) -> bool:
    home_file = PUBLIC_DIR / "index.html"
    content = home_file.read_text(encoding="utf-8")
    target_text = entry["home_title"]
    slug = entry["slug"]
    href = f"/cursos/{slug}/"

    # 1. Visual course card format (<article ... data-course-slug="slug">)
    card_pattern = re.compile(
        rf'<article class="trail-course-card is-static glow-card" data-course-slug="{re.escape(slug)}"(?P<attrs>[^>]*)>'
        rf'(?P<inner>.*?<h3 class="trail-course-title">.*?</h3>)'
        rf'(?:\s*<span class="trail-course-status">[^<]*</span>)?'
        rf'(?P<tail>\s*</div>\s*)</article>',
        re.DOTALL,
    )
    if f'href="{href}" data-course-slug="{slug}"' in content:
        return False
    m = card_pattern.search(content)
    if m:
        replacement = (
            f'<a class="trail-course-card glow-card" href="{href}" data-course-slug="{slug}"{m.group("attrs")}>'
            f'{m.group("inner")}\n'
            f'                  <span class="trail-course-arrow" aria-hidden="true">→</span>'
            f'{m.group("tail")}</a>'
        )
        home_file.write_text(content[:m.start()] + replacement + content[m.end():], encoding="utf-8")
        return True

    # 2. Legacy <li> fallback
    linked_li = f'<li><a class="trail-course-link" href="{href}">{html.escape(target_text)}</a></li>'
    plain_li = f"<li>{html.escape(target_text)}</li>"

    if linked_li in content:
        return False
    if plain_li in content:
        home_file.write_text(content.replace(plain_li, linked_li, 1), encoding="utf-8")
        return True
    print(f"WARN: Could not locate course {slug!r} ({target_text!r}) in public/index.html", file=sys.stderr)
    return False


def audit_course(entry: dict, csv_courses: dict[str, dict[str, str]], md_dir: pathlib.Path, capas_dir: pathlib.Path) -> dict:
    cid = entry["course_id"]
    issues: list[str] = []
    warnings: list[str] = []
    row = csv_courses.get(cid)
    if not row:
        issues.append("missing_csv_row")
    else:
        if not row.get("descricao"):
            issues.append("missing_descricao")
        if not row.get("descricao_curta"):
            warnings.append("missing_descricao_curta")
        if not row.get("objetivos"):
            warnings.append("missing_objetivos")

    md_path = md_dir / f"{cid}_combined.md"
    modules: list[Module] = []
    if not md_path.is_file():
        issues.append("missing_md")
    else:
        header_cid, modules = parse_combined_md(md_path)
        if header_cid and header_cid != cid:
            issues.append(f"md_course_id_mismatch({header_cid})")
        if not modules:
            issues.append("md_no_modules_parsed")

    cover_name = entry.get("cover")
    local_cover = PUBLIC_DIR / "assets" / "images" / f"course-{entry['slug']}.png"
    if not cover_name and not local_cover.is_file():
        issues.append("missing_cover")
    elif cover_name and not (capas_dir / cover_name).is_file() and not local_cover.is_file():
        issues.append(f"cover_file_not_found({cover_name})")

    return {
        "course_id": cid,
        "slug": entry["slug"],
        "ready": len(issues) == 0,
        "issues": issues,
        "warnings": warnings,
        "modules": len(modules),
        "md_lessons": sum(len(m.lessons) for m in modules),
    }


def build_one(
    entry: dict,
    csv_courses: dict[str, dict[str, str]],
    md_dir: pathlib.Path,
    capas_dir: pathlib.Path,
    asset_version: str,
    *,
    link_home: bool,
    overwrite_covers: bool,
    allow_incomplete: bool,
    dry_run: bool,
) -> bool:
    cid = entry["course_id"]
    report = audit_course(entry, csv_courses, md_dir, capas_dir)
    if not report["ready"] and not allow_incomplete:
        print(f"SKIP {cid}: blocking issues = {', '.join(report['issues'])}")
        return False

    row = csv_courses.get(cid)
    if not row:
        print(f"ERROR {cid}: not found in CSV", file=sys.stderr)
        return False

    md_path = md_dir / f"{cid}_combined.md"
    modules: list[Module] = []
    if md_path.is_file():
        header_cid, parsed_modules = parse_combined_md(md_path)
        if header_cid and header_cid != cid:
            print(
                f"ERROR {cid}: {md_path.name} actually contains course_id={header_cid!r}! Refusing to publish wrong syllabus.",
                file=sys.stderr,
            )
            return False
        modules = parsed_modules

    cover_web_path: str | None = None
    dest_cover = PUBLIC_DIR / "assets" / "images" / f"course-{entry['slug']}.png"
    if dest_cover.is_file() and not overwrite_covers:
        cover_web_path = f"/assets/images/{dest_cover.name}"
    elif entry.get("cover"):
        src_cover = capas_dir / entry["cover"]
        if src_cover.is_file():
            if not dry_run:
                dest_cover.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_cover, dest_cover)
            cover_web_path = f"/assets/images/{dest_cover.name}"

    rendered = render_course_html(
        entry=entry,
        csv_row=row,
        modules=modules,
        cover_web_path=cover_web_path,
        asset_version=asset_version,
    )

    dest_html = PUBLIC_DIR / "cursos" / entry["slug"] / "index.html"
    if dry_run:
        print(
            f"[DRY-RUN] Would write {dest_html.relative_to(REPO_ROOT)} "
            f"({len(modules)} modules, {sum(len(m.lessons) for m in modules)} lessons, cover={cover_web_path})"
        )
        return True

    dest_html.parent.mkdir(parents=True, exist_ok=True)
    dest_html.write_text(rendered, encoding="utf-8")
    linked = link_course_in_home(entry) if link_home else False
    print(
        f"BUILT public/cursos/{entry['slug']}/index.html "
        f"({len(modules)} mods, {sum(len(m.lessons) for m in modules)} lessons, "
        f"cover={'yes' if cover_web_path else 'fallback'}, home_linked={linked})"
    )
    return True


def main() -> int:
    cfg = json.loads(MAPPING_PATH.read_text(encoding="utf-8"))
    defaults = cfg["defaults"]

    parser = argparse.ArgumentParser(description="Generate Radatz Academy BR course pages.")
    parser.add_argument("--csv", default=defaults["csv_path"], help="Path to lista_cursos_atualizada.csv")
    parser.add_argument("--md-dir", default=defaults["md_dir"], help="Folder containing *_combined.md files")
    parser.add_argument("--capas-dir", default=defaults["capas_dir"], help="Folder containing cover PNGs")
    parser.add_argument("--audit", action="store_true", help="Audit all mapped courses and print readiness report")
    parser.add_argument("--course", action="append", help="Generate specific course_id (can be repeated)")
    parser.add_argument("--all-ready", action="store_true", help="Generate all courses that pass readiness audit")
    parser.add_argument("--link-home", action="store_true", help="Link generated courses in public/index.html #trilhas")
    parser.add_argument("--overwrite-covers", action="store_true", help="Overwrite existing local cover PNGs")
    parser.add_argument("--allow-incomplete", action="store_true", help="Allow generating courses missing cover/MD")
    parser.add_argument("--dry-run", action="store_true", help="Preview generation without writing files")
    args = parser.parse_args()

    csv_path = pathlib.Path(args.csv)
    md_dir = pathlib.Path(args.md_dir)
    capas_dir = pathlib.Path(args.capas_dir)

    if not csv_path.is_file():
        print(f"ERROR: CSV file not found: {csv_path}", file=sys.stderr)
        return 1

    csv_courses = load_csv_courses(csv_path)
    entries = cfg["courses"]
    by_id = {e["course_id"]: e for e in entries}

    if args.audit:
        ready_count = 0
        print(f"Auditing {len(entries)} mapped courses against:\n  CSV:   {csv_path}\n  MD:    {md_dir}\n  Capas: {capas_dir}\n")
        for entry in entries:
            rep = audit_course(entry, csv_courses, md_dir, capas_dir)
            status = "READY  " if rep["ready"] else "BLOCKED"
            if rep["ready"]:
                ready_count += 1
            extra = []
            if rep["issues"]:
                extra.append("ISSUES: " + ", ".join(rep["issues"]))
            if rep["warnings"]:
                extra.append("WARN: " + ", ".join(rep["warnings"]))
            print(f"[{status}] {rep['course_id']:35s} -> /cursos/{rep['slug']}/ | {rep['modules']}m, {rep['md_lessons']:2d}a | {' | '.join(extra)}")
        print(f"\nSummary: {ready_count}/{len(entries)} courses ready for immediate full generation.")
        return 0

    targets: list[dict] = []
    if args.all_ready:
        targets = [e for e in entries if audit_course(e, csv_courses, md_dir, capas_dir)["ready"]]
    elif args.course:
        for cid in args.course:
            if cid not in by_id:
                print(f"ERROR: unknown course_id {cid!r}. Check references/course-mapping.json.", file=sys.stderr)
                return 1
            targets.append(by_id[cid])
    else:
        parser.print_help()
        return 0

    built = 0
    for entry in targets:
        ok = build_one(
            entry,
            csv_courses,
            md_dir,
            capas_dir,
            defaults["asset_version"],
            link_home=args.link_home,
            overwrite_covers=args.overwrite_covers,
            allow_incomplete=args.allow_incomplete,
            dry_run=args.dry_run,
        )
        if ok:
            built += 1

    print(f"\nProcessed {built}/{len(targets)} course(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

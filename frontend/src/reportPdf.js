// Builds the downloadable PDF report entirely in the browser. Nothing is sent
// anywhere: the analysis already on screen is laid out with jsPDF and saved.
// This module (and jsPDF with it) is loaded on demand, only when the user asks
// for a report, so it doesn't add to the page's initial download.
//
// Headings and labels follow the interface language (`i18n`, from the
// translation catalogs); a Hebrew report mirrors its page furniture (header,
// score panel, group titles, coverage bars, footer) to read right to left.
// The analysis content - summary, requirements, quotes, bullets, questions -
// is reproduced exactly as it is, each paragraph in its own text direction.
import { jsPDF } from "jspdf";
import {
  bandFor,
  bandLabel,
  bulletsOf,
  clampScore,
  countStates,
  coverageSentence,
  questionSourceLabel,
  questionsOf,
  gapItems,
  requirementNote,
  stateLabel,
  stateOf,
  stripListMarker,
  supportingQuote,
} from "./analysis.js";
import { CATALOGS, createTranslator, isSupported } from "./i18n/core.js";

// A light, print-friendly palette, independent of the site's dark theme.
const INK = "#1b1e27";
const SECONDARY = "#454b5a";
const MUTED = "#6b7283";
const LINE = "#dfe2e8";
const PANEL = "#f5f6f9";
const TONE = {
  met: { ink: "#1d7f57", soft: "#e2f4eb" },
  partial: { ink: "#9a6400", soft: "#fbf0dc" },
  missing: { ink: "#bf3a2f", soft: "#fbe4e1" },
  accent: { ink: "#4453c7", soft: "#e8eaff" },
};

// A4 in points.
const PAGE_WIDTH = 595.28;
const PAGE_HEIGHT = 841.89;
const MARGIN_X = 56;
const MARGIN_TOP = 56;
const MARGIN_BOTTOM = 64; // leaves room for the page footer
const CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN_X;
const LINE_HEIGHT = 1.42;

// The built-in PDF font (Helvetica) only covers Latin-1 plus a few
// typographic marks (WinAnsi). Reports whose text needs more - Hebrew, most
// non-Western-European Latin letters - are set in Arimo instead (see
// reportFonts.js). Either way, characters the chosen font lacks are mapped to
// an equivalent, stripped to their base letter, or shown as "?", so the
// report never contains garbled glyphs.
const WINANSI_EXTRAS = new Set("€‚ƒ„…†‡ˆ‰Š‹ŒŽ‘’“”•–—˜™š›œžŸ");
const winAnsiCovers = (char) => char.codePointAt(0) <= 0xff || WINANSI_EXTRAS.has(char);
const REPLACEMENTS = {
  "‐": "-",
  "‑": "-",
  "‒": "-",
  "―": "-",
  "−": "-",
  "→": "->",
  "←": "<-",
  "↑": "up",
  "↓": "down",
  "≤": "<=",
  "≥": ">=",
  "≈": "~",
  "′": "'",
  "″": '"',
  "●": "•",
  "▪": "•",
  "◦": "•",
  "‣": "•",
  "⁃": "-",
};

// Explicit bidi controls (LRM, RLM, embeddings, isolates) aren't drawable;
// direction is resolved by the bidi algorithm instead.
const BIDI_CONTROL = /[؜‎‏‪-‮⁦-⁩]/;

export function toPdfText(value, covers = winAnsiCovers) {
  let out = "";
  for (const char of String(value ?? "")) {
    const code = char.codePointAt(0);
    if (char === "\t") out += " ";
    else if (code === 0x0a) out += "\n";
    else if (code < 0x20 || (code >= 0x7f && code < 0xa0) || BIDI_CONTROL.test(char)) continue;
    else if (code === 0xa0 || (code >= 0x2000 && code <= 0x200b) || code === 0x202f) out += " ";
    else if (covers(char)) out += char;
    else if (REPLACEMENTS[char]) out += REPLACEMENTS[char];
    else {
      const base = char.normalize("NFKD").replace(/[̀-ͯ]/g, "");
      out += base && [...base].every(covers) ? base : "?";
    }
  }
  return out.replace(/ {2,}/g, " ");
}

// Collects every string in the result (any depth).
function textsOf(value, out = []) {
  if (typeof value === "string") out.push(value);
  else if (Array.isArray(value)) value.forEach((v) => textsOf(v, out));
  else if (value && typeof value === "object") Object.values(value).forEach((v) => textsOf(v, out));
  return out;
}

// True when the built-in font can't show some text faithfully, i.e. the
// Unicode font is worth downloading. Pass the result and, for a translated
// report, its catalog: Hebrew headings need the font even when the analysis
// itself is in English. Characters with a plain substitute (dashes, arrows)
// and drawable controls don't count.
export function needsUnicodeFont(...values) {
  for (const text of textsOf(values)) {
    for (const char of text) {
      const code = char.codePointAt(0);
      if (code < 0xa0 || winAnsiCovers(char) || REPLACEMENTS[char] || BIDI_CONTROL.test(char)) continue;
      if ((code >= 0x2000 && code <= 0x200b) || code === 0x202f) continue;
      const base = char.normalize("NFKD").replace(/[̀-ͯ]/g, "");
      if (base && [...base].every(winAnsiCovers)) continue;
      return true;
    }
  }
  return false;
}

// Paragraph direction, from the first strongly-directional character
// (Unicode bidi rule P2): Hebrew/Arabic make it right-to-left.
const STRONG = /[A-Za-zÀ-ɏͰ-ӿ]|[֐-ࣿיִ-﷿ﹰ-ﻼ]/u;
const RTL_CHAR = /[֐-ࣿיִ-﷿ﹰ-ﻼ]/u;
export function isRtl(text) {
  const match = String(text ?? "").match(STRONG);
  return Boolean(match && RTL_CHAR.test(match[0]));
}

const hasRtl = (text) => RTL_CHAR.test(text);

const LTR_CHAR = /[A-Za-zÀ-ɏͰ-ӿ]/u;
const strongDir = (char) => (RTL_CHAR.test(char) ? "R" : LTR_CHAR.test(char) ? "L" : null);
const BRACKET_PAIRS = { "(": ")", "[": "]", "{": "}" };
const CLOSING = new Set(Object.values(BRACKET_PAIRS));
const MARK = { L: "‎", R: "‏" };

// jsPDF's bidi engine predates Unicode bidi rule N0, which makes a pair of
// brackets take one shared direction - without it, "(CI/CD)" inside a Hebrew
// sentence comes out as "(CI/CD(". This resolves each pair's direction as N0
// does and pins both brackets to it with an invisible directional mark (LRM
// or RLM, zero-width in the font). `rtl` is the paragraph direction.
export function pinBracketPairs(line, rtl) {
  const chars = [...line];
  const stack = [];
  const pairs = [];
  chars.forEach((char, i) => {
    if (BRACKET_PAIRS[char]) stack.push(i);
    else if (CLOSING.has(char)) {
      for (let k = stack.length - 1; k >= 0; k -= 1) {
        if (BRACKET_PAIRS[chars[stack[k]]] === char) {
          pairs.push([stack[k], i]);
          stack.length = k;
          break;
        }
      }
    }
  });
  if (!pairs.length) return line;

  const embedding = rtl ? "R" : "L";
  for (const [open, close] of pairs) {
    let hasEmbedding = false;
    let hasOpposite = false;
    for (let i = open + 1; i < close; i += 1) {
      const dir = strongDir(chars[i]);
      if (dir === embedding) hasEmbedding = true;
      else if (dir) hasOpposite = true;
    }
    if (!hasEmbedding && !hasOpposite) continue; // N0 leaves it to N1/N2
    let dir = embedding;
    if (!hasEmbedding) {
      // Only opposite-direction text inside: follow the text before the pair.
      for (let i = open - 1; i >= 0; i -= 1) {
        const before = strongDir(chars[i]);
        if (before) {
          dir = before;
          break;
        }
      }
    }
    chars[open] = `${MARK[dir]}${chars[open]}`;
    chars[close] = `${chars[close]}${MARK[dir]}`;
  }
  return chars.join("");
}

// Logical-order text -> left-to-right display order, using jsPDF's Unicode
// bidi engine (Hebrew runs reversed, embedded English and numbers kept in
// reading order, brackets mirrored). The helper marks are removed afterwards
// because PDF viewers may draw them as boxes.
export function toVisualOrder(line, rtl) {
  const engine = new jsPDF.__bidiEngine__({
    isInputVisual: false,
    isOutputVisual: true,
    isInputRtl: rtl,
    isOutputRtl: false,
    isSymmetricSwapping: true,
  });
  return engine.doBidiReorder(pinBracketPairs(line, rtl)).replace(/[‎‏]/g, "");
}

class Writer {
  constructor(doc, family, i18n) {
    this.doc = doc;
    this.family = family;
    this.t = i18n.t;
    this.i18n = i18n;
    // Page direction: where fixed labels sit (start = right in Hebrew).
    this.rtl = i18n.dir === "rtl";
    this.y = MARGIN_TOP;
    // Characters the active font can draw: the WinAnsi set for Helvetica, the
    // font's own character map for an embedded font.
    if (family === "helvetica") {
      this.covers = winAnsiCovers;
    } else {
      doc.setFont(family, "normal");
      const codeMap = doc.getFont().metadata.cmap.unicode.codeMap;
      this.covers = (char) => Boolean(codeMap[char.codePointAt(0)]);
    }
  }

  pdfText(text) {
    return toPdfText(text, this.covers);
  }

  // Draws one line of logical-order text. Lines with right-to-left script are
  // reordered for display first (see toVisualOrder). `rtl` is the
  // paragraph's base direction, so every wrapped line of a paragraph is laid
  // out the same way.
  textLine(line, x, y, { align = "left", rtl = isRtl(line), ...options } = {}) {
    if (!rtl && !hasRtl(line)) {
      this.doc.text(line, x, y, { baseline: "top", align, ...options });
      return;
    }
    this.doc.text(toVisualOrder(line, rtl), x, y, {
      baseline: "top",
      align,
      ...options,
      // Already in display order: tell jsPDF's own bidi pass to leave it.
      isInputVisual: true,
      isOutputVisual: true,
      isInputRtl: false,
      isOutputRtl: false,
    });
  }

  // x of the page's start or end edge (inset by `offset`), mirrored for a
  // right-to-left report.
  startX(offset = 0) {
    return this.rtl ? MARGIN_X + CONTENT_WIDTH - offset : MARGIN_X + offset;
  }

  endX(offset = 0) {
    return this.rtl ? MARGIN_X + offset : MARGIN_X + CONTENT_WIDTH - offset;
  }

  get startAlign() {
    return this.rtl ? "right" : "left";
  }

  get endAlign() {
    return this.rtl ? "left" : "right";
  }

  // A one-line interface label (heading furniture, pill, footer). Goes
  // through the same character mapping and bidi handling as content.
  label(text, x, y, options = {}) {
    const line = this.pdfText(text);
    // Letter spacing would break up connected right-to-left text.
    // A label containing Hebrew takes the page direction, so in a Hebrew
    // report "AI Resume Copilot · דוח…" starts from the right.
    const { charSpace, ...rest } = options;
    if (hasRtl(line)) this.textLine(line, x, y, { rtl: this.rtl || isRtl(line), ...rest });
    else this.textLine(line, x, y, { charSpace, ...rest });
  }

  get bottom() {
    return PAGE_HEIGHT - MARGIN_BOTTOM;
  }

  get usableHeight() {
    return this.bottom - MARGIN_TOP;
  }

  newPage() {
    this.doc.addPage();
    this.y = MARGIN_TOP;
  }

  // Starts a new page if `height` doesn't fit in what's left of this one.
  ensure(height) {
    if (this.y + height > this.bottom) this.newPage();
  }

  setFont(size, style = "normal", color = INK) {
    this.doc.setFont(this.family, style);
    this.doc.setFontSize(size);
    this.doc.setTextColor(color);
  }

  // Wraps each part to its width and returns the lines plus total height.
  measure(parts) {
    let height = 0;
    const measured = parts.map((part) => {
      const size = part.size ?? 10.5;
      this.setFont(size, part.style, part.color);
      const width = CONTENT_WIDTH - (part.indent ?? 0) - (part.rightInset ?? 0);
      const lines = this.doc.splitTextToSize(this.pdfText(part.text), width);
      const lineHeight = size * (part.lineHeight ?? LINE_HEIGHT);
      const gapBefore = part.gapBefore ?? 0;
      height += gapBefore + lines.length * lineHeight;
      return { ...part, size, lines, lineHeight, gapBefore };
    });
    return { measured, height };
  }

  // Draws a group of text parts. The group moves to the next page as a unit
  // when it fits on one page; longer groups break between lines, so nothing
  // is ever clipped. `marker` ({ width, draw }) decorates the first line.
  // A group whose main text is right-to-left is mirrored: its text column is
  // right-aligned and the marker sits on the right. Each part's own reading
  // direction comes from `dirText` (default: its text), so a label such as
  // "Based on:" doesn't flip the direction of the Hebrew quote it introduces.
  block(parts, { marker, gapAfter = 8 } = {}) {
    const { measured, height } = this.measure(parts);
    if (height <= this.usableHeight) this.ensure(height);
    const rtl = isRtl(parts[0]?.dirText ?? parts[0]?.text);

    let first = true;
    for (const part of measured) {
      if (this.y > MARGIN_TOP) this.y += part.gapBefore;
      // Mirrored, the indent (marker side) is on the right and the inset on
      // the left; the wrap width is the same either way.
      const indent = part.indent ?? 0;
      const x = rtl ? MARGIN_X + CONTENT_WIDTH - indent : MARGIN_X + indent;
      const partRtl = isRtl(part.dirText ?? part.text);
      for (const line of part.lines) {
        if (this.y + part.lineHeight > this.bottom) this.newPage();
        if (first && marker) {
          marker.draw(rtl ? MARGIN_X + CONTENT_WIDTH - marker.width : MARGIN_X, this.y, part.lineHeight);
        }
        this.setFont(part.size, part.style, part.color);
        this.textLine(line, x, this.y + (part.lineHeight - part.size) / 2, {
          align: rtl ? "right" : "left",
          rtl: partRtl,
        });
        this.y += part.lineHeight;
        first = false;
      }
    }
    this.y += gapAfter;
  }

  // A section heading, kept on the same page as the start of its content.
  heading(text, { lede, keepWith = 48 } = {}) {
    const parts = [{ text, size: 13.5, style: "bold", lineHeight: 1.3 }];
    if (lede) parts.push({ text: lede, size: 9.5, color: MUTED, gapBefore: 3 });
    const { height } = this.measure(parts);
    this.y += 18;
    this.ensure(height + 10 + keepWith);
    // The divider separates sections; at the top of a page it isn't needed.
    if (this.y > MARGIN_TOP) {
      this.doc.setDrawColor(LINE);
      this.doc.setLineWidth(0.8);
      this.doc.line(MARGIN_X, this.y, MARGIN_X + CONTENT_WIDTH, this.y);
      this.y += 12;
    }
    this.block(parts, { gapAfter: 10 });
  }

  note(text) {
    this.block([{ text, size: 10, style: "italic", color: MUTED }]);
  }

  dot(tone) {
    return {
      width: 6,
      draw: (x, y, lineHeight) => {
        this.doc.setFillColor(TONE[tone].ink);
        this.doc.circle(x + 3, y + lineHeight / 2, 2.3, "F");
      },
    };
  }
}

function formatDate(date, locale) {
  return date.toLocaleDateString(locale, { day: "numeric", month: "long", year: "numeric" });
}

function isoDate(date) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

export function reportFileName(date = new Date()) {
  return `resume-match-report-${isoDate(date)}.pdf`;
}

function drawHeader(w, generatedAt) {
  const { t } = w;
  w.setFont(8.5, "bold", TONE.accent.ink);
  w.label(t("report.brand"), w.startX(), w.y, { align: w.startAlign, charSpace: 0.8 });
  w.setFont(9, "normal", MUTED);
  w.label(t("report.generated", { date: formatDate(generatedAt, w.i18n.dateLocale) }), w.endX(), w.y, {
    align: w.endAlign,
  });
  w.y += 18;
  w.setFont(22, "bold", INK);
  w.label(t("report.title"), w.startX(), w.y, { align: w.startAlign });
  w.y += 40;
}

function drawScore(w, result) {
  const { doc } = w;
  const score = clampScore(result.match_score);
  const band = bandFor(score);
  const top = w.y;
  const height = 78;

  doc.setFillColor(PANEL);
  doc.roundedRect(MARGIN_X, top, CONTENT_WIDTH, height, 8, 8, "F");

  // "68/100" reads left to right in every language; in a right-to-left
  // report the figure moves to the right-hand side of the panel.
  w.setFont(42, "bold", INK);
  const scoreText = String(score);
  const scoreWidth = doc.getTextWidth(scoreText);
  w.setFont(13, "normal", MUTED);
  const scaleWidth = doc.getTextWidth("/100");
  const scoreX = w.rtl ? w.startX(22) - scoreWidth - 4 - scaleWidth : w.startX(22);
  w.setFont(42, "bold", INK);
  doc.text(scoreText, scoreX, top + 17, { baseline: "top" });
  w.setFont(13, "normal", MUTED);
  doc.text("/100", scoreX + scoreWidth + 4, top + 38, { baseline: "top" });

  const dividerX = w.startX(128);
  doc.setDrawColor(LINE);
  doc.setLineWidth(0.8);
  doc.line(dividerX, top + 18, dividerX, top + height - 18);
  w.setFont(9, "bold", MUTED);
  w.label(w.t("report.matchScore"), w.startX(150), top + 22, { align: w.startAlign, charSpace: 0.6 });
  w.setFont(17, "bold", TONE[band.tone].ink);
  w.label(bandLabel(band, w.t), w.startX(150), top + 38, { align: w.startAlign });

  w.y = top + height + 16;
  if (result.summary) {
    w.block([{ text: result.summary, size: 11, color: SECONDARY, lineHeight: 1.5 }], { gapAfter: 4 });
  }

  // Labels follow the interface language; the analysis keeps its own.
  const contentLanguage = isSupported(result.content_language) ? result.content_language : "en";
  if (contentLanguage !== w.i18n.lang) {
    w.block([{ text: w.t(`report.contentNote.${contentLanguage}`), size: 9.5, style: "italic", color: MUTED }], {
      gapAfter: 4,
    });
  }

  if (result.prompt_injection_suspected) {
    w.block(
      [
        {
          text: w.t("results.injectionNotice"),
          size: 9.5,
          style: "italic",
          color: TONE.partial.ink,
          indent: 12,
        },
      ],
      { marker: w.dot("partial"), gapAfter: 4 },
    );
  }
}

function drawCoverageBar(w, requirements) {
  const { doc } = w;
  const total = requirements.reduce((sum, r) => sum + (r.weight || 1), 0);
  const gap = 2;
  const usable = CONTENT_WIDTH - gap * (requirements.length - 1);
  // Segments run from the page's start edge, as on screen.
  let x = w.rtl ? MARGIN_X + CONTENT_WIDTH : MARGIN_X;
  for (const r of requirements) {
    const width = Math.max(2, (usable * (r.weight || 1)) / total);
    doc.setFillColor(TONE[stateOf(r)].ink);
    if (w.rtl) {
      x -= width;
      doc.roundedRect(x, w.y, width, 6, 2, 2, "F");
      x -= gap;
    } else {
      doc.roundedRect(x, w.y, width, 6, 2, 2, "F");
      x += width + gap;
    }
  }
  w.y += 16;
}

// Status pills are at least 62pt wide (the English layout) and grow to fit
// longer translated labels.
const MIN_PILL_WIDTH = 62;
const pillText = (w, state) => w.pdfText(stateLabel(state, w.t).toLocaleUpperCase(w.i18n.locale));

function pillWidth(w) {
  w.setFont(7.5, "bold");
  const widest = Math.max(...["met", "partial", "missing"].map((state) => w.doc.getTextWidth(pillText(w, state))));
  return Math.max(MIN_PILL_WIDTH, Math.ceil(widest + 14));
}

function pill(w, state, width) {
  return {
    width,
    draw: (x, y, lineHeight) => {
      const { doc } = w;
      const height = 13;
      const top = y + (lineHeight - height) / 2;
      doc.setFillColor(TONE[state].soft);
      doc.roundedRect(x, top, width, height, 6.5, 6.5, "F");
      w.setFont(7.5, "bold", TONE[state].ink);
      w.textLine(pillText(w, state), x + width / 2, top + height / 2, { baseline: "middle", align: "center" });
    },
  };
}

function drawRequirementGroup(w, title, requirements) {
  const counts = countStates(requirements);
  const sentence = coverageSentence(counts, requirements.length, w.t);
  const width = pillWidth(w);
  w.ensure(16 + 16 + 40);
  w.setFont(11, "bold", INK);
  w.label(title, w.startX(), w.y, { align: w.startAlign });
  w.setFont(9.5, "normal", MUTED);
  w.label(sentence, w.endX(), w.y + 1, { align: w.endAlign });
  w.y += 18;
  drawCoverageBar(w, requirements);

  for (const r of requirements) {
    const state = stateOf(r);
    const quote = supportingQuote(r);
    const indent = width + 12;
    const parts = [{ text: r.text, size: 10.5, indent }];
    if (quote) {
      parts.push({ text: `“${quote}”`, size: 9.5, style: "italic", color: MUTED, indent, gapBefore: 2 });
    }
    // A partly met "X and Y" also says which part is missing.
    const note = requirementNote(r, w.t);
    if (note && (!quote || state === "partial")) {
      parts.push({ text: note, size: 9.5, color: MUTED, indent, gapBefore: 2 });
    }
    w.block(parts, { marker: pill(w, state, width), gapAfter: 9 });
  }
}

function drawRequirements(w, breakdown) {
  const requirements = breakdown?.requirements ?? [];
  if (!requirements.length) return;
  const required = requirements.filter((r) => r.priority !== "optional");
  const optional = requirements.filter((r) => r.priority === "optional");

  w.heading(w.t("report.breakdownTitle"), { lede: w.t("report.breakdownLede") });
  if (required.length) drawRequirementGroup(w, w.t("coverage.required"), required);
  if (optional.length) {
    if (required.length) w.y += 8;
    drawRequirementGroup(w, w.t("coverage.optional"), optional);
  }
}

function drawList(w, items, tone) {
  for (const item of items) {
    w.block([{ text: item, size: 10.5, indent: 14 }], { marker: w.dot(tone), gapAfter: 6 });
  }
}

function drawFit(w, result) {
  const strengths = result.strengths ?? [];
  const gaps = gapItems(result, w.i18n);

  w.heading(w.t("results.strengths"));
  if (strengths.length) drawList(w, strengths, "met");
  else w.note(w.t("results.noStrengths"));

  w.heading(w.t("results.gaps"));
  if (!gaps.length) {
    w.note(w.t("results.noGaps"));
    return;
  }
  for (const { label, requirement, detail, tone } of gaps) {
    // Direction follows the requirement as written (the interface's for a
    // red flag), as on screen.
    const text = [label, requirement].filter(Boolean).join(" ");
    const parts = [{ text, dirText: requirement || (w.rtl ? "א" : "A"), size: 10.5, indent: 14 }];
    if (detail) parts.push({ text: detail, size: 9.5, color: MUTED, indent: 14, gapBefore: 1 });
    w.block(parts, { marker: w.dot(tone), gapAfter: 6 });
  }
}

function drawEdits(w, result) {
  const suggestions = result.resume_improvement_suggestions ?? [];
  const bullets = bulletsOf(result);
  const keywords = result.recommended_keywords ?? [];

  if (suggestions.length) {
    w.heading(w.t("report.improvementTitle"));
    drawList(w, suggestions, "accent");
  }

  w.heading(w.t("results.bulletsTitle"), { lede: w.t("results.bulletsLede") });
  if (!bullets.length) {
    w.note(w.t("results.noBullets"));
  } else {
    for (const b of bullets) {
      const parts = [{ text: stripListMarker(b.bullet), size: 10.5, indent: 14 }];
      if (b.evidence) {
        parts.push({
          text: `${w.t("results.basedOn")} ${stripListMarker(b.evidence)}`,
          dirText: b.evidence,
          size: 9.5,
          style: "italic",
          color: MUTED,
          indent: 14,
          gapBefore: 3,
        });
      }
      w.block(parts, { marker: w.dot("accent"), gapAfter: 10 });
    }
  }

  if (keywords.length) {
    w.heading(w.t("results.keywordsTitle"), { lede: w.t("results.keywordsLede"), keepWith: 20 });
    w.block([{ text: keywords.join(" · "), size: 10.5, color: SECONDARY }]);
  }
}

function drawInterview(w, result) {
  const questions = questionsOf(result);
  w.heading(w.t("report.interviewTitle"), { lede: w.t("report.interviewLede") });
  if (!questions.length) {
    w.note(w.t("results.noQuestions"));
    return;
  }
  questions.forEach((q, i) => {
    const parts = [{ text: q.question, size: 10.5, indent: 20 }];
    const source = questionSourceLabel(q.source, w.t);
    if (source) parts.push({ text: source, size: 8.5, color: MUTED, indent: 20, gapBefore: 2 });
    const number = {
      width: 14,
      draw: (x, y, lineHeight) => {
        w.setFont(10.5, "bold", MUTED);
        w.doc.text(`${i + 1}.`, x, y + (lineHeight - 10.5) / 2, { baseline: "top" });
      },
    };
    w.block(parts, { marker: number, gapAfter: 9 });
  });
}

function drawDisclaimer(w) {
  const parts = [
    { text: w.t("report.aboutTitle"), size: 9.5, style: "bold", color: SECONDARY, indent: 14, rightInset: 14 },
    { text: w.t("disclaimer"), size: 9.5, color: MUTED, indent: 14, rightInset: 14, gapBefore: 3 },
  ];
  const { height } = w.measure(parts);
  w.y += 16;
  w.ensure(height + 24);
  w.doc.setFillColor(PANEL);
  w.doc.roundedRect(MARGIN_X, w.y, CONTENT_WIDTH, height + 24, 8, 8, "F");
  w.y += 12;
  w.block(parts, { gapAfter: 12 });
}

function drawFooters(w) {
  const { doc } = w;
  const pages = doc.getNumberOfPages();
  for (let page = 1; page <= pages; page += 1) {
    doc.setPage(page);
    const y = PAGE_HEIGHT - 36;
    doc.setDrawColor(LINE);
    doc.setLineWidth(0.6);
    doc.line(MARGIN_X, y - 10, MARGIN_X + CONTENT_WIDTH, y - 10);
    w.setFont(8.5, "normal", MUTED);
    w.label(w.t("report.footer"), w.startX(), y, { align: w.startAlign });
    w.label(w.t("report.page", { page, pages }), w.endX(), y, { align: w.endAlign });
  }
}

const UNICODE_FAMILY = "Arimo";

// PDF metadata (title, subject) is written in a Latin-1 encoding by jsPDF, so
// a translation that doesn't fit it (Hebrew) keeps the English metadata. The
// visible report is translated either way.
const ENGLISH = createTranslator("en");
const metadataText = (t, key) => {
  const text = t(key);
  return [...text].every((char) => char.codePointAt(0) <= 0xff) ? text : ENGLISH.t(key);
};

// Returns the jsPDF document for an analysis result. `fonts` ({ normal, bold,
// italic } base64 TTF data) switches the whole report to that font; without
// it the built-in Helvetica is used. jsPDF embeds only the glyphs used.
// `i18n` is a translator from src/i18n (default: English).
export function buildReport(result, generatedAt = new Date(), fonts = null, i18n = ENGLISH) {
  const doc = new jsPDF({ unit: "pt", format: "a4", compress: true });
  doc.setProperties({
    title: metadataText(i18n.t, "report.title"),
    subject: metadataText(i18n.t, "report.subject"),
    creator: "AI Resume Copilot",
  });
  let family = "helvetica";
  if (fonts) {
    for (const [style, data] of Object.entries(fonts)) {
      const file = `${UNICODE_FAMILY}-${style}.ttf`;
      doc.addFileToVFS(file, data);
      doc.addFont(file, UNICODE_FAMILY, style);
    }
    family = UNICODE_FAMILY;
  }
  const w = new Writer(doc, family, i18n);

  drawHeader(w, generatedAt);
  drawScore(w, result);
  drawRequirements(w, result.score_breakdown);
  drawFit(w, result);
  drawEdits(w, result);
  drawInterview(w, result);
  drawDisclaimer(w);
  drawFooters(w);
  return doc;
}

export async function downloadReport(result, { i18n = ENGLISH, generatedAt = new Date() } = {}) {
  let fonts = null;
  if (needsUnicodeFont(result, CATALOGS[i18n.lang])) {
    const { loadUnicodeFonts } = await import("./reportFonts.js");
    fonts = await loadUnicodeFonts();
  }
  buildReport(result, generatedAt, fonts, i18n).save(reportFileName(generatedAt));
}

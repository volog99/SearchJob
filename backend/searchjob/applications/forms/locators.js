// Adattato da Skyvern/skyvern/core/script_generations/extract_form_fields.js (getLabel, isStableId, buildSelector;
// AGPL-3.0, commit 7a33296a, copia ammessa dal capo il 07/12/2026).
// Localizzatori di riserva di un elemento del modulo (spec invio automatico §4.3): etichetta, selettore CSS stabile,
// testo dei pulsanti. Mai un valore: niente `value`, e dal testo delle etichette si tolgono i campi che contengono
// (un'area di testo dentro la sua etichetta porterebbe con sé il testo scritto). Niente XPath, niente id casuali.
(el) => {
  const MAX = 80;
  const out = [];

  function cleanText(node) {
    const copy = node.cloneNode(true);
    for (const inner of copy.querySelectorAll("input, textarea, select, option")) inner.remove();
    return copy.textContent.replace(/\s+/g, " ").trim();
  }

  function quote(value) {
    return '"' + value.replace(/\\/g, "\\\\").replace(/"/g, '\\"') + '"';
  }

  // Solo le etichette che anche Playwright collega al campo (get_by_label): <label for>, <label> intorno,
  // aria-label, aria-labelledby. Il risalire ai fratelli precedenti di Skyvern non c'è: prende testo qualunque.
  function getLabel(node) {
    if (node.id) {
      const lbl = document.querySelector("label[for=" + quote(node.id) + "]");
      if (lbl) return cleanText(lbl);
    }
    const parentLabel = node.closest("label");
    if (parentLabel) return cleanText(parentLabel);
    const ariaLabel = node.getAttribute("aria-label");
    if (ariaLabel) return ariaLabel.trim();
    const labelledBy = node.getAttribute("aria-labelledby");
    if (labelledBy) {
      const parts = labelledBy.split(/\s+/).map((id) => document.getElementById(id)).filter(Boolean);
      const text = parts.map(cleanText).join(" ").trim();
      if (text) return text;
    }
    return null;
  }

  // id stabili («email», «address--city») sì; casuali («ugy05», UUID) o di posizione («input-4») no.
  function isStableId(id) {
    if (!id) return false;
    if (/^[0-9a-f]{8}-[0-9a-f]{4}-/i.test(id)) return false;
    if (/^(input|field|element|item|ctrl|ctl|comp|widget)[-_]?\d+$/i.test(id)) return false;
    if (/^\d+$/.test(id)) return false;
    if (id.length < 12 && /^[a-zA-Z0-9_-]+$/.test(id) && !/[a-z]{3,}[A-Z]|[a-z]{3,}$|[A-Z][a-z]{3,}/.test(id)) {
      return false;
    }
    return true;
  }

  function buildSelector(node) {
    const tag = node.tagName.toLowerCase();
    const type = (node.getAttribute("type") || "").toLowerCase();
    const vis = type === "file" ? "" : ":visible";
    if (node.getAttribute("name")) return tag + "[name=" + quote(node.getAttribute("name")) + "]" + vis;
    const autoId = node.getAttribute("data-automation-id");
    if (autoId) return tag + "[data-automation-id=" + quote(autoId) + "]" + vis;
    if (node.id && isStableId(node.id)) return "#" + CSS.escape(node.id) + vis;
    if (type === "file" && document.querySelectorAll('input[type="file"]').length === 1) return 'input[type="file"]';
    return null;
  }

  const tag = el.tagName.toLowerCase();
  const role = (el.getAttribute("role") || "").toLowerCase();
  const type = (el.getAttribute("type") || "").toLowerCase();
  const isButton = tag === "a" || role === "button" || (tag === "button") ||
    (tag === "input" && ["button", "submit"].includes(type));
  if (!isButton) {
    const label = getLabel(el);
    if (label && label.length < MAX) out.push({ by: "label", value: label });
  }
  const css = buildSelector(el);
  if (css) out.push({ by: "css", value: css });
  if (isButton && tag !== "input") {
    const text = cleanText(el);
    if (text && text.length < MAX) out.push({ by: "text", value: text });
  }
  return out;
}

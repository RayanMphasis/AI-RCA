// Shared recommendation formatter (dashboard, RCA reports, RCA analysis).
(function () {
// Turns a flat recommendation string ("Root Cause Summary: ... Resolution Steps: 1. ... 2. ...
// Validation: - ... Prevention: - ...") into titled sections with bullet lists.
const RECOMMENDATION_HEADINGS = [
  "Root Cause Summary",
  "Root Cause",
  "Resolution Steps",
  "Remediation Steps",
  "Remediation Plan",
  "Action Items",
  "Validation",
  "Verification",
  "Prevention",
  "Preventive Measures",
];

function splitRecommendationItems(body) {
  const text = body.trim();
  if (!text) return [];
  // Numbered list: "1. foo 2. bar"
  if (/(?:^|\s)\d{1,2}\.\s+/.test(text)) {
    const items = text.split(/(?:^|\s+)\d{1,2}\.\s+/).map((s) => s.trim()).filter(Boolean);
    if (items.length > 1) return items;
  }
  // Dashed / bulleted list: "- foo - bar" (dash must be surrounded by spaces)
  if (/(?:^|\s)[-•*]\s+/.test(text)) {
    const items = text.split(/(?:^|\s+)[-•*]\s+/).map((s) => s.trim()).filter(Boolean);
    if (items.length > 1 || /^[-•*]\s/.test(text)) return items;
  }
  // Fall back to sentences
  return text.split(/(?<=[.!?]["”']?)\s+(?=[A-Z"“])/).map((s) => s.trim()).filter(Boolean);
}

function renderRecommendation(container, rawText) {
  if (!container) return;
  const text = String(rawText || "").replace(/\s+/g, " ").trim();
  container.replaceChildren();
  if (!text) return;

  const escaped = RECOMMENDATION_HEADINGS
    .map((h) => h.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"))
    .join("|");
  const headingRe = new RegExp(`(?:^|\\s)(${escaped})\\s*:`, "gi");

  const sections = [];
  let match;
  let lastIndex = 0;
  let currentTitle = null;
  while ((match = headingRe.exec(text)) !== null) {
    const before = text.slice(lastIndex, match.index);
    if (currentTitle !== null || before.trim()) sections.push({ title: currentTitle, body: before });
    currentTitle = match[1];
    lastIndex = headingRe.lastIndex;
  }
  sections.push({ title: currentTitle, body: text.slice(lastIndex) });

  sections.forEach(({ title, body }) => {
    const items = splitRecommendationItems(body);
    if (!title && !items.length) return;

    const section = document.createElement("div");
    section.className = "rec-section";

    if (title) {
      const h = document.createElement("h5");
      h.className = "rec-section-title";
      h.textContent = title.replace(/\b\w/g, (c) => c.toUpperCase());
      section.appendChild(h);
    }

    const ul = document.createElement("ul");
    ul.className = "rec-section-list";
    items.forEach((item) => {
      const li = document.createElement("li");
      li.textContent = item;
      ul.appendChild(li);
    });
    section.appendChild(ul);
    container.appendChild(section);
  });
}

// Returns safe HTML markup for use inside template strings.
function recommendationHtml(rawText, fallback) {
  const wrapper = document.createElement("div");
  renderRecommendation(wrapper, rawText);
  if (!wrapper.childNodes.length) wrapper.textContent = fallback || "No recommendation provided.";
  return `<div class="rec-body">${wrapper.innerHTML}</div>`;
}

window.renderRecommendation = renderRecommendation;
window.recommendationHtml = recommendationHtml;
})();

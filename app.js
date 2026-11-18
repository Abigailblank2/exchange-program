const data = window.EXCHANGE_DATA;
const STORE_KEY = "bgu-cs-exchange-v1";
const CAUTIONS = {
  "temple-university": "The options list puts Computer and Information Science under programs not allowed. That row is cut off at the end of the file.",
  "queen-s-university": "Computing and Information Science is listed as highly demanded, so registration is limited.",
  "university-of-groningen": "The options list limits this agreement to the Faculty of Arts.",
};

const state = {
  query: "",
  type: "",
  sort: "courses",
  selected: "all",
  showEmpty: false,
  showHidden: false,
  ratings: {},
  hidden: new Set(),
};

const els = {
  summary: document.getElementById("summary"),
  search: document.getElementById("search"),
  sort: document.getElementById("sort"),
  type: document.getElementById("type"),
  showEmpty: document.getElementById("show-empty"),
  showHidden: document.getElementById("show-hidden"),
  hiddenCount: document.getElementById("hidden-count"),
  tabs: document.getElementById("uni-tabs"),
  panel: document.getElementById("panel"),
  note: document.getElementById("match-note"),
  excludedSummary: document.getElementById("excluded-summary"),
  excluded: document.getElementById("excluded"),
};

function loadStore() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORE_KEY) || "{}");
    state.ratings = saved.ratings || {};
    state.hidden = new Set(saved.hidden || []);
  } catch {
    state.ratings = {};
    state.hidden = new Set();
  }
}

function saveStore() {
  localStorage.setItem(STORE_KEY, JSON.stringify({
    ratings: state.ratings,
    hidden: [...state.hidden],
  }));
}

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[ch]));
}

function courseMatches(course) {
  if (state.type === "__none" && course.type) return false;
  if (state.type && state.type !== "__none" && course.type !== state.type) return false;
  const query = state.query.trim().toLowerCase();
  if (!query) return true;
  return [course.title, course.code, course.department, course.instead, course.type, course.semester, course.approvedBy]
    .join(" ")
    .toLowerCase()
    .includes(query);
}

function universityNameMatches(uni) {
  const query = state.query.trim().toLowerCase();
  if (!query) return true;
  return [uni.name, uni.country, ...(uni.listedAs || [])].join(" ").toLowerCase().includes(query);
}

function visibleCourses(uni) {
  const query = state.query.trim().toLowerCase();
  const nameHit = query && universityNameMatches(uni);
  return uni.courses.filter((course) => {
    if (state.type === "__none" && course.type) return false;
    if (state.type && state.type !== "__none" && course.type !== state.type) return false;
    if (!query || nameHit) return true;
    return courseMatches(course);
  });
}

function listedUniversities() {
  return data.universities.filter((uni) => {
    const hidden = state.hidden.has(uni.id);
    if (hidden && !state.showHidden) return false;
    if (!uni.courses.length && !state.showEmpty) return false;
    const courses = visibleCourses(uni);
    if (state.query.trim() || state.type) return courses.length > 0;
    return true;
  });
}

function sortUniversities(list) {
  const copy = [...list];
  const byName = (a, b) => a.name.localeCompare(b.name);
  if (state.sort === "name") copy.sort(byName);
  else if (state.sort === "courses") copy.sort((a, b) => b.courses.length - a.courses.length || byName(a, b));
  else if (state.sort === "rating") {
    copy.sort((a, b) => (state.ratings[b.id] || 0) - (state.ratings[a.id] || 0) || byName(a, b));
  }
  return copy;
}

function starsHtml(id) {
  const rating = state.ratings[id] || 0;
  return `<div class="stars" role="group" aria-label="Rating">${[1, 2, 3, 4, 5].map((n) => `
    <button class="star${n <= rating ? " on" : ""}" type="button" data-rate="${id}" data-value="${n}" aria-label="${n} star${n > 1 ? "s" : ""}">${n <= rating ? "★" : "☆"}</button>`).join("")}
  </div>`;
}

function courseHtml(course) {
  const typeClass = course.type === "Mandatory Course" ? "mandatory"
    : course.type === "General Course" ? "general"
    : course.type ? "" : "plain";
  const typeLabel = course.type || "Type not recorded";
  const credits = [
    course.hostCredits ? `${esc(course.hostCredits)} host` : "",
    course.bguCredits ? `${esc(course.bguCredits)} at BGU` : "",
  ].filter(Boolean).join(" · ");
  const meta = [course.department, course.semester, course.approved ? `approved ${course.approved}` : "", course.approvedBy]
    .filter(Boolean)
    .join(" · ");
  return `<article class="course">
    <div class="course-code">${esc(course.code || "—")}</div>
    <div>
      <h3>${esc(course.title || "Untitled course")}</h3>
      <p class="course-meta">${esc(meta)}</p>
      ${course.instead ? `<p class="instead">Replaces at BGU: ${esc(course.instead)}</p>` : ""}
    </div>
    <div class="course-side">
      <div class="credits">${credits || "Credits not recorded"}</div>
      <span class="pill ${typeClass}">${esc(typeLabel)}</span>
    </div>
  </article>`;
}

function universityHtml(uni) {
  const courses = visibleCourses(uni);
  const hidden = state.hidden.has(uni.id);
  const aliases = (uni.listedAs || []).filter((name) => name !== uni.name);
  const aliasLine = aliases.length ? `In the course file as ${aliases.join("; ")}` : "";
  return `<section class="uni${hidden ? " is-hidden" : ""}" id="uni-${esc(uni.id)}">
    <div class="uni-head">
      <div>
        <p class="country">${esc(uni.country)}</p>
        <h2>${esc(uni.name)}</h2>
        ${aliasLine ? `<p class="aka">${esc(aliasLine)}</p>` : ""}
        <p class="uni-count">${courses.length} approved computer science course${courses.length === 1 ? "" : "s"}${courses.length !== uni.courses.length ? ` shown of ${uni.courses.length}` : ""}</p>
        ${CAUTIONS[uni.id] ? `<p class="aka">${esc(CAUTIONS[uni.id])}</p>` : ""}
      </div>
      <div class="actions">
        ${starsHtml(uni.id)}
        <button class="hide" type="button" data-hide="${esc(uni.id)}">${hidden ? "Unhide" : "Hide"}</button>
      </div>
    </div>
    <div class="courses">
      ${courses.length ? courses.map(courseHtml).join("") : `<p class="empty">No approved computer science courses in the course file.</p>`}
    </div>
  </section>`;
}

function renderSummary() {
  const matched = data.universities.reduce((sum, uni) => sum + uni.courses.length, 0);
  const withCourses = data.universities.filter((uni) => uni.courses.length).length;
  els.summary.textContent = `${matched} approved courses at ${withCourses} partner universities. ${data.universities.length - withCourses} other partners in the options list have no computer science courses in this file. Hide a university or rate it; that stays in this browser.`;
  els.note.textContent = data.note + " A course is listed only when its host university appears in that options file. Different spellings of the same school were kept together: TU Berlin with Technical University of Berlin, Politecnico di Torino with PoliTo, the three University of Seoul spellings, and Charles University Prague with its Czech name. University of Torino was left out because it is not Politecnico di Torino.";
  const excludedCount = data.excluded.reduce((sum, item) => sum + item.count, 0);
  els.excludedSummary.textContent = `${excludedCount} courses at ${data.excluded.length} universities were left out because those universities are not in the options file`;
  els.excluded.innerHTML = `<table class="excluded-table"><thead><tr><th>University in the course file</th><th>Country</th><th>Courses</th></tr></thead><tbody>
    ${data.excluded.map((item) => `<tr><td>${esc(item.name)}</td><td>${esc(item.country)}</td><td>${item.count}</td></tr>`).join("")}
  </tbody></table>`;
  els.hiddenCount.textContent = state.hidden.size ? `(${state.hidden.size})` : "";
}

function render() {
  const sidebar = document.querySelector(".sidebar");
  const sidebarScroll = sidebar ? sidebar.scrollTop : 0;
  const universities = sortUniversities(listedUniversities());
  if (state.selected !== "all" && !universities.some((uni) => uni.id === state.selected)) {
    state.selected = "all";
  }
  const allCount = universities.reduce((sum, uni) => sum + visibleCourses(uni).length, 0);
  const tabs = [`<button class="tab" type="button" role="tab" data-select="all" aria-selected="${state.selected === "all" ? "true" : "false"}">
      <span class="tab-name">All matches</span>
      <span class="tab-meta">Every listed course</span>
      <span class="tab-count">${allCount}</span>
    </button>`];

  for (const uni of universities) {
    const rating = state.ratings[uni.id] || 0;
    const shown = visibleCourses(uni).length;
    tabs.push(`<button class="tab${state.hidden.has(uni.id) ? " is-hidden" : ""}" type="button" role="tab" data-select="${esc(uni.id)}" aria-selected="${state.selected === uni.id ? "true" : "false"}">
      <span class="tab-name">${esc(uni.name)}</span>
      <span class="tab-meta">${esc(uni.country)}${rating ? ` · ${"★".repeat(rating)}` : ""}</span>
      <span class="tab-count">${shown}</span>
    </button>`);
  }
  els.tabs.innerHTML = tabs.join("");

  const selected = state.selected === "all" ? null : data.universities.find((uni) => uni.id === state.selected);
  const toShow = selected ? (universities.some((uni) => uni.id === selected.id) ? [selected] : []) : universities;
  els.panel.innerHTML = toShow.length
    ? toShow.map(universityHtml).join("")
    : `<p class="empty">Nothing matches. Clear the search, or turn on hidden universities and partners with no courses.</p>`;
  if (sidebar) sidebar.scrollTop = sidebarScroll;
  renderSummary();
}

function setRating(id, value) {
  const current = state.ratings[id] || 0;
  if (current === value) delete state.ratings[id];
  else state.ratings[id] = value;
  saveStore();
  render();
}

els.search.addEventListener("input", () => {
  state.query = els.search.value;
  render();
});
els.sort.addEventListener("change", () => {
  state.sort = els.sort.value;
  render();
});
els.type.addEventListener("change", () => {
  state.type = els.type.value;
  render();
});
els.showEmpty.addEventListener("change", () => {
  state.showEmpty = els.showEmpty.checked;
  render();
});
els.showHidden.addEventListener("change", () => {
  state.showHidden = els.showHidden.checked;
  render();
});

document.body.addEventListener("click", (event) => {
  const select = event.target.closest("[data-select]");
  if (select) {
    state.selected = select.dataset.select;
    render();
    return;
  }
  const hide = event.target.closest("[data-hide]");
  if (hide) {
    const id = hide.dataset.hide;
    if (state.hidden.has(id)) state.hidden.delete(id);
    else state.hidden.add(id);
    saveStore();
    render();
    return;
  }
  const rate = event.target.closest("[data-rate]");
  if (rate) setRating(rate.dataset.rate, Number(rate.dataset.value));
});

loadStore();
render();

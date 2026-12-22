const data = window.EXCHANGE_DATA;
const STORE_KEY = "bgu-cs-exchange-v1";
const CAUTIONS = {
  "temple-university": "The options list puts Computer and Information Science under programs not allowed.",
  "queen-s-university": "Computing and Information Science is listed as highly demanded, so registration is limited.",
  "university-of-groningen": "The options list limits this agreement to the Faculty of Arts.",
};
const TYPE_ORDER = ["Mandatory Course", "Elective Course", "General Course", ""];
const TYPE_LABEL = {
  "Mandatory Course": "Mandatory",
  "Elective Course": "Elective",
  "General Course": "General",
  "": "Type not recorded",
};

const state = {
  view: "browse",
  query: "",
  type: "",
  sort: "courses",
  selected: "all",
  showEmpty: false,
  showHidden: false,
  ratings: {},
  hidden: new Set(),
  picked: new Set(),
  notes: {},
  custom: [],
  adding: null,
  editing: null,
  draft: null,
  draftError: "",
};

const els = {
  summary: document.getElementById("summary"),
  search: document.getElementById("search"),
  sort: document.getElementById("sort"),
  type: document.getElementById("type"),
  tools: document.getElementById("tools"),
  showEmpty: document.getElementById("show-empty"),
  showHidden: document.getElementById("show-hidden"),
  hiddenCount: document.getElementById("hidden-count"),
  tabs: document.getElementById("uni-tabs"),
  panel: document.getElementById("panel"),
  browseView: document.getElementById("browse-view"),
  selectionView: document.getElementById("selection-view"),
  notes: document.getElementById("notes"),
  pickCount: document.getElementById("pick-count"),
  viewTabs: [...document.querySelectorAll("[data-view]")],
  note: document.getElementById("match-note"),
  excludedSummary: document.getElementById("excluded-summary"),
  excluded: document.getElementById("excluded"),
};

const courseIndex = new Map();
for (const uni of data.universities) uni.baseCourses = uni.courses.slice();

// Courses the user added are kept in the browser and merged into each university's list.
function customToCourse(record) {
  return {
    id: record.id,
    code: record.code || "",
    title: record.title,
    department: "",
    hostCredits: record.hostCredits || "",
    bguCredits: record.bguCredits || "",
    type: record.type || "",
    instead: record.instead || "",
    semester: record.semester || "",
    approved: "",
    approvedBy: "",
    custom: true,
  };
}

function applyCustom() {
  courseIndex.clear();
  for (const uni of data.universities) {
    const mine = state.custom
      .filter((record) => record.uniId === uni.id)
      .map(customToCourse)
      .reverse();
    uni.courses = [...mine, ...uni.baseCourses];
    for (const course of uni.courses) courseIndex.set(course.id, { course, uni });
  }
}

function validCustomRecord(record) {
  return record
    && typeof record.id === "string"
    && typeof record.title === "string"
    && record.title.trim()
    && data.universities.some((uni) => uni.id === record.uniId);
}

function loadStore() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORE_KEY) || "{}");
    state.ratings = saved.ratings || {};
    state.hidden = new Set(saved.hidden || []);
    state.picked = new Set(saved.picked || []);
    state.notes = saved.notes || {};
    state.custom = Array.isArray(saved.custom) ? saved.custom.filter(validCustomRecord) : [];
  } catch {
    state.ratings = {};
    state.hidden = new Set();
    state.picked = new Set();
    state.notes = {};
    state.custom = [];
  }
}

function saveStore() {
  localStorage.setItem(STORE_KEY, JSON.stringify({
    ratings: state.ratings,
    hidden: [...state.hidden],
    picked: [...state.picked],
    notes: state.notes,
    custom: state.custom,
  }));
}

const EMPTY_DRAFT = { title: "", code: "", semester: "", type: "", hostCredits: "", bguCredits: "", instead: "" };

function newCourseId() {
  return `custom-${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
}

function startAdding(uniId) {
  state.adding = uniId;
  state.editing = null;
  state.draft = { ...EMPTY_DRAFT };
  state.draftError = "";
}

function startEditing(courseId) {
  const record = state.custom.find((item) => item.id === courseId);
  if (!record) return;
  state.adding = record.uniId;
  state.editing = courseId;
  state.draft = { ...EMPTY_DRAFT, ...Object.fromEntries(Object.keys(EMPTY_DRAFT).map((key) => [key, record[key] || ""])) };
  state.draftError = "";
}

function closeForm() {
  state.adding = null;
  state.editing = null;
  state.draft = null;
  state.draftError = "";
}

function isCredit(text) {
  return !text || /^\d+([.,]\d+)?$/.test(text);
}

function saveDraft() {
  const draft = Object.fromEntries(Object.entries(state.draft).map(([key, value]) => [key, String(value).trim()]));
  if (!draft.title) {
    state.draftError = "Give the course a title.";
    return false;
  }
  if (!isCredit(draft.hostCredits) || !isCredit(draft.bguCredits)) {
    state.draftError = "Credits should be a number, like 6 or 4.5, or left empty.";
    return false;
  }
  draft.hostCredits = draft.hostCredits.replace(",", ".");
  draft.bguCredits = draft.bguCredits.replace(",", ".");
  if (state.editing) {
    const record = state.custom.find((item) => item.id === state.editing);
    if (record) Object.assign(record, draft);
  } else {
    state.custom.push({ id: newCourseId(), uniId: state.adding, ...draft, added: new Date().toISOString() });
  }
  saveStore();
  applyCustom();
  return true;
}

function deleteCustom(courseId) {
  const record = state.custom.find((item) => item.id === courseId);
  if (!record) return;
  if (!window.confirm(`Delete "${record.title}"? This removes it from your selection too.`)) return;
  state.custom = state.custom.filter((item) => item.id !== courseId);
  state.picked.delete(courseId);
  delete state.notes[courseId];
  if (state.editing === courseId) closeForm();
  saveStore();
  applyCustom();
  render();
}

function noteUrl(text) {
  const match = String(text || "").match(/(?:https?:\/\/|www\.)[^\s<>"']+/i);
  if (!match) return "";
  const raw = match[0].replace(/[.,;:)\]]+$/, "");
  return /^https?:\/\//i.test(raw) ? raw : `https://${raw}`;
}

function noteHtml(course) {
  const text = state.notes[course.id] || "";
  const url = noteUrl(text);
  return `<div class="note">
    <input class="note-input${text ? " has-text" : ""}" type="text" data-note="${esc(course.id)}" value="${esc(text)}" placeholder="Add a note or a link to the syllabus" aria-label="Note for ${esc(course.title)}" autocomplete="off">
    <a class="note-link" href="${esc(url)}" target="_blank" rel="noopener noreferrer"${url ? "" : " hidden"}>Open link</a>
  </div>`;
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
  return [course.title, course.code, course.previousCode, course.department, course.instead, course.type, course.semester, course.approvedBy, state.notes[course.id], (course.programs || []).join(" ")]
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

function pickedCountFor(uni) {
  let count = 0;
  for (const course of uni.courses) if (state.picked.has(course.id)) count += 1;
  return count;
}

function pickedTotal() {
  let count = 0;
  for (const id of state.picked) if (courseIndex.has(id)) count += 1;
  return count;
}

function pickedGroups() {
  const groups = new Map();
  for (const id of state.picked) {
    const hit = courseIndex.get(id);
    if (!hit) continue;
    if (!groups.has(hit.uni.id)) groups.set(hit.uni.id, { uni: hit.uni, courses: [] });
    groups.get(hit.uni.id).courses.push(hit.course);
  }
  const list = [...groups.values()];
  for (const group of list) {
    group.courses.sort((a, b) => a.title.localeCompare(b.title));
  }
  list.sort((a, b) => (state.ratings[b.uni.id] || 0) - (state.ratings[a.uni.id] || 0) || a.uni.name.localeCompare(b.uni.name));
  return list;
}

function bguCreditValue(course) {
  const text = String(course.bguCredits || "").trim();
  if (!/^\d+(\.\d+)?$/.test(text)) return null;
  const value = Number(text);
  return value > 0 && value <= 20 ? value : null;
}

function sumCredits(courses) {
  let total = 0;
  let missing = 0;
  for (const course of courses) {
    const value = bguCreditValue(course);
    if (value === null) missing += 1;
    else total += value;
  }
  return { total: Math.round(total * 100) / 100, missing };
}

function creditText({ total, missing }) {
  const label = `${total} BGU credit${total === 1 ? "" : "s"}`;
  return missing ? `${label} (${missing} not recorded)` : label;
}

function starsHtml(id) {
  const rating = state.ratings[id] || 0;
  return `<div class="stars" role="group" aria-label="Rating">${[1, 2, 3, 4, 5].map((n) => `
    <button class="star${n <= rating ? " on" : ""}" type="button" data-rate="${id}" data-value="${n}" aria-label="${n} star${n > 1 ? "s" : ""}">${n <= rating ? "★" : "☆"}</button>`).join("")}
  </div>`;
}

function programsHtml(course) {
  if (!course.programs || !course.programs.length) return "";
  const chips = course.programs.map((name) => `<span class="chip">${esc(name)}</span>`).join("");
  const link = course.programsUrl
    ? `<a class="guide-link" href="${esc(course.programsUrl)}" target="_blank" rel="noopener noreferrer">PoliTo course page</a>`
    : "";
  const year = course.programsYear ? ` (${esc(course.programsYear)})` : "";
  const note = course.programsNote ? `<p class="programs-note">${esc(course.programsNote)}</p>` : "";
  return `<div class="programs"><span class="programs-label">Taught in${year}</span>${chips}${link}</div>${note}`;
}

function codeHtml(course) {
  const code = esc(course.code || "—");
  const shown = course.codeUrl
    ? `<a class="code-link" href="${esc(course.codeUrl)}" target="_blank" rel="noopener noreferrer" title="Open in the university's course catalogue${course.codeProgramme ? ` (${esc(course.codeProgramme)})` : ""}">${code}</a>`
    : code;
  const old = course.previousCode ? `<span class="old-code" title="The code in the BGU approved list">was ${esc(course.previousCode)}</span>` : "";
  return `${shown}${old}`;
}

function codeNoteHtml(course) {
  return course.codeNote ? `<p class="programs-note">${esc(course.codeNote)}</p>` : "";
}

function optionsHtml(options, current) {
  return options.map(([value, label]) => `<option value="${esc(value)}"${value === current ? " selected" : ""}>${esc(label)}</option>`).join("");
}

function formHtml(uni) {
  const draft = state.draft || EMPTY_DRAFT;
  const editing = Boolean(state.editing);
  const field = (key, label, extra = "") => `<label class="field${extra}">
      <span>${label}</span>
      <input type="text" data-draft="${key}" value="${esc(draft[key])}" autocomplete="off"${key === "hostCredits" || key === "bguCredits" ? ' inputmode="decimal"' : ""}>
    </label>`;
  return `<form class="add-form" data-course-form novalidate>
    <h3>${editing ? "Edit your course" : `Add a course at ${esc(uni.name)}`}</h3>
    <p class="form-hint">Courses you add stay in this browser and are not part of BGU's approved list, so confirm them with BGU before you apply.</p>
    <div class="form-grid">
      ${field("title", "Course title *", " wide")}
      ${field("code", "Course code")}
      <label class="field">
        <span>Semester</span>
        <select data-draft="semester">${optionsHtml([["", "Not set"], ["Fall", "Fall"], ["Spring", "Spring"], ["Other", "Other"]], draft.semester)}</select>
      </label>
      <label class="field">
        <span>Course type</span>
        <select data-draft="type">${optionsHtml([["", "Not set"], ["Mandatory Course", "Mandatory"], ["Elective Course", "Elective"], ["General Course", "General"]], draft.type)}</select>
      </label>
      ${field("hostCredits", "Credits at host")}
      ${field("bguCredits", "Credits at BGU")}
      ${field("instead", "Replaces at BGU", " wide")}
    </div>
    ${state.draftError ? `<p class="form-error" role="alert">${esc(state.draftError)}</p>` : ""}
    <div class="form-actions">
      <button class="primary" type="submit">${editing ? "Save changes" : "Add course"}</button>
      <button class="ghost" type="button" data-cancel-form>Cancel</button>
    </div>
  </form>`;
}

function courseHtml(course, mode) {
  const typeClass = course.type === "Mandatory Course" ? "mandatory"
    : course.type === "General Course" ? "general"
    : course.type ? "" : "plain";
  const typeLabel = course.type || "Type not recorded";
  const credits = [
    course.hostCredits ? `${esc(course.hostCredits)} host` : "",
    course.bguCredits ? `${esc(course.bguCredits)} at BGU` : "",
  ].filter(Boolean).join(" · ");
  const meta = (course.custom
    ? ["Added by you", course.semester]
    : [course.department, course.semester, course.approved ? `approved ${course.approved}` : "", course.approvedBy])
    .filter(Boolean)
    .join(" · ");
  const ownTools = course.custom && mode !== "picked"
    ? `<div class="own-tools">
        <button class="mini" type="button" data-edit-course="${esc(course.id)}">Edit</button>
        <button class="mini danger" type="button" data-delete-course="${esc(course.id)}">Delete</button>
      </div>`
    : "";
  const picked = state.picked.has(course.id);
  const control = mode === "picked"
    ? `<button class="remove" type="button" data-pick="${esc(course.id)}" aria-label="Remove ${esc(course.title)} from my selection">Remove</button>`
    : `<label class="pick" title="${picked ? "Remove from my selection" : "Add to my selection"}">
        <input type="checkbox" data-pick="${esc(course.id)}"${picked ? " checked" : ""}>
        <span class="sr">Select ${esc(course.title)}</span>
      </label>`;
  return `<article class="course${picked && mode !== "picked" ? " is-picked" : ""}${mode === "picked" ? " in-selection" : ""}${course.custom ? " is-custom" : ""}">
    ${control}
    <div class="course-code">${codeHtml(course)}</div>
    <div>
      <h3>${esc(course.title || "Untitled course")}</h3>
      <p class="course-meta">${esc(meta)}</p>
      ${course.instead ? `<p class="instead">Replaces at BGU: ${esc(course.instead)}</p>` : ""}
      ${codeNoteHtml(course)}
      ${programsHtml(course)}
      ${noteHtml(course)}
    </div>
    <div class="course-side">
      <div class="credits">${credits || "Credits not recorded"}</div>
      <span class="pill ${typeClass}">${esc(typeLabel)}</span>
      ${ownTools}
    </div>
  </article>`;
}

function universityHtml(uni) {
  const courses = visibleCourses(uni);
  const hidden = state.hidden.has(uni.id);
  const aliases = (uni.listedAs || []).filter((name) => name !== uni.name);
  const aliasLine = aliases.length ? `In the course file as ${aliases.join("; ")}` : "";
  const pickedHere = pickedCountFor(uni);
  const approvedShown = courses.filter((course) => !course.custom).length;
  const ownShown = courses.length - approvedShown;
  const ownTotal = uni.courses.length - uni.baseCourses.length;
  const formOpen = state.adding === uni.id;
  return `<section class="uni${hidden ? " is-hidden" : ""}" id="uni-${esc(uni.id)}">
    <div class="uni-head">
      <div>
        <p class="country">${esc(uni.country)}</p>
        <h2>${esc(uni.name)}</h2>
        ${aliasLine ? `<p class="aka">${esc(aliasLine)}</p>` : ""}
        <p class="uni-count">${approvedShown} approved computer science course${approvedShown === 1 ? "" : "s"}${approvedShown !== uni.baseCourses.length ? ` shown of ${uni.baseCourses.length}` : ""}${ownTotal ? ` · ${ownShown}${ownShown !== ownTotal ? ` of ${ownTotal}` : ""} added by you` : ""}${pickedHere ? ` · <strong class="picked-note">${pickedHere} selected</strong>` : ""}</p>
        ${CAUTIONS[uni.id] ? `<p class="aka">${esc(CAUTIONS[uni.id])}</p>` : ""}
      </div>
      <div class="actions">
        ${starsHtml(uni.id)}
        <div class="action-row">
          <button class="add-course" type="button" data-add="${esc(uni.id)}"${formOpen && !state.editing ? " hidden" : ""}>+ Add a course</button>
          <button class="hide" type="button" data-hide="${esc(uni.id)}">${hidden ? "Unhide" : "Hide"}</button>
        </div>
      </div>
    </div>
    ${formOpen ? formHtml(uni) : ""}
    <div class="courses">
      ${courses.length ? courses.map((course) => courseHtml(course, "browse")).join("") : `<p class="empty">${uni.courses.length ? "No courses match the current search or filter." : "No approved computer science courses in the course file. You can add one yourself."}</p>`}
    </div>
  </section>`;
}

function selectionHtml() {
  const groups = pickedGroups();
  const total = groups.reduce((sum, group) => sum + group.courses.length, 0);
  if (!total) {
    return `<div class="selection-empty">
      <h2>No courses selected yet</h2>
      <p>Tick the box next to a course while browsing and it will show up here, grouped by university.</p>
      <button class="primary" type="button" data-view="browse">Browse courses</button>
    </div>`;
  }
  const credits = sumCredits(groups.flatMap((group) => group.courses));
  const head = `<div class="selection-head">
    <div>
      <h2>My selection</h2>
      <p class="selection-sum">${total} course${total === 1 ? "" : "s"} at ${groups.length} universit${groups.length === 1 ? "y" : "ies"} · ${esc(creditText(credits))}</p>
    </div>
    <button class="clear" type="button" data-clear>Clear all</button>
  </div>`;
  const cards = groups.map(({ uni, courses }) => {
    const sections = TYPE_ORDER.map((type) => {
      const items = courses.filter((course) => (course.type || "") === type);
      if (!items.length) return "";
      return `<div class="type-group">
        <h4 class="type-head">${esc(TYPE_LABEL[type])} <span>${items.length}</span></h4>
        ${items.map((course) => courseHtml(course, "picked")).join("")}
      </div>`;
    }).join("");
    return `<section class="uni">
      <div class="uni-head">
        <div>
          <p class="country">${esc(uni.country)}</p>
          <h2>${esc(uni.name)}</h2>
          <p class="uni-count">${courses.length} course${courses.length === 1 ? "" : "s"} · ${esc(creditText(sumCredits(courses)))}</p>
          ${CAUTIONS[uni.id] ? `<p class="aka">${esc(CAUTIONS[uni.id])}</p>` : ""}
        </div>
        <div class="actions">
          ${starsHtml(uni.id)}
          <button class="jump" type="button" data-open="${esc(uni.id)}">See all courses</button>
        </div>
      </div>
      ${sections}
    </section>`;
  }).join("");
  return head + cards;
}

function renderSummary() {
  const matched = data.universities.reduce((sum, uni) => sum + uni.baseCourses.length, 0);
  const withCourses = data.universities.filter((uni) => uni.baseCourses.length).length;
  const own = state.custom.length;
  els.summary.textContent = `${matched} approved courses at ${withCourses} partner universities. ${data.universities.length - withCourses} other partners in the options list have no computer science courses in this file. Tick the courses you want to apply for and review them in My selection. You can also add a course to any university${own ? ` (you have added ${own})` : ""}. Your picks, ratings, hidden universities and added courses stay in this browser.`;
  els.note.textContent = data.note + " Different spellings of the same school were kept together: TU Berlin with Technical University of Berlin, Politecnico di Torino with PoliTo, the three University of Seoul spellings, and Charles University Prague with its Czech name. University of Torino was left out because it is not Politecnico di Torino.";
  const excludedCount = data.excluded.reduce((sum, item) => sum + item.count, 0);
  els.excludedSummary.textContent = `${excludedCount} courses at ${data.excluded.length} universities were left out because those universities are not in the options file`;
  els.excluded.innerHTML = `<table class="excluded-table"><thead><tr><th>University in the course file</th><th>Country</th><th>Courses</th></tr></thead><tbody>
    ${data.excluded.map((item) => `<tr><td>${esc(item.name)}</td><td>${esc(item.country)}</td><td>${item.count}</td></tr>`).join("")}
  </tbody></table>`;
  els.hiddenCount.textContent = state.hidden.size ? `(${state.hidden.size})` : "";
}

function renderViews() {
  const browsing = state.view === "browse";
  els.browseView.hidden = !browsing;
  els.tools.hidden = !browsing;
  els.notes.hidden = !browsing;
  els.selectionView.hidden = browsing;
  for (const tab of els.viewTabs) {
    if (tab.classList.contains("view-tab")) tab.setAttribute("aria-selected", String(tab.dataset.view === state.view));
  }
  els.pickCount.textContent = pickedTotal();
  els.pickCount.classList.toggle("has-items", pickedTotal() > 0);
}

function render() {
  const focused = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.pick : null;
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
    const pickedHere = pickedCountFor(uni);
    tabs.push(`<button class="tab${state.hidden.has(uni.id) ? " is-hidden" : ""}" type="button" role="tab" data-select="${esc(uni.id)}" aria-selected="${state.selected === uni.id ? "true" : "false"}">
      <span class="tab-name">${esc(uni.name)}</span>
      <span class="tab-meta">${esc(uni.country)}${rating ? ` · ${"★".repeat(rating)}` : ""}${pickedHere ? ` · ${pickedHere} picked` : ""}</span>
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

  els.selectionView.innerHTML = selectionHtml();
  renderViews();
  renderSummary();

  if (focused) {
    const again = document.querySelector(`input[data-pick="${CSS.escape(focused)}"]`);
    if (again) again.focus({ preventScroll: true });
  }
}

function setView(view) {
  state.view = view;
  render();
  window.scrollTo({ top: 0 });
}

function togglePick(id) {
  if (state.picked.has(id)) state.picked.delete(id);
  else state.picked.add(id);
  saveStore();
  render();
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

document.body.addEventListener("input", (event) => {
  const input = event.target.closest("[data-note]");
  if (!input) return;
  const id = input.dataset.note;
  const text = input.value;
  if (text.trim()) state.notes[id] = text;
  else delete state.notes[id];
  saveStore();
  // The same course can be on screen twice (browse and selection), so keep every copy in step without re-rendering.
  const url = noteUrl(text);
  for (const other of document.querySelectorAll("[data-note]")) {
    if (other.dataset.note !== id) continue;
    if (other !== input) other.value = text;
    other.classList.toggle("has-text", Boolean(text.trim()));
    const link = other.parentElement.querySelector(".note-link");
    link.hidden = !url;
    if (url) link.href = url;
  }
});

function focusForm() {
  const input = document.querySelector('[data-draft="title"]');
  if (!input) return;
  input.focus({ preventScroll: true });
  if (typeof input.scrollIntoView === "function") input.scrollIntoView({ block: "center", behavior: "smooth" });
}

// Keep what is typed in the form so a re-render (for example ticking a course) does not lose it.
function onDraftInput(event) {
  const field = event.target.closest("[data-draft]");
  if (!field || !state.draft) return;
  state.draft[field.dataset.draft] = field.value;
  if (state.draftError) {
    state.draftError = "";
    const error = document.querySelector(".form-error");
    if (error) error.remove();
  }
}
document.body.addEventListener("input", onDraftInput);
document.body.addEventListener("change", onDraftInput);

document.body.addEventListener("submit", (event) => {
  if (!event.target.closest("[data-course-form]")) return;
  event.preventDefault();
  if (saveDraft()) closeForm();
  render();
  if (state.draftError) focusForm();
});

document.body.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && event.target.closest && event.target.closest("[data-course-form]")) {
    closeForm();
    render();
  }
});

document.body.addEventListener("click", (event) => {
  const add = event.target.closest("[data-add]");
  if (add) {
    startAdding(add.dataset.add);
    render();
    focusForm();
    return;
  }
  const edit = event.target.closest("[data-edit-course]");
  if (edit) {
    startEditing(edit.dataset.editCourse);
    render();
    focusForm();
    return;
  }
  const del = event.target.closest("[data-delete-course]");
  if (del) {
    deleteCustom(del.dataset.deleteCourse);
    return;
  }
  if (event.target.closest("[data-cancel-form]")) {
    closeForm();
    render();
    return;
  }
  const view = event.target.closest("[data-view]");
  if (view) {
    setView(view.dataset.view);
    return;
  }
  const pick = event.target.closest("[data-pick]");
  if (pick) {
    event.preventDefault();
    togglePick(pick.dataset.pick);
    return;
  }
  if (event.target.closest("[data-clear]")) {
    const count = pickedTotal();
    if (count && window.confirm(`Remove all ${count} selected course${count === 1 ? "" : "s"}?`)) {
      state.picked.clear();
      saveStore();
      render();
    }
    return;
  }
  const open = event.target.closest("[data-open]");
  if (open) {
    state.selected = open.dataset.open;
    if (state.hidden.has(state.selected)) {
      state.showHidden = true;
      els.showHidden.checked = true;
    }
    state.query = "";
    state.type = "";
    els.search.value = "";
    els.type.value = "";
    setView("browse");
    return;
  }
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
applyCustom();
render();

/* ═══════════════════════════════════════════════════════════════
   Grammar — App logic
   ═══════════════════════════════════════════════════════════════ */

let currentUser = null;
const lessonState = {
  lesson: null,
  exercises: [],
  idx: 0,
  correct: 0,
  heartsLost: 0,
  total: 0,
  exerciseStart: 0,
  selection: null,   // opción elegida / chips de word-bank
  lastStreak: 0,
};

// ── Helpers ─────────────────────────────────────────────
const $ = (id) => document.getElementById(id);
function escapeHtml(t) {
  const d = document.createElement('div');
  d.textContent = t == null ? '' : String(t);
  return d.innerHTML;
}
function showScreen(name) {
  document.querySelectorAll('.screen').forEach((s) => s.classList.remove('active'));
  const el = $('screen-' + name);
  if (el) el.classList.add('active');
}
function setNav(tab) {
  document.querySelectorAll('.nav-btn').forEach((b) => b.classList.toggle('active', b.dataset.tab === tab));
}

// ── Login ───────────────────────────────────────────────
async function handleLogin() {
  const username = $('login-username').value.trim();
  const errEl = $('login-error');
  errEl.textContent = '';
  if (username.length < 2) {
    errEl.textContent = 'El nombre debe tener al menos 2 caracteres';
    return;
  }
  const targetLang = $('login-target-lang').value;
  $('login-btn').disabled = true;
  $('login-btn').textContent = 'Entrando…';
  try {
    let res;
    try {
      res = await apiAuth.login(username);
    } catch (e) {
      if (e.message && /not found/i.test(e.message)) {
        res = await apiAuth.register(username, targetLang);
      } else {
        throw e;
      }
    }
    currentUser = res.user || { username };
    await loadDashboard();
  } catch (e) {
    errEl.textContent = e.message || 'Error de conexión';
  } finally {
    $('login-btn').disabled = false;
    $('login-btn').textContent = 'Comenzar';
  }
}

$('login-username').addEventListener('keydown', (e) => {
  if (e.key === 'Enter') handleLogin();
});

// ── Dashboard ───────────────────────────────────────────
async function loadDashboard() {
  try {
    const stats = await apiContent.stats();
    const u = stats.user || {};
    currentUser = u;
    $('dash-level').textContent = 'Lv ' + (u.level || 1);
    $('dash-xp').textContent = u.xp || 0;
    $('dash-hearts').textContent = u.hearts || 5;
    $('dash-streak').textContent = u.streak_days || 0;
    $('profile-name').textContent = u.display_name || u.username || 'Usuario';
    $('profile-avatar').textContent = '👤';
    $('profile-level').textContent = 'Nivel ' + (u.level || 1);
    renderProfileStats(stats);
  } catch (e) {
    // sesión expirada → login
    showScreen('login');
    return;
  }
  showScreen('dashboard');
  setNav('tree');
  await renderTree();
}

async function renderTree() {
  const treeEl = $('skill-tree');
  treeEl.innerHTML = '<div class="empty-state">Cargando unidades…</div>';
  try {
    const { units } = await apiContent.units();
    if (!units || !units.length) {
      treeEl.innerHTML = '<div class="empty-state">Aún no hay unidades disponibles.</div>';
      return;
    }
    treeEl.innerHTML = '';
    for (const unit of units) {
      const section = document.createElement('div');
      section.className = 'tree-section';
      section.innerHTML =
        '<div class="tree-unit-head">' +
        '<span class="tree-unit-icon">' + escapeHtml(unit.icon || '📘') + '</span>' +
        '<div><div class="tree-unit-name">' + escapeHtml(unit.name) + '</div>' +
        '<div class="tree-unit-desc">' + escapeHtml(unit.description || '') + '</div></div></div>' +
        '<div class="tree-lessons" id="lessons-' + unit.id + '"></div>';
      treeEl.appendChild(section);
      const listEl = section.querySelector('.tree-lessons');
      listEl.innerHTML = '<div class="empty-state">Cargando lecciones…</div>';
      try {
        const { lessons } = await apiContent.unitLessons(unit.id);
        listEl.innerHTML = '';
        (lessons || []).forEach((l, i) => {
          const btn = document.createElement('button');
          btn.className = 'lesson-node';
          btn.innerHTML =
            '<span class="ln-index">' + String(i + 1).padStart(2, '0') + '</span>' +
            '<span class="ln-name">' + escapeHtml(l.title || ('Lección ' + (i + 1))) + '</span>' +
            '<span class="ln-arrow">→</span>';
          btn.onclick = () => startLesson(l.id);
          listEl.appendChild(btn);
        });
        if (!lessons || !lessons.length) {
          listEl.innerHTML = '<div class="empty-state">Sin lecciones para tu par de idiomas.</div>';
        }
      } catch (e) {
        listEl.innerHTML = '<div class="empty-state">Error: ' + escapeHtml(e.message) + '</div>';
      }
    }
  } catch (e) {
    treeEl.innerHTML = '<div class="empty-state">Error al cargar unidades: ' + escapeHtml(e.message) + '</div>';
  }
}

// ── Tabs ────────────────────────────────────────────────
function showTab(tab) {
  showScreen('dashboard');
  setNav(tab);
  if (tab === 'tree') renderTree();
  else if (tab === 'practice') renderPractice();
  else if (tab === 'profile') loadProfile();
}

// ── Practice (SRS vocab) ────────────────────────────────
async function renderPractice() {
  const el = $('skill-tree');
  el.innerHTML =
    '<div class="tree-section">' +
    '<div class="tree-unit-name" style="margin-bottom:20px">Practicar vocabulario</div>' +
    '<div class="practice-add">' +
    '<input id="pv-word" placeholder="Palabra (ej: こんにちは)">' +
    '<input id="pv-trans" placeholder="Traducción (ej: hola)">' +
    '<button onclick="addVocab()">Añadir</button>' +
    '</div>' +
    '<div class="empty-state">Cargando repaso…</div>' +
    '</div>';
  try {
    const { vocab } = await apiVocab.review();
    const listEl = el.querySelector('.tree-section');
    listEl.querySelector('.empty-state').remove();
    if (!vocab || !vocab.length) {
      listEl.innerHTML += '<div class="empty-state">Sin palabras en repaso. Añade algunas.</div>';
      return;
    }
    vocab.forEach((v) => {
      const item = document.createElement('div');
      item.className = 'vocab-item';
      item.innerHTML =
        '<span class="vw">' + escapeHtml(v.word) + '</span>' +
        '<span class="vt">' + escapeHtml(v.translation || '') + '</span>' +
        '<button onclick="markVocab(' + v.id + ',true)">✓ Lo sé</button>' +
        '<button onclick="markVocab(' + v.id + ',false)">✗ Repasar</button>';
      listEl.appendChild(item);
    });
  } catch (e) {
    el.querySelector('.empty-state').textContent = 'Error: ' + e.message;
  }
}

async function addVocab() {
  const word = $('pv-word').value.trim();
  const trans = $('pv-trans').value.trim();
  if (!word || !trans) return;
  try {
    await apiVocab.add(word, trans);
    $('pv-word').value = '';
    $('pv-trans').value = '';
    renderPractice();
  } catch (e) { alert(e.message); }
}

async function markVocab(id, correct) {
  try {
    await apiVocab.update(id, correct);
    renderPractice();
  } catch (e) { alert(e.message); }
}

// ── Profile ─────────────────────────────────────────────
async function loadProfile() {
  showScreen('profile');
  try {
    const stats = await apiContent.stats();
    renderProfileStats(stats);
    const { leaderboard } = await apiVocab.leaderboard();
    const lbEl = $('profile-leaderboard');
    lbEl.innerHTML = '<div class="profile-section-title">Clasificación</div>';
    (leaderboard || []).forEach((u, i) => {
      const row = document.createElement('div');
      row.className = 'leaderboard-row';
      row.innerHTML =
        '<span class="lb-rank">' + (i + 1) + '</span>' +
        '<span class="lb-name">' + escapeHtml(u.display_name || u.username) + '</span>' +
        '<span class="lb-level">Lv ' + (u.level || 1) + '</span>' +
        '<span class="lb-xp">' + (u.xp || 0) + ' XP</span>';
      lbEl.appendChild(row);
    });
  } catch (e) {
    showScreen('dashboard');
  }
}

function renderProfileStats(stats) {
  const el = $('profile-stats');
  el.innerHTML =
    '<div class="stat"><span class="stat-value">' + (stats.accuracy ?? 0) + '%</span><span class="stat-label">Precisión</span></div>' +
    '<div class="stat"><span class="stat-value">' + (stats.lessons_completed ?? 0) + '</span><span class="stat-label">Lecciones</span></div>' +
    '<div class="stat"><span class="stat-value">' + (stats.vocabulary_count ?? 0) + '</span><span class="stat-label">Palabras</span></div>' +
    '<div class="stat"><span class="stat-value">' + (stats.weekly_practice ?? 0) + '</span><span class="stat-label">Práctica/semana</span></div>';
}

async function handleLogout() {
  try { await apiAuth.logout(); } catch (e) {}
  currentUser = null;
  $('login-username').value = '';
  $('login-error').textContent = '';
  showScreen('login');
  $('login-username').focus();
}

// ── Lesson flow ─────────────────────────────────────────
async function startLesson(lessonId) {
  try {
    const { lesson, exercises } = await apiContent.lesson(lessonId);
    lessonState.lesson = lesson;
    lessonState.exercises = exercises || [];
    lessonState.idx = 0;
    lessonState.correct = 0;
    lessonState.heartsLost = 0;
    lessonState.total = lessonState.exercises.length;
    lessonState.lastStreak = 0;
    $('lesson-hearts').textContent = '❤️ ' + (currentUser ? currentUser.hearts : 5);
    showScreen('lesson');
    if (!lessonState.total) {
      $('exercise-area').innerHTML = '<div class="empty-state">Esta lección no tiene ejercicios.</div>';
      $('check-btn').classList.add('hidden');
      $('continue-btn').classList.remove('hidden');
      return;
    }
    renderExercise();
  } catch (e) {
    alert(e.message);
  }
}

function renderExercise() {
  const ex = lessonState.exercises[lessonState.idx];
  const progress = (lessonState.idx / lessonState.total) * 100;
  $('lesson-progress-fill').style.width = progress + '%';
  lessonState.exerciseStart = Date.now();
  lessonState.selection = null;

  const area = $('exercise-area');
  const type = ex.exercise_type || 'fill_blank';
  const typeLabel = {
    multiple_choice: 'Elección múltiple',
    fill_blank: 'Completa el espacio',
    translate: 'Traducción',
    word_bank: 'Ordena las palabras',
    listening: 'Escucha y escribe',
  }[type] || 'Ejercicio';

  let body = '';
  if (type === 'multiple_choice') {
    let options = [];
    try { options = JSON.parse(ex.options || '[]'); } catch (e) {}
    body = '<div class="exercise-type-label">' + typeLabel + '</div>' +
      '<div class="exercise-question">' + escapeHtml(ex.question) + '</div>' +
      options.map((o, i) =>
        '<button class="option-btn" data-opt="' + i + '" onclick="selectOption(this)">' + escapeHtml(o) + '</button>'
      ).join('');
  } else if (type === 'word_bank') {
    let options = [];
    try { options = JSON.parse(ex.options || '[]'); } catch (e) {}
    body = '<div class="exercise-type-label">' + typeLabel + '</div>' +
      '<div class="exercise-question">' + escapeHtml(ex.question) + '</div>' +
      '<div class="word-bank-answer" id="wb-answer"></div>' +
      '<div class="word-bank">' +
      options.map((o, i) =>
        '<button class="word-chip" data-w="' + i + '" onclick="toggleChip(this)">' + escapeHtml(o) + '</button>'
      ).join('') +
      '</div>';
  } else if (type === 'listening' && ex.audio_text) {
    body = '<div class="exercise-type-label">' + typeLabel + '</div>' +
      '<div class="exercise-question">' + escapeHtml(ex.question) + '</div>' +
      '<button class="option-btn" onclick="playListening()">🔊 Reproducir audio</button>' +
      '<input class="exercise-input" id="ex-answer" placeholder="Escribe lo que escuchaste…">';
  } else {
    body = '<div class="exercise-type-label">' + typeLabel + '</div>' +
      '<div class="exercise-question">' + escapeHtml(ex.question) + '</div>' +
      '<input class="exercise-input" id="ex-answer" placeholder="Escribe tu respuesta…" autocomplete="off">';
  }

  area.innerHTML = body;
  $('exercise-feedback').textContent = '';
  $('exercise-feedback').className = 'exercise-feedback';
  $('check-btn').disabled = false;
  $('check-btn').classList.remove('hidden');
  $('continue-btn').classList.add('hidden');
  const input = $('ex-answer');
  if (input) { input.focus(); input.addEventListener('keydown', (e) => { if (e.key === 'Enter') checkAnswer(); }); }
}

function playListening() {
  const ex = lessonState.exercises[lessonState.idx];
  if (!ex || !ex.audio_text) return;
  if ('speechSynthesis' in window) {
    const u = new SpeechSynthesisUtterance(ex.audio_text);
    u.lang = 'ja-JP';
    speechSynthesis.cancel();
    speechSynthesis.speak(u);
  }
}

function selectOption(btn) {
  const area = $('exercise-area');
  area.querySelectorAll('.option-btn').forEach((b) => b.classList.remove('selected'));
  btn.classList.add('selected');
  lessonState.selection = btn.textContent;
}

function toggleChip(btn) {
  const answerEl = $('wb-answer');
  if (btn.classList.contains('selected')) {
    btn.classList.remove('selected');
    const chip = answerEl.querySelector('[data-w="' + btn.dataset.w + '"]');
    if (chip) chip.remove();
  } else {
    btn.classList.add('selected');
    const chip = document.createElement('span');
    chip.className = 'chip';
    chip.dataset.w = btn.dataset.w;
    chip.textContent = btn.textContent;
    chip.onclick = () => { btn.classList.remove('selected'); chip.remove(); };
    answerEl.appendChild(chip);
  }
}

async function checkAnswer() {
  const ex = lessonState.exercises[lessonState.idx];
  if (!ex) return;
  const type = ex.exercise_type || 'fill_blank';
  let answer = '';
  if (type === 'multiple_choice') {
    answer = lessonState.selection || '';
  } else if (type === 'word_bank') {
    answer = Array.from($('wb-answer').querySelectorAll('.chip')).map((c) => c.textContent).join(' ');
  } else {
    const input = $('ex-answer');
    answer = input ? input.value.trim() : '';
  }
  if (!answer) return;

  $('check-btn').disabled = true;
  const timeSpent = Date.now() - lessonState.exerciseStart;
  try {
    const res = await apiContent.submit(ex.id, answer, timeSpent);
    const fb = $('exercise-feedback');
    const correct = !!res.correct;
    if (correct) {
      lessonState.correct++;
      fb.className = 'exercise-feedback ok';
      fb.textContent = '✓ Correcto. ' + (res.explanation || '');
    } else {
      lessonState.heartsLost++;
      fb.className = 'exercise-feedback err';
      fb.textContent = '✗ ' + (res.explanation || ('La respuesta era: ' + (res.correct_answer || '')));
      // marcar opciones incorrectas
      if (type === 'multiple_choice') {
        $('exercise-area').querySelectorAll('.option-btn').forEach((b) => {
          if (b.textContent === (res.correct_answer || '')) b.classList.add('correct');
          if (b.classList.contains('selected')) b.classList.add('wrong');
        });
      }
      if (res.no_hearts) {
        fb.textContent = '✗ Sin corazones. Recarga corazones en tu perfil.';
      }
    }
    lessonState.lastStreak = res.streak || 0;
    if (typeof res.hearts === 'number') {
      $('lesson-hearts').textContent = '❤️ ' + res.hearts;
      if (currentUser) currentUser.hearts = res.hearts;
    }
    $('continue-btn').classList.remove('hidden');
  } catch (e) {
    const fb = $('exercise-feedback');
    fb.className = 'exercise-feedback err';
    fb.textContent = e.message || 'Error de conexión';
    $('check-btn').disabled = false;
  }
}

async function nextExercise() {
  lessonState.idx++;
  if (lessonState.idx < lessonState.total) {
    renderExercise();
    return;
  }
  // lección completada
  try {
    await apiContent.completeLesson(lessonState.lesson.id, lessonState.correct, lessonState.heartsLost);
  } catch (e) {}
  const xpGained = lessonState.correct * 10 + (lessonState.lesson.xp_reward || 0);
  const accuracy = lessonState.total ? Math.round((lessonState.correct / lessonState.total) * 100) : 0;
  $('complete-xp').textContent = '+' + xpGained;
  $('complete-accuracy').textContent = accuracy + '%';
  $('complete-streak').textContent = lessonState.lastStreak || 0;
  showScreen('complete');
}

function exitLesson() {
  showScreen('dashboard');
  setNav('tree');
  renderTree();
}

async function backToDashboard() {
  showScreen('dashboard');
  setNav('tree');
  await loadDashboard();
}

// ── Init ────────────────────────────────────────────────
(async function init() {
  try {
    const { user } = await apiAuth.me();
    if (user) {
      currentUser = user;
      await loadDashboard();
      return;
    }
  } catch (e) {}
  showScreen('login');
  $('login-username').focus();
})();

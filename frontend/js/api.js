/* ═══════════════════════════════════════════════════════════════
   Grammar — API client (alex-grammar backend)
   ═══════════════════════════════════════════════════════════════ */

async function api(path, opts = {}) {
  const r = await fetch(path, {
    headers: { 'Content-Type': 'application/json' },
    ...opts,
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok && data.error) throw new Error(data.error);
  return data;
}

// ── Auth ────────────────────────────────────────────────
const apiAuth = {
  me: () => api('/api/auth/me'),
  login: (username) => api('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username }),
  }),
  register: (username, targetLang) => api('/api/auth/register', {
    method: 'POST',
    body: JSON.stringify({ username, target_lang: targetLang, native_lang: 'es' }),
  }),
  logout: () => api('/api/auth/logout', { method: 'POST' }),
};

// ── Content ─────────────────────────────────────────────
const apiContent = {
  units: () => api('/api/units'),
  unitLessons: (unitId) => api(`/api/units/${unitId}/lessons`),
  lesson: (lessonId) => api(`/api/lessons/${lessonId}`),
  submit: (exerciseId, answer, timeSpentMs) => api('/api/exercises/submit', {
    method: 'POST',
    body: JSON.stringify({ exercise_id: exerciseId, answer, time_spent_ms: timeSpentMs }),
  }),
  completeLesson: (lessonId, score, heartsLost) => api('/api/progress/complete-lesson', {
    method: 'POST',
    body: JSON.stringify({ lesson_id: lessonId, score, hearts_lost: heartsLost }),
  }),
  stats: () => api('/api/progress/stats'),
};

// ── Vocab / misc ────────────────────────────────────────
const apiVocab = {
  review: () => api('/api/vocab/review'),
  add: (word, translation) => api('/api/vocab/add', {
    method: 'POST',
    body: JSON.stringify({ word, translation, source_lang: 'es', target_lang: 'ja' }),
  }),
  update: (vocabId, correct) => api('/api/vocab/update', {
    method: 'POST',
    body: JSON.stringify({ vocab_id: vocabId, correct }),
  }),
  leaderboard: () => api('/api/leaderboard'),
};

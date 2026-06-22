// voice.js — speak-to-fill dictation via the browser's Web Speech API.
//
// Any <button class="mic-btn" data-mic-target="<css selector>"> becomes a mic:
// click to start dictating into the target textarea, click again to stop. Runs
// entirely in the browser — no server, no key. Where SpeechRecognition isn't
// available (e.g. Firefox), the mic buttons hide themselves.
(function () {
  'use strict';
  if (window.__voiceInit) return;   // never attach twice (double load = doubled words)
  window.__voiceInit = true;

  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;

  // self-contained styles so we don't touch the shared stylesheet
  const style = document.createElement('style');
  style.textContent = `
    .mic-btn{display:inline-flex;align-items:center;justify-content:center;line-height:1}
    .mic-btn.listening{position:relative;color:#fff!important;background:#e0556a!important;border-color:#e0556a!important;animation:micpulse 1.3s ease-in-out infinite}
    @keyframes micpulse{0%,100%{box-shadow:0 0 0 0 rgba(224,85,106,.45)}50%{box-shadow:0 0 0 .5rem rgba(224,85,106,0)}}
  `;
  document.head.appendChild(style);

  if (!SR) {
    const hide = () => document.querySelectorAll('.mic-btn').forEach((b) => { b.style.display = 'none'; });
    if (document.readyState !== 'loading') hide(); else document.addEventListener('DOMContentLoaded', hide);
    return;
  }

  let rec = null, activeBtn = null, target = null;

  function stop() {
    activeBtn = null;                 // clear first so onend won't auto-restart
    if (rec) { try { rec.stop(); } catch (e) { /* ignore */ } }
  }

  function start(btn) {
    target = document.querySelector(btn.dataset.micTarget);
    if (!target) return;
    // `base` = text already in the box; `finals` = finalized speech this dictation.
    // We ONLY ever bank results where isFinal is true — interim text is shown live
    // but never committed. The previous approach banked target.value (interim and
    // all) on every session end and restarted, so each restart re-heard overlapping
    // audio and re-banked the growing prefix → "add add tofu add tofu and ..." .
    // continuous:true keeps one long session so the engine finalizes incrementally
    // (via resultIndex) instead of ending mid-phrase and re-hearing itself.
    const base = target.value ? target.value.replace(/\s+$/, '') + ' ' : '';
    let finals = '';
    rec = new SR();
    rec.lang = btn.dataset.micLang || navigator.language || 'en-AU';
    rec.interimResults = true;
    rec.continuous = true;
    rec.onresult = (e) => {
      let interim = '';
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const t = e.results[i][0].transcript;
        if (e.results[i].isFinal) finals += (finals && !/\s$/.test(finals) ? ' ' : '') + t.trim();
        else interim += t;
      }
      target.value = (base + finals + (interim ? ' ' + interim.trim() : ''))
        .replace(/\s+/g, ' ').replace(/^\s+/, '');
      target.dispatchEvent(new Event('input', { bubbles: true })); // HTMX / auto-resize / validation
    };
    rec.onend = () => {
      // `finals` persists in this closure across restarts — never re-bank from the
      // textarea (that's what multiplied interim text). Just keep listening.
      if (activeBtn === btn) { try { rec.start(); return; } catch (e) { /* fall through to cleanup */ } }
      btn.classList.remove('listening'); activeBtn = null; rec = null; if (target) target.focus();
    };
    rec.onerror = (ev) => { if (ev && ev.error === 'no-speech') return; stop(); };
    try { rec.start(); btn.classList.add('listening'); activeBtn = btn; }
    catch (e) { /* start() throws if already running */ }
  }

  document.addEventListener('click', (e) => {
    const btn = e.target.closest('.mic-btn');
    if (!btn) return;
    e.preventDefault();
    if (activeBtn === btn) { stop(); btn.classList.remove('listening'); return; } // toggle off
    if (activeBtn) stop();                                                        // switch targets
    start(btn);
  });
})();

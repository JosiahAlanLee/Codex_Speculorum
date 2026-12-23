(function attachCanonPlayer(root) {
  'use strict';

  function latestIndex(items, time, key) {
    let low = 0;
    let high = items.length;
    while (low < high) {
      const middle = Math.floor((low + high) / 2);
      if (items[middle][key] <= time) low = middle + 1;
      else high = middle;
    }
    return low - 1;
  }

  function formatTime(value) {
    const safe = Number.isFinite(value) ? Math.max(0, value) : 0;
    const minutes = Math.floor(safe / 60);
    const seconds = Math.floor(safe % 60);
    const milliseconds = Math.floor((safe % 1) * 1000);
    return String(minutes) + ':' + String(seconds).padStart(2, '0') + '.' + String(milliseconds).padStart(3, '0');
  }

  function eventDescription(event) {
    const kind = String(event.kind).replaceAll('-', ' ');
    if (!event.notes.length) return kind + ' · no new articulation';
    return kind + ' · ' + event.notes.map(function describe(note) {
      return note.voice + ': ' + note.swara + ' (' + note.ratio + ')';
    }).join('; ');
  }

  root.CodexCanonPlayer = {latestIndex, formatTime, eventDescription};
  if (typeof document === 'undefined') return;

  const manifest = root.CODEX_CANON_MANIFEST;
  const byId = function byId(id) { return document.getElementById(id); };
  const audio = byId('audio');
  const select = byId('canon-select');
  const playButton = byId('play');
  const seek = byId('seek');
  const status = byId('status');
  const plate = byId('plate');
  const sectionsHost = byId('sections');
  const eventsHost = byId('events');
  const voicesHost = byId('voices');
  let canon = null;
  let sectionIndex = -1;
  let eventIndex = -1;
  let sectionButtons = [];
  let eventButtons = [];
  let voiceNotes = new Map();
  let animationFrame = 0;

  function showError(message) {
    status.textContent = message;
    status.classList.add('error');
  }

  function updatePlayButton() {
    playButton.textContent = audio.paused ? 'Play' : 'Pause';
    playButton.setAttribute('aria-label', audio.paused ? 'Play canon' : 'Pause canon');
  }

  function makeElement(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
  }

  function seekTo(time) {
    if (!canon) return;
    const duration = Number.isFinite(audio.duration) ? audio.duration : canon.duration_s;
    audio.currentTime = Math.max(0, Math.min(duration, time));
    render(true);
  }

  function togglePlay() {
    if (!canon) return;
    if (!audio.paused) {
      audio.pause();
      return;
    }
    const promise = audio.play();
    if (promise && promise.catch) promise.catch(function onPlayError(error) {
      showError('Audio could not start: ' + error.message);
    });
  }

  function loadCanon(index) {
    audio.pause();
    cancelAnimationFrame(animationFrame);
    canon = manifest.canons[index];
    sectionIndex = -1;
    eventIndex = -1;
    voiceNotes = new Map();
    sectionButtons = [];
    eventButtons = [];
    status.classList.remove('error');
    audio.src = canon.audio;
    audio.load();
    seek.value = '0';
    byId('duration').textContent = formatTime(canon.duration_s);

    voicesHost.replaceChildren();
    canon.voices.forEach(function addVoice(voice) {
      const item = makeElement('li');
      item.dataset.voice = voice.id;
      item.appendChild(makeElement('span', 'voice-name', voice.name));
      const note = makeElement('span', 'voice-note', '—');
      item.appendChild(note);
      const pan = voice.pan === 0 ? 'center' : (voice.pan < 0 ? 'left ' : 'right ') + Math.abs(voice.pan).toFixed(2);
      item.appendChild(makeElement('span', 'voice-pan', 'Score pan: ' + pan));
      voicesHost.appendChild(item);
      voiceNotes.set(voice.id, note);
    });

    sectionsHost.replaceChildren();
    canon.sections.forEach(function addSection(section, sectionPosition) {
      const button = makeElement('button', '', section.title);
      button.type = 'button';
      button.setAttribute('aria-pressed', 'false');
      button.addEventListener('click', function seekSection() { seekTo(section.start_s); });
      sectionsHost.appendChild(button);
      sectionButtons[sectionPosition] = button;
    });

    eventsHost.replaceChildren();
    canon.events.forEach(function addEvent(event, eventPosition) {
      const item = document.createElement('li');
      const button = makeElement('button');
      button.type = 'button';
      button.appendChild(makeElement('span', 'event-time', formatTime(event.time_s)));
      button.appendChild(makeElement('span', '', eventDescription(event)));
      button.addEventListener('click', function seekEvent() { seekTo(event.time_s); });
      item.appendChild(button);
      eventsHost.appendChild(item);
      eventButtons[eventPosition] = button;
    });
    status.textContent = canon.events.length + ' score events · ' + canon.sample_rate + ' Hz · local files';
    render(true);
  }

  function render(force) {
    if (!canon) return;
    const time = Number.isFinite(audio.currentTime) ? audio.currentTime : 0;
    const nextSection = latestIndex(canon.sections, time, 'start_s');
    const nextEvent = latestIndex(canon.events, time, 'time_s');
    byId('time').textContent = formatTime(time);
    seek.value = String(Math.round(1000 * time / canon.duration_s));

    if (force || nextSection !== sectionIndex) {
      sectionIndex = nextSection;
      if (sectionIndex >= 0) {
        const section = canon.sections[sectionIndex];
        const plateInfo = canon.plates.find(function matchPlate(candidate) { return candidate.id === section.plate; });
        byId('section-kicker').textContent = 'Section ' + (sectionIndex + 1) + ' of ' + canon.sections.length;
        byId('section-title').textContent = section.title;
        if (plateInfo) {
          if (plate.getAttribute('src') !== plateInfo.src) plate.src = plateInfo.src;
          plate.alt = plateInfo.title + ', synchronized with ' + section.title;
          byId('plate-caption').textContent = plateInfo.title;
        }
        sectionButtons.forEach(function markSection(button, index) {
          button.setAttribute('aria-pressed', index === sectionIndex ? 'true' : 'false');
        });
        status.classList.remove('error');
        status.textContent = section.title;
      }
    }

    if (force || nextEvent !== eventIndex) {
      eventIndex = nextEvent;
      voiceNotes.forEach(function clearNote(note) { note.textContent = '—'; });
      if (eventIndex >= 0) {
        canon.events[eventIndex].notes.forEach(function showNote(note) {
          const target = voiceNotes.get(note.voice);
          if (target) target.textContent = note.swara + ' · ' + note.ratio;
        });
      }
      eventButtons.forEach(function markEvent(button, index) {
        if (index === eventIndex) button.setAttribute('aria-current', 'true');
        else button.removeAttribute('aria-current');
      });
    }
  }

  function animationTick() {
    render(false);
    if (!audio.paused) animationFrame = requestAnimationFrame(animationTick);
  }

  if (!manifest || !Array.isArray(manifest.canons) || !manifest.canons.length) {
    showError('The embedded canon manifest is missing or invalid.');
    return;
  }
  document.title = manifest.title;
  manifest.canons.forEach(function addCanonOption(item, index) {
    const option = makeElement('option', '', item.title);
    option.value = String(index);
    select.appendChild(option);
  });
  select.addEventListener('change', function changeCanon() { loadCanon(Number(select.value)); });
  playButton.addEventListener('click', togglePlay);
  audio.addEventListener('play', function onPlay() { updatePlayButton(); animationFrame = requestAnimationFrame(animationTick); });
  audio.addEventListener('pause', function onPause() { updatePlayButton(); cancelAnimationFrame(animationFrame); render(true); });
  audio.addEventListener('timeupdate', function onTimeUpdate() { render(false); });
  audio.addEventListener('loadedmetadata', function onMetadata() { render(true); });
  audio.addEventListener('ended', function onEnded() { updatePlayButton(); });
  audio.addEventListener('error', function onAudioError() { showError('The local WAV could not be loaded. Keep the media directory beside index.html.'); });
  seek.addEventListener('input', function onSeek() { seekTo(canon.duration_s * Number(seek.value) / 1000); });
  document.addEventListener('keydown', function onKeydown(event) {
    if (event.altKey || event.ctrlKey || event.metaKey || !canon) return;
    if (event.target.closest('input, button, select, audio, textarea')) return;
    if (event.code === 'Space') { event.preventDefault(); togglePlay(); }
    if (event.key === 'ArrowLeft') { event.preventDefault(); seekTo(audio.currentTime - 5); }
    if (event.key === 'ArrowRight') { event.preventDefault(); seekTo(audio.currentTime + 5); }
  });
  loadCanon(0);
  updatePlayButton();
}(globalThis));

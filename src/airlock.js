/* KORRIDOT's flight entrance, shared by the Bash live server and the static preview. */
function bindHorizonAirlock(entry, fly) {
  'use strict';
  const door = document.getElementById('airlock');
  if (!door || typeof door.showModal !== 'function') return;
  const trigger = door.querySelector('.airlock-trigger');
  const label = door.querySelector('.airlock-label');
  const skip = door.querySelector('.airlock-skip');
  const message = door.querySelector('.airlock-message');
  const letters = document.createTextNode('');
  message.replaceChildren(letters);
  const reader = door.querySelector('.airlock-reader');
  const warning = 'FLIEGEN SIE NICHT IN DAS SCHWARZE LOCH; SONST KOMMEN SIE NICHT MEHR RAUS HAHA';
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  let timer, warmFrame, warmTimer, audio, contactNoise;

  function prepareSound() {
    if (audio) return;
    try {
      const Audio = window.AudioContext || window.webkitAudioContext;
      if (!Audio) return;
      audio = new Audio();
      contactNoise = audio.createBuffer(1, Math.ceil(audio.sampleRate * 0.055), audio.sampleRate);
      const samples = contactNoise.getChannelData(0);
      let state = 17;
      for (let i = 0; i < samples.length; i++) {
        state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
        samples[i] = state / 2147483648 - 1;
      }
    } catch {
      // The door and all controls work when audio is unavailable.
    }
  }

  function strike(reverse, index) {
    if (audio?.state !== 'running' || !contactNoise) return;
    const t = audio.currentTime;
    const source = audio.createBufferSource();
    source.buffer = contactNoise;
    const filter = audio.createBiquadFilter();
    filter.type = 'bandpass';
    filter.frequency.value = (reverse ? 1040 : 2160) + (index % 5) * 126;
    filter.Q.value = 0.8;
    const gain = audio.createGain();
    gain.gain.setValueAtTime(0.001, t);
    gain.gain.exponentialRampToValueAtTime(reverse ? 0.22 : 0.33, t + 0.002);
    gain.gain.exponentialRampToValueAtTime(0.001, t + (reverse ? 0.049 : 0.032));
    source.connect(filter).connect(gain).connect(audio.destination);
    source.start(t);
    source.onended = () => { source.disconnect(); filter.disconnect(); gain.disconnect(); };
  }

  function finish(enterFlight) {
    if (!door.open) return;
    clearTimeout(timer);
    cancelAnimationFrame(warmFrame);
    clearTimeout(warmTimer);
    if (audio && audio.state !== 'closed') audio.close().catch(() => {});
    audio = contactNoise = null;
    door.dataset.phase = 'done';
    letters.data = reader.textContent = '';
    door.close();
    if (enterFlight) fly();
    else entry.focus({preventScroll: true});
  }

  function erase() {
    const remaining = letters.length - 1;
    letters.deleteData(remaining, 1);
    strike(true, remaining);
    timer = remaining ? setTimeout(erase, 12.5) : setTimeout(() => finish(true), 80);
  }

  function typeNext() {
    const count = letters.length + 1;
    const letter = warning[count - 1];
    letters.appendData(letter);
    strike(false, count);
    if (count === warning.length) {
      door.dataset.phase = 'holding';
      timer = setTimeout(() => {
        door.dataset.phase = 'erasing';
        erase();
      }, 1850);
    } else {
      timer = setTimeout(typeNext, letter === ';' ? 125 : 20 + (count % 4) * 4);
    }
  }

  function open() {
    if (door.open) return;
    door.dataset.phase = 'closed';
    label.textContent = 'Schleuse öffnen';
    trigger.disabled = false;
    skip.hidden = true;
    door.showModal();
    trigger.focus({preventScroll: true});
    // Let the closed door paint before preparing the contact sound. Playback is
    // unlocked only by the red button. An immediate click also works.
    warmFrame = requestAnimationFrame(() => {
      warmTimer = setTimeout(() => {
        if (door.open && door.dataset.phase === 'closed') prepareSound();
      }, 0);
    });
  }

  trigger.onclick = () => {
    if (door.dataset.phase !== 'closed') return;
    door.dataset.phase = 'opening';
    trigger.disabled = true;
    label.textContent = 'Entriegelt';
    skip.hidden = false;
    skip.focus({preventScroll: true});
    prepareSound();
    audio?.resume().catch(() => {});
    reader.textContent = warning;
    if (reducedMotion.matches) {
      letters.data = warning;
      door.dataset.phase = 'holding';
      strike(false, 0);
      timer = setTimeout(() => finish(true), 2850);
    } else {
      timer = setTimeout(() => {
        door.dataset.phase = 'typing';
        typeNext();
      }, 1550);
    }
  };
  skip.onclick = () => finish(true);
  door.addEventListener('cancel', event => {
    event.preventDefault();
    finish(door.dataset.phase !== 'closed');
  });
  window.addEventListener('pagehide', () => finish(false));
  const fromAddress = () => { if (location.hash === '#horizon') open(); };
  entry.setAttribute('aria-haspopup', 'dialog');
  entry.setAttribute('aria-controls', door.id);
  entry.onclick = open;
  window.addEventListener('hashchange', fromAddress);
  const query = new URLSearchParams(location.search);
  const landing = document.documentElement.dataset.defaultEntrance === 'horizon'
    && !location.hash && !query.has('modell') && !query.has('spur');
  if (landing) open();
  else fromAddress();
}

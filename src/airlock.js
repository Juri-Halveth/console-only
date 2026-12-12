/* Startup supervision, independent of the scene script and WebGL. */
(() => {
  'use strict';
  const panel=document.getElementById('roomStartup');
  if(!panel)return;
  const title=document.getElementById('roomStartupTitle');
  const detail=document.getElementById('roomStartupDetail');
  const door=document.getElementById('airlock');
  const world=document.getElementById('world');
  const root=document.documentElement;
  const room=document.querySelector('.shell');
  const sheet=document.getElementById('airlockStyle');
  const warnings=new Map();
  let present=null;
  function cover(state) {
    room.inert=true;
    root.dataset.room=state;
  }
  function reveal() {
    if(!ready || fatal || door.open)return;
    root.dataset.room='visible';
    room.inert=false;
  }
  function prepare(open) {
    if(!fatal) {
      present=open;
      cover('preparing');
      door.inert=true;
    }
  }
  let ready=false,fatal=null,late=false,elapsed=0,last=performance.now(),lastFrame=last;
  let shown='';
  const deadline=12000;
  const describe=value=>String(value?.message||value||'Unbekannter Fehler').slice(0,240);
  function paint(){
    const state=fatal||late?'error':!ready?'loading':warnings.size?'degraded':'ready';
    const heading=state==='error'?'Raum nicht verfügbar':state==='loading'?'Raum startet …':state==='degraded'?'Raum aktiv · eingeschränkte Funktionen':'Raum bereit';
    const message=fatal?fatal:late?'Das erste Bild oder eine Aktualisierung fehlt seit mindestens 12 Sekunden.':!ready?'Warte auf Raummodule und das erste Bild.':Array.from(warnings,([name,error])=>name+': '+error).join('\n');
    const hint=state==='error'?'\nBitte Verbindung prüfen und die Seite neu laden.':'';
    const key=state+'\n'+message;
    if(key===shown)return;
    shown=key;panel.dataset.state=state;panel.hidden=state==='ready';title.textContent=heading;detail.textContent=message+hint;
  }
  function fail(name,error){
    if(!fatal)fatal=name+': '+describe(error);
    cover('error');
    if(door.open)door.close();
    paint();
  }
  function warn(name,error){warnings.set(name,describe(error));paint();}
  function clear(name){if(warnings.delete(name))paint();}
  function frame(){
    if(fatal)return;
    lastFrame=performance.now();
    if(ready && !late)return;
    const first=!ready;
    ready=true;late=false;elapsed=0;
    paint();
    if(first){
      if(present)present();
      else reveal();
    }
  }
  function visible(){
    if(document.hidden||door?.open||!world)return false;
    if(!ready)return true;
    const box=world.getBoundingClientRect();
    return box.width>0&&box.height>0&&box.bottom>0&&box.right>0&&box.top<window.innerHeight&&box.left<window.innerWidth;
  }
  function watch(){
    const now=performance.now(),delta=now-last;last=now;
    if(!visible()){elapsed=0;lastFrame=now;}
    else if(!fatal){
      if(!ready||now-lastFrame>=1500)elapsed+=Math.min(delta,1500);else elapsed=0;
      if(elapsed>=deadline&&!late){late=true;paint();}
    }
    window.setTimeout(watch,1000);
  }
  const ownScripts=new Set(['airlock.js','preview.js','garden_live.js','space_optics.mjs','horizon_space.mjs','cosmos_renderer.mjs','drift_field.mjs','simulation_models.mjs','btc_time_rail.mjs','openspace_dna.mjs','field_physics.mjs','gg24-funding.mjs']);
  function own(url){
    try{const u=new URL(url,location.href);return u.origin===location.origin&&ownScripts.has(u.pathname.split('/').pop());}catch{return false;}
  }
  window.addEventListener('error',event=>{
    const target=event.target;
    if(target?.tagName==='SCRIPT'&&own(target.src))fail('Skriptstart',target.src.split('/').pop().split('?')[0]+' konnte nicht geladen werden');
    else if(event.filename&&own(event.filename))fail('Skriptfehler',event.message);
  },true);
  document.getElementById('roomStartupReload')?.addEventListener('click',event=>{event.preventDefault();location.reload();});
  window.__korridotStartup=Object.freeze({frame,fail,warn,clear,prepare,cover,reveal,failed:()=>!!fatal,snapshot:()=>({ready,fatal,late,warnings:Object.fromEntries(warnings),state:panel.dataset.state})});
  if(!sheet?.sheet || window.getComputedStyle(root).getPropertyValue('--airlock-ready').trim()!=='1')fail('Schleuse','airlock.css konnte nicht geladen werden');
  paint();window.setTimeout(watch,1000);
})();

/* KORRIDOT's flight entrance, shared by the Bash live server and the static preview. */
function bindHorizonAirlock(entry, fly) {
  'use strict';
  const door = document.getElementById('airlock');
  const startup = window.__korridotStartup;
  if (!door || typeof door.showModal !== 'function') {
    startup.fail('Schleuse', 'Dieser Browser unterstützt den Türdialog nicht.');
    return;
  }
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
    startup.reveal();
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
    if (door.open || startup.failed()) return;
    if (!startup.snapshot().ready) { startup.prepare(open); return; }
    startup.cover('closed');
    door.inert = false;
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
  // A cached page must return to the same side of the door. Never use
  // pagehide as permission to enter the room.
  window.addEventListener('pagehide', () => {
    if (!door.open) return;
    clearTimeout(timer);
    cancelAnimationFrame(warmFrame);
    clearTimeout(warmTimer);
    letters.data = reader.textContent = '';
    door.dataset.phase = 'closed';
    label.textContent = 'Schleuse öffnen';
    trigger.disabled = false;
    skip.hidden = true;
    if (audio && audio.state !== 'closed') audio.close().catch(() => {});
    audio = contactNoise = null;
  });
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

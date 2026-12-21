// Self-contained illustration. All state is local to this page.
(() => {
  const $ = s => document.querySelector(s), all = s => [...document.querySelectorAll(s)];
  const zh = document.documentElement.lang.startsWith('zh'), t = (en, cn) => zh ? cn : en;
  const desk = $('.desk'), region = $('#try'), files = all('.file'), targets = all('.target');
  const screens = all('.screen'), pointer = $('.pointer'), ghost = $('.ghost'), trail = $('.trail');
  const copy = $('#copy'), paste = $('#paste'), receipt = $('.receipt'), progress = $('progress');
  const status = $('#status'), initial = status.textContent;
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  let side = 0, copied = false, both = false, armed = false, drag = null, frame = 0, busy = false;
  function paint(message) {
    desk.classList.remove('tracking');
    status.textContent = message;
    files.forEach((file, i) => {
      file.hidden = side !== i && !both;
      file.disabled = busy || both;
      file.classList.toggle('selected', armed && i === side);
      targets[i].hidden = !file.hidden;
      targets[i].disabled = busy || !(armed || copied);
      screens[i].classList.toggle('copied', copied && i !== side);
      screens[i].classList.remove('over');
    });
    paste.disabled = busy || !copied;
    copy.disabled = busy || both || copied;
    trail.toggleAttribute("hidden", both || busy || drag !== null || copied);
    trail.style.transform = side ? 'rotate(180deg)' : '';
    pointer.style.left = side ? '68%' : '35%';
    pointer.style.top = side ? '47%' : '53%';
    pointer.toggleAttribute("hidden", both || busy || copied);
    ghost.hidden = true;
    receipt.hidden = true;
    pointer.style.opacity = '1';
  }
  function reset() {
    cancelAnimationFrame(frame);
    if (drag && files[side].hasPointerCapture(drag.id)) files[side].releasePointerCapture(drag.id);
    drag = null;
    side = 0;
    copied = both = busy = armed = false;
    paint(initial);
  }
  // One cursor follows the visitor across both displays, with no global hooks.
  desk.onpointermove = e => {
    if (mode === 'wheel' || tour || drag || busy || copied || both || e.pointerType !== 'mouse') return;
    pointer.removeAttribute('hidden');
    const r = desk.getBoundingClientRect();
    pointer.style.left = (e.clientX-r.left) + 'px';
    pointer.style.top = (e.clientY-r.top) + 'px';
    desk.classList.add('tracking');
  };
  desk.onpointerleave = () => {
    desk.classList.remove('tracking');
    if (tour || drag || busy) return;
    if (mode === 'keys') pointer.setAttribute('hidden', '');
    pointer.style.left = side ? '68%' : '35%';
    pointer.style.top = side ? '47%' : '53%';
  };
  function move(x,y) {
    const r = desk.getBoundingClientRect();
    const at = (el,dx,dy) => {
      el.style.left = (x - r.left + dx) + 'px';
      el.style.top = (y - r.top + dy) + 'px';
    };
    at(pointer, 0, 0);
    at(ghost, -r.width*.022, -r.width*.013);
    ghost.hidden = false; pointer.removeAttribute("hidden");
    trail.setAttribute("hidden", "");
  }
  function animate(ms, update, complete) {
    const start = performance.now();
    function tick(now) {
      const f = Math.min(1, Math.max(0, (now-start)/ms));
      update(f);
      if (f < 1) frame = requestAnimationFrame(tick);
      else complete();
    }
    frame = requestAnimationFrame(tick);
  }
  function transfer(keep) {
    if (both) return;
    desk.classList.remove('tracking');
    const restoreFocus = region.contains(document.activeElement) || document.activeElement === $('#play');
    busy = true;
    armed = copied = false;
    paint(t('Receiving Dawn.png…','正在接收 Dawn.png…'));
    receipt.hidden = false;
    receipt.classList.toggle('left', side === 1);
    progress.value = 0;
    animate(reduced.matches ? 150 : 1150, f => {
      const value = Math.floor(f*100);
      progress.value = value;
      $('.receipt b').textContent = 'Dawn.png · ' + value + '%';
    }, () => {
      busy = false;
      both = keep;
      side = 1 - side;
      paint(keep ? t('Copied. Both screens have a copy.', '已复制，两边都保留。') :
        t('Moved to ' + (side ? 'Linux' : 'Mac') + '. Try dragging it back.', '已移到 ' + (side ? 'Linux' : 'Mac') + '，可拖回。'));
      if (restoreFocus && (document.activeElement === document.body || document.activeElement === $('#play'))) {
        (keep ? $('#reset') : files[side]).focus({preventScroll:true});
      }
    });
  }
  function action(destination = false) {
    if (busy || drag) return;
    if (both || (destination && !armed && !copied)) return;
    if (destination && (copied || armed)) transfer(copied);
    else if (!copied) {
      armed = true;
      paint(t('Select the empty screen to move the file.', '点按另一块屏幕完成移动。'));
      targets[1-side].focus({preventScroll:true});
    }
  }
  function inside(x,y) {
    const r = screens[1-side].getBoundingClientRect();
    return x >= r.left && x <= r.right && y >= r.top && y <= r.bottom;
  }
  function cancel() {
    if (!drag && !armed && !busy && !copied) return;
    cancelAnimationFrame(frame);
    if (drag && files[side].hasPointerCapture(drag.id)) files[side].releasePointerCapture(drag.id);
    drag = null;
    busy = armed = copied = false;
    paint(t('Canceled. Original kept.', '已取消，原件保留。'));
    files[side].focus({preventScroll:true});
  }
  files.forEach((file,i) => {
    file.onpointerdown = e => {
      if (e.button || !e.isPrimary || busy || drag || both || i !== side) return;
      file.setPointerCapture(e.pointerId);
      drag = {id:e.pointerId, x:e.clientX, y:e.clientY, moved:false};
    };
    file.onpointermove = e => {
      if (!drag || drag.id !== e.pointerId) return;
      if (!drag.moved && Math.hypot(e.clientX-drag.x,e.clientY-drag.y) < 4) return;
      drag.moved = true;
      move(e.clientX,e.clientY);
      screens[1-side].classList.toggle('over',inside(e.clientX,e.clientY));
    };
    file.onpointerup = e => {
      if (!drag || drag.id !== e.pointerId) return;
      const moved = drag.moved;
      drag = null;
      if (!moved) action();
      else if (inside(e.clientX,e.clientY)) transfer(copied);
      else { armed = false; paint(t('No change. Try again.', '原件还在，可以再试。')); }
    };
    file.onlostpointercapture = file.onpointercancel = e => { if (drag && drag.id === e.pointerId) cancel(); };
    file.onclick = e => { if (e.detail === 0) action(); };
    screens[i].onclick = e => { if (i !== side && !both && (armed || copied || e.target.closest('.target'))) action(true); };
  });
  copy.onclick = () => {
    if (drag || busy || both) return;
    copied = true;
    armed = false;
    paint(t('Copied. Paste on ' + (side ? 'Mac.' : 'Linux.'), '已复制，在 ' + (side ? 'Mac' : 'Linux') + ' 上粘贴。'));
    paste.focus({preventScroll:true});
  };
  paste.onclick = () => { if (!busy && copied && !drag) transfer(true); };
  // Real text fields keep IME, selection and editing native to the browser.
  const scenes = all('[data-scene]'), labels = all('.platforms span');
  const editors = all('.editor'), fields = all('.editor input'), dials = all('.dial');
  const smooth = $('#smooth'), reverse = $('#reverse');
  const tools = {files: $('#fileTools'), keys: $('#keyTools'), wheel: $('#wheelTools')};
  const fileCaptions = labels.map(el => el.querySelector('small').textContent);
  let mode = 'files', active = 0, composing = false, tour = false;
  const touch = matchMedia('(pointer: coarse)');
  function activate(i, focus = false) {
    active = i;
    editors.forEach((el, n) => {
      el.classList.toggle('active', i === n);
      labels[n].classList.toggle('active', i === n);
      labels[n].querySelector('small').textContent = i === n ? t('Keyboard', '键盘') : '';
    });
    if (focus) fields[i].focus({preventScroll:true});
  }
  editors.forEach((el, i) => {
    el.onpointermove = e => {
      if (e.pointerType !== 'mouse' || e.buttons || composing || tour || active === i) return;
      activate(i, fields.includes(document.activeElement) || document.activeElement === scenes[1]);
    };
    el.onclick = () => activate(i, true);
    fields[i].onfocus = () => {
      activate(i);
      hint();
    };
    fields[i].addEventListener('compositionstart', () => { composing = true; });
    fields[i].addEventListener('compositionend', () => { composing = false; });
    fields[i].addEventListener('blur', () => { composing = false; });
    // Keep the exercise independent of clipboard contents and dropped data.
    for (const event of ['paste','drop','dragover']) fields[i].addEventListener(event, e => e.preventDefault());
  });
  all('[data-type]').forEach(button => {
    button.onmousedown = e => e.preventDefault();
    button.onclick = () => {
      const field = fields[active], text = button.dataset.type;
      const {selectionStart:start, selectionEnd:end} = field;
      const previous = Array.from(field.value.slice(0,start)).pop() || '';
      if (text && field.value.length - (end-start) + text.length > field.maxLength) return;
      field.setRangeText(text, !text && start === end ? start-previous.length : start, end, 'end');
      if (!touch.matches) field.focus({preventScroll:true});
    };
  });

  // Both dials receive the same wheel impulse. Only the Mac eases into position.
  const noon = 12, limit = 24;
  const strips = all('.hours');
  const hours = Array.from({length:limit+1}, (_, i) => String(i).padStart(2, '0') + ':00');
  const sun = '<circle cx="12" cy="12" r="4.5"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19m0-14-1.5 1.5m-11 11L5 19"/>';
  const moon = '<path d="M20.8 14.1A9 9 0 0 1 9.9 3.2a9 9 0 1 0 10.9 10.9Z"/>';
  const horizon = '<path d="M2 17h20M5 20h14M7 14a5 5 0 1 1 10 0M12 3v2M3 7l2 2m14 0 2-2"/>';
  const rows = hours.map((hour,i) => {
    const icon = i === 6 || i === 18 ? horizon : i > 6 && i < 18 ? sun : moon;
    return '<div class="hour"><svg viewBox="0 0 24 24">' + icon + '</svg>' + hour + '</div>';
  }).join('');
  strips.forEach(strip => { strip.innerHTML = rows; });
  let position = noon, target = noon, wheelFrame = 0, swipe = null;
  const on = button => button.getAttribute('aria-pressed') === 'true';
  function draw(i, value) {
    strips[i].style.transform = 'translateY(' + (-value * 100/3) + '%)';
    dials[i].querySelector('output').value = hours[Math.round(value)];
  }
  function scrollToHour(value, immediate = false) {
    cancelAnimationFrame(wheelFrame);
    target = Math.max(0, Math.min(limit, Math.round(value)));
    draw(1, on(reverse) ? limit - target : target);
    if (immediate || !on(smooth)) {
      position = target;
      draw(0, position);
      return;
    }
    const start = performance.now(), from = position;
    function glide(now) {
      const f = Math.max(0, Math.min(1, (now-start)/440));
      position = target + (from-target) * (1-f)**3;
      draw(0, position);
      if (f < 1) wheelFrame = requestAnimationFrame(glide);
    }
    wheelFrame = requestAnimationFrame(glide);
  }
  function wheelLabels() {
    labels[0].querySelector('small').textContent = on(smooth) ? t('Smooth','平滑') : t('Standard','标准');
    labels[1].querySelector('small').textContent = on(reverse) ? t('Reversed','反向') : t('Standard','标准');
  }
  for (const button of [smooth, reverse]) button.onclick = () => {
    button.setAttribute('aria-pressed', String(!on(button)));
    wheelLabels();
    // Replay one short stroke so the effect is visible even without a mouse.
    scrollToHour(noon, true);
    scrollToHour(noon + 2);
  };
  all('[data-step]').forEach(btn => { btn.onclick = () => scrollToHour(target + Number(btn.dataset.step)); });
  let residual = 0, lastWheel = 0;
  desk.addEventListener('wheel', e => {
    if (mode !== 'wheel' || !e.target.closest('.dial') || e.ctrlKey || e.metaKey ||
        e.shiftKey || !e.deltaY || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
    interrupt();
    const dir = Math.sign(e.deltaY);
    // Let visitors keep scrolling the page at either end of the scale.
    if (target + dir < 0 || target + dir > limit || !e.cancelable) return;
    e.preventDefault();
    const now = performance.now();
    if (now-lastWheel > 160 || Math.sign(residual) !== dir) residual = 0;
    residual += e.deltaY * (e.deltaMode === 1 ? 32 : e.deltaMode === 2 ? 96 : 1);
    const steps = Math.trunc(residual/80);
    if (steps || !lastWheel || now-lastWheel > 160) {
      scrollToHour(target + (steps ? Math.max(-3, Math.min(3,steps)) : dir));
      residual = steps ? residual % 80 : 0;
    }
    lastWheel = now;
  }, {passive:false});
  dials.forEach(dial => {
    dial.onpointerdown = e => {
      if (!e.isPrimary || e.button) return;
      swipe = {id:e.pointerId, y:e.clientY, start:target};
      dial.setPointerCapture(e.pointerId);
    };
    dial.onpointermove = e => {
      if (swipe?.id !== e.pointerId) return;
      const step = Math.round((swipe.y-e.clientY) / Math.max(22, dial.clientHeight/4));
      if (target !== swipe.start + step) scrollToHour(swipe.start + step);
    };
    dial.onlostpointercapture = dial.onpointercancel = () => { swipe = null; };
  });

  function select(next, focus = false) {
    reset();
    cancelAnimationFrame(wheelFrame);
    mode = desk.dataset.mode = next;
    swipe = null;
    composing = false;
    residual = lastWheel = 0;
    scenes.forEach(btn => {
      const selected = btn.dataset.scene === mode;
      btn.setAttribute('aria-pressed', String(selected));
      tools[btn.dataset.scene].hidden = !selected;
    });
    labels.forEach((el,i) => {
      el.classList.remove('active');
      el.querySelector('small').textContent = fileCaptions[i];
      editors[i].hidden = mode !== 'keys';
      dials[i].hidden = mode !== 'wheel';
      fields[i].value = '';
    });
    pointer.toggleAttribute('hidden', mode !== 'files');
    if (mode === 'keys') {
      activate(0, focus && !touch.matches);
    } else if (mode === 'wheel') {
      smooth.setAttribute('aria-pressed', String(!reduced.matches));
      reverse.setAttribute('aria-pressed', 'false');
      wheelLabels();
      scrollToHour(noon, true);
    }
    hint();
  }
  function hint() {
    if (mode === 'keys') {
      status.textContent = tour ? t('Your keyboard follows the pointer.', '鼠标跨屏，键盘跟随。') :
        touch.matches ? t('Tap a screen, then type.', '轻点一块屏幕，试着输入。') :
        t('Type, cross the edge and keep typing.', '打几个字，移到另一屏接着打。');
    } else if (mode === 'wheel') {
      status.textContent = tour ? t('Smooth on Mac. Reversed on Linux.', '同一次滚动，Mac 平滑，Linux 反向。') :
        touch.matches ? t('Swipe a screen or tap ↑ ↓.', '上下滑动屏幕，或点 ↑ ↓ 对比。') :
        t('Scroll on either screen or use ↑ ↓.', '在任一屏滚动，或点 ↑ ↓ 对比。');
    }
  }
  scenes.forEach(btn => { btn.onclick = () => select(btn.dataset.scene, true); });
  $('#reset').onclick = () => select(mode, true);
  region.addEventListener('keydown', e => {
    if (mode === 'wheel' && ['ArrowUp','ArrowDown'].includes(e.key) && !e.altKey && !e.metaKey && !e.ctrlKey) {
      e.preventDefault();
      scrollToHour(target + (e.key === 'ArrowDown' ? 1 : -1));
    }
    if (mode === 'keys' && e.key === 'Escape' && !e.isComposing) scenes[1].focus({preventScroll:true});
  });

  window.addEventListener('blur', () => { if (drag) cancel(); });
  window.addEventListener('keydown', e => {
    if (tour && e.key === 'Escape') {
      interrupt();
      select('files');
      return;
    }
    if (mode !== 'files') return;
    if (e.key === 'Escape' && (region.contains(document.activeElement) || document.activeElement === $('#play') || drag)) cancel();
    if (!window.getSelection().isCollapsed || !region.contains(document.activeElement) || !(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey) return;
    const key = e.key.toLowerCase();
    if (key !== 'v' && key !== 'c') return;
    e.preventDefault();
    (key === 'c' ? copy : paste).click();
  });
  function playFile() {
    tour = false;
    select('files');
    busy = true;
    paint(t('Moving Dawn.png to Linux…','正在移到 Linux…'));
    if (reduced.matches) return transfer(false);
    animate(1550, t => {
      const a = files[0].getBoundingClientRect(), b = targets[1].getBoundingClientRect();
      const f = (1-Math.cos(t*Math.PI))/2;
      move((a.x+a.width*.65)*(1-f)+(b.x+b.width/2)*f,
           (a.y+a.height*.45)*(1-f)+(b.y+b.height/2)*f-desk.clientWidth*.08*Math.sin(Math.PI*f));
    }, () => transfer(false));
  }
  // A single, interruptible pass. The tour never focuses a text field.
  function interrupt() {
    if (!tour) return;
    tour = false;
    hint();
    cancelAnimationFrame(frame);
    if (mode === 'keys') {
      pointer.setAttribute('hidden','');
      fields.forEach(field => { field.value = ''; });
    }
  }
  region.addEventListener('pointerdown', interrupt, true);
  region.addEventListener('keydown', interrupt, true);
  region.addEventListener('focusin', interrupt);
  // Interrupt before the default action can move focus or start another tour.
  region.addEventListener('click', interrupt, true);
  $('#play').onclick = e => {
    e.preventDefault();
    region.scrollIntoView({block:'center'});
    if (reduced.matches) return playFile();
    tour = true;
    select('keys');
    pointer.removeAttribute('hidden');
    pointer.style.top = '58%';
    animate(2900, f => {
      const x = Math.min(1,Math.max(0,(f-.28)/.30));
      pointer.style.left = (31 + 52*(1-Math.cos(Math.PI*x))/2) + '%';
      if (x > .5 && !active) activate(1);
      fields[0].value = 'Hi!'.slice(0,Math.floor(f*12));
      fields[1].value = '你好！'.slice(0,Math.max(0,Math.floor((f-.56)*12)));
    }, () => {
      select('wheel');
      reverse.setAttribute('aria-pressed','true');
      wheelLabels();
      let step = 0;
      animate(2300, f => {
        if (!step && f > .13) { step++; scrollToHour(15); }
        if (step === 1 && f > .57) { step++; scrollToHour(11); }
      }, playFile);
    });
  };
  // Links from the guides open the relevant demo without requesting input focus.
  function openExample() {
    const scene = scenes.find(btn => btn.id && location.hash === '#' + btn.id);
    if (!scene && location.hash !== '#try') return;
    interrupt();
    select(scene?.dataset.scene || 'files');
    if (mode === 'keys') status.textContent = t('Click a screen to start typing.', '点一下屏幕，开始输入。');
  }
  window.addEventListener('hashchange', openExample);
  paint(initial);
  openExample();
})();

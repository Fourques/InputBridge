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
    if (drag || busy || copied || both || e.pointerType !== 'mouse') return;
    const r = desk.getBoundingClientRect();
    pointer.style.left = (e.clientX-r.left) + 'px';
    pointer.style.top = (e.clientY-r.top) + 'px';
    desk.classList.add('tracking');
  };
  desk.onpointerleave = () => {
    desk.classList.remove('tracking');
    if (drag || busy) return;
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
  $('#reset').onclick = reset;
  window.addEventListener('blur', () => { if (drag) cancel(); });
  window.addEventListener('keydown', e => {
    if (e.key === 'Escape') cancel();
    if (!window.getSelection().isCollapsed || !region.contains(document.activeElement) || !(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey) return;
    const key = e.key.toLowerCase();
    if (key !== 'v' && key !== 'c') return;
    e.preventDefault();
    (key === 'c' ? copy : paste).click();
  });
  $('#play').onclick = e => {
    e.preventDefault();
    reset();
    region.scrollIntoView({block:'center'});
    busy = true;
    paint(t('Moving Dawn.png to Linux…','正在移到 Linux…'));
    if (reduced.matches) return transfer(false);
    animate(1550, t => {
      const a = files[0].getBoundingClientRect(), b = targets[1].getBoundingClientRect();
      const f = (1-Math.cos(t*Math.PI))/2;
      move((a.x+a.width*.65)*(1-f)+(b.x+b.width/2)*f,
           (a.y+a.height*.45)*(1-f)+(b.y+b.height/2)*f-desk.clientWidth*.08*Math.sin(Math.PI*f));
    }, () => transfer(false));
  };
  paint(initial);
})();

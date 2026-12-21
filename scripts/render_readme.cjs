// Run after scripts/build_site.py with Playwright Chromium and ffmpeg installed.
// Render the actual demo at fixed time steps, independent of capture speed.
const {chromium} = require('playwright');
const {execFileSync} = require('node:child_process');
const {mkdtempSync, rmSync, copyFileSync} = require('node:fs');
const {join} = require('node:path');
const {tmpdir} = require('node:os');
const {pathToFileURL} = require('node:url');
const root = join(__dirname, '..'), dest = join(root, 'docs/images');
const step = 50, end = 13600;

async function capture(browser, lang, folder) {
  const page = await browser.newPage({viewport:{width:960,height:456}, reducedMotion:'no-preference'});
  page.on('pageerror', err => { throw err; });
  await page.addInitScript(() => {
    let now = 0, id = 0;
    const pending = new Map();
    performance.now = () => now;
    window.requestAnimationFrame = fn => { pending.set(++id, fn); return id; };
    window.cancelAnimationFrame = key => pending.delete(key);
    window.advance = ms => {
      now += ms;
      const callbacks = [...pending.values()];
      pending.clear();
      callbacks.forEach(fn => fn(now));
    };
  });
  const file = lang === 'zh' ? 'index-zh.html' : 'index.html';
  await page.goto(pathToFileURL(join(root,'site/dist',file)).href);
  await page.addStyleTag({content:`
    html,body {width:960px;height:456px;margin:0;padding:0;overflow:hidden;scroll-behavior:auto}
    body {background:#fafafa}
    nav,footer,main>:not(#try),#try>:not(.desk,.platforms,.chapters){display:none}
    #try {max-width:none;width:880px;margin:0 auto}
    .chapters {height:88px;display:flex;align-items:center;justify-content:center;gap:30px}
    .chapters span {display:flex;align-items:center;gap:8px;color:#737379;
      font-size:21px;font-weight:600;letter-spacing:-.025em;line-height:2.2}
    .chapters svg {width:23px;height:23px;stroke:currentColor;stroke-width:1.7;fill:none;
      stroke-linecap:round;stroke-linejoin:round}
    .chapters span.active {color:#171719}
    .chapters .active svg {color:#ed3628}
    .platforms {height:70px;margin:0;font-size:21px}
    .platforms small {font-size:18px;padding-left:10px}
    .platforms small.shortcut {padding:2px 10px;margin-left:10px;background:#171719;color:white;
      border-radius:7px;font-weight:560}
    .file,.receipt {font-size:17px}
    .receipt {width:185px}
    .receipt progress {appearance:none;border:0}
    progress::-webkit-progress-bar {background:#e3e3e5;border-radius:8px}
    progress::-webkit-progress-value {background:#ed3628;border-radius:8px}
    .file span:last-child {border-radius:6px}
    .editor input {caret-color:transparent}
    * {transition:none!important;outline:none!important}
  `});
  await page.evaluate(async zh => {
    const $ = s => document.querySelector(s);
    const names = zh ? ['跨屏拖放','复制粘贴','键鼠跟随','滚轮方向'] :
                       ['Drag & drop','Copy & paste','Keyboard & mouse','Scrolling'];
    const chapters = document.createElement('div');
    chapters.className = 'chapters';
    const icons = ['files',null,'keys','wheel'];
    const steps = names.map((name,i) => {
      const tab = document.createElement('span');
      if (icons[i]) tab.append($('[data-scene='+icons[i]+'] svg').cloneNode(true));
      else tab.innerHTML = '<svg viewBox="0 0 24 24"><rect x="8" y="8" width="13" height="13" rx="2"/><path d="M15 5V4a1 1 0 0 0-1-1H4a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h1"/></svg>';
      tab.append(name);
      chapters.append(tab);
      return tab;
    });
    $('#try').prepend(chapters);
    await document.fonts.ready;
    const wallpaper = new Image();
    wallpaper.src = 'ridge.jpg';
    await wallpaper.decode();
    const [mac,linux] = document.querySelectorAll('.platforms small');
    const shortcut = (label, text) => {
      label.textContent = text;
      label.classList.add('shortcut');
    };
    const check = (ok,what) => { if (!ok) throw Error('Demo changed at ' + what); };
    window.scene = time => {
      // Lead with the file handoff, then copy it back to the first screen.
      if (time === 450) {
        $('#play').click();
        advance(2900);
        advance(2300);
      }
      advance(50);
      const index = time < 3650 ? 0 : time < 6750 ? 1 : time < 9650 ? 2 : 3;
      steps.forEach((el,i) => el.classList.toggle('active',i === index));
      if (time === 3650) {
        check(!$('.linux .file').hidden,'drop');
        $('#copy').click();
        shortcut(linux, 'Ctrl + C');
      }
      if (time === 4550) {
        $('#paste').click();
        shortcut(mac,'⌘ V');
      }
      if (time === 5750) {
        check(!$('.mac .file').hidden && !$('.linux .file').hidden, 'paste');
        for (const label of [mac, linux]) {
          label.classList.remove('shortcut');
          label.textContent = zh ? '已保留' : 'Saved';
        }
      }
      if (time === 6750) $('#play').click();
      if (time === 9400) check($('.linux input').value === '你好！','keyboard');
      if (time === 11600) {
        check($('.linux output').value === '13:00','reverse');
        $('#reverse').click();
      }
      if (time === 12400) $('[data-step="-1"]').click();
      if (time === 13300) check($('.mac output').value === $('.linux output').value,'alignment');
    };
  }, lang === 'zh');
  // Force a first layout before recording the poster.
  await page.screenshot();
  for (let ms = 0; ms < end; ms += step) {
    await page.evaluate(time => window.scene(time), ms);
    await page.screenshot({path:join(folder,String(ms/step).padStart(3,'0')+'.png'),caret:'hide'});
  }
  await page.close();
}

async function render() {
  const browser = await chromium.launch({args:['--disable-gpu','--force-color-profile=srgb']});
  try {
    for (const lang of ['zh','en']) {
      const folder = mkdtempSync(join(tmpdir(),'inputbridge-frames-'));
      try {
        await capture(browser,lang,folder);
        const output = join(dest,'demo-'+lang);
        const filter = 'split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle';
        execFileSync('ffmpeg',['-loglevel','error','-y','-framerate',String(1000/step),'-i',
          join(folder,'%03d.png'),'-filter_complex',filter,'-loop','0',output+'.gif']);
        copyFileSync(join(folder,'000.png'),output+'.png');
        console.log(lang, 'complete');
      } finally {
        rmSync(folder,{recursive:true,force:true});
      }
    }
  } finally {
    await browser.close();
  }
}
render().catch(err => { console.error(err); process.exitCode = 1; });

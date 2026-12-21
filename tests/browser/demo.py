"""Optional browser regression suite for the static demo. Requires Playwright + Chromium."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

SITE = Path(__file__).resolve().parents[2] / 'site/dist'


def inputs(page):
    left, right = (page.locator(s + ' input') for s in ('.mac', '.linux'))
    page.click('[data-scene=keys]')
    expect(left).to_be_focused()
    page.keyboard.type('Hello')
    right.hover()
    expect(right).to_be_focused()
    page.keyboard.insert_text('你好')
    left.hover()
    page.keyboard.type('!')
    expect(left).to_have_value('Hello!')
    expect(right).to_have_value('你好')
    left.dispatch_event('compositionstart')
    right.hover()
    expect(left).to_be_focused()
    left.dispatch_event('compositionend')
    page.click('#reset')
    expect(right).to_have_value('')
    expect(left).to_have_value('')


def wheel(page):
    page.click('[data-scene=wheel]')
    dials = page.locator('output')
    expect(dials).to_have_text(['12:00', '12:00'])
    page.hover('.mac .dial')
    page.mouse.wheel(0, 160)
    expect(dials).to_have_text(['14:00', '14:00'])
    page.click('#reverse')
    expect(dials).to_have_text(['14:00', '10:00'])
    page.click('#smooth')
    page.keyboard.press('ArrowDown')
    expect(dials).to_have_text(['15:00', '09:00'])
    page.click('#smooth')
    # During a single frame the Linux dial jumps, but the Mac has yet to glide.
    times = page.evaluate("""() => {
        document.querySelector('[data-step="1"]').click()
        return Array.from(document.querySelectorAll('output'), el => el.value)
    }""")
    assert times[0] != '15:00' and times[1] == '09:00', times
    expect(dials).to_have_text(['15:00', '09:00'])
    page.click('#reset')
    expect(dials).to_have_text(['12:00', '12:00'])
    page.hover('.linux .dial')
    page.mouse.wheel(0, -160)
    expect(dials).to_have_text(['10:00', '10:00'])
    page.evaluate("""() => {
        for (let i=0; i<15; ++i) document.querySelector('[data-step="1"]').click();
    }""")
    expect(dials).to_have_text(['24:00','24:00'])
    assert page.locator('.dial').first.evaluate("""el =>
        el.dispatchEvent(new WheelEvent("wheel", {bubbles:true, cancelable:true, deltaY:80}))""")


def files(page):
    page.click('[data-scene=files]')
    page.click('#copy')
    page.keyboard.press('Escape')
    expect(page.locator('#paste')).to_be_disabled()
    page.locator('.mac .file').drag_to(page.locator('.linux .target'))
    expect(page.locator('.linux .file')).to_be_visible()
    page.locator('.linux .file').drag_to(page.locator('.mac .target'))
    expect(page.locator('.mac .file')).to_be_visible()
    page.click('#copy')
    page.click('#paste')
    expect(page.locator('.file:visible')).to_have_count(2)
    page.click('#reset')
    expect(page.locator('.file:visible')).to_have_count(1)


def mobile(page):
    page.tap('[data-scene=keys]')
    page.tap('.linux .editor')
    page.tap('[data-type="你好"]')
    page.tap('.mac .editor')
    page.tap('[data-type="Hi"]')
    expect(page.locator('.linux input')).to_have_value('你好')
    expect(page.locator('.mac input')).to_have_value('Hi')
    page.tap('[data-scene=wheel]')
    page.tap('#reverse')
    page.tap('[data-step="1"]')
    expect(page.locator('output')).to_have_text(['15:00','09:00'])
    page.tap('[data-scene=files]')
    page.tap('.file:visible')
    page.tap('.linux .target')
    expect(page.locator('.linux .file')).to_be_visible()


def tour(page):
    page.click('#play')
    expect(page.locator('.desk')).to_have_attribute('data-mode','keys')
    page.wait_for_function("document.querySelector('.linux input').value === '你好！'")
    expect(page.locator('.desk')).to_have_attribute('data-mode','wheel')
    page.wait_for_function("document.querySelector('.mac output').value === '15:00' && "
                           "document.querySelector('.linux output').value === '09:00'")
    expect(page.locator('.desk')).to_have_attribute('data-mode','files')
    expect(page.locator('.linux .file')).to_be_visible()
    page.click('#play')
    page.click('[data-scene=wheel]')
    page.click('#reverse')
    expect(page.locator('output')).to_have_text(['14:00','10:00'])
    page.emulate_media(reduced_motion='reduce')
    page.click('#play')
    expect(page.locator('.linux .file')).to_be_visible(timeout=1500)


if __name__ == '__main__':
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for phone in (False, True):
            page = browser.new_page(has_touch=phone, is_mobile=phone,
                                    viewport={'width':390 if phone else 1280, 'height':844})
            errors = []
            page.on('pageerror', lambda e: errors.append(e))
            for language in ('index-zh.html','index.html'):
                page.goto((SITE/language).as_uri())
                for scene in ('keys', 'wheel'):
                    page.goto((SITE/language).as_uri() + '#try-' + scene)
                    expect(page.locator('.desk')).to_have_attribute('data-mode', scene)
                page.goto((SITE/language).as_uri() + '#try')
                expect(page.locator('.desk')).to_have_attribute('data-mode', 'files')
                page.locator('#try').evaluate("el => el.scrollIntoView({behavior:'instant'})")
                page.set_default_timeout(4000)
                for check in ([mobile] if phone else [inputs, wheel, files]):
                    check(page)
                    print(language, check.__name__, 'OK', flush=True)
            if not phone:
                tour(page)
                print('tour and reduced motion OK', flush=True)
            assert not errors, errors
            page.close()
        browser.close()

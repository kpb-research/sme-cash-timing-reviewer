"""CI-only Chromium walkthrough, with non-loopback browser requests blocked."""
import subprocess,sys,time,urllib.request
from playwright.sync_api import sync_playwright,expect
URL='http://127.0.0.1:18767'
def main():
    server=subprocess.Popen([sys.executable,'-B','-m','examples.reviewer','--serve','--port','18767'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for i in range(60):
            try:
                with urllib.request.urlopen(URL+'/',timeout=1) as r:assert r.status==200
                break
            except OSError:time.sleep(.1)
        else:raise RuntimeError('Server did not start')
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True)
            for width in (1280,390):
                context=browser.new_context(viewport={'width':width,'height':900});page=context.new_page();external=[];errors=[]
                def route(r):
                    if r.request.url.startswith(URL+'/'):r.continue_()
                    else:external.append(r.request.url);r.abort()
                context.route('**/*',route);page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto(URL+'/');cards=page.locator('#results section');expect(cards).to_have_count(2);expect(cards.nth(0)).to_contain_text('CONDITIONAL PLAN');expect(cards.nth(1)).to_contain_text('DEFER');expect(cards.nth(1)).to_contain_text('Rp 1,600,000');expect(cards.nth(0)).to_contain_text('Rp 12,900,000');expect(cards.nth(1)).to_contain_text('Rp 12,900,000')
                page.locator('#paid').fill('2026-09-30');page.locator('#apply').click();expect(cards.nth(1)).to_contain_text('CONDITIONAL PLAN');expect(cards.nth(1)).to_contain_text('Rp 12,900,000');expect(page.locator('body')).to_contain_text('Same-day receipts are assumed before debits')
                page.locator('#rights').select_option('blocked');page.locator('#apply').click();expect(cards.nth(1)).to_contain_text('ASK');expect(cards.nth(1)).to_contain_text('UNKNOWN');expect(cards.nth(1)).to_contain_text('Rp 2,000,000')
                page.locator('#paid').fill('2026-09-01');page.locator('#apply').click();expect(page.locator('#error')).to_contain_text('Choose a valid date');expect(cards.nth(1)).to_contain_text('ASK')
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'),f'Overflow at {width}';assert not external and not errors,(external,errors);context.close();print(f'Chromium {width}px: date correction, conditional same-day, unknown rights, invalid input, no external requests or overflow')
            browser.close()
    finally:server.terminate();server.wait(timeout=10)
if __name__=='__main__':main()

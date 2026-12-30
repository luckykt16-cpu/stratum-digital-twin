"""Optional smoke test. Use only a disposable test instance: this test creates fixtures and saves a scenario."""
import os, sys, base64, csv, io
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend"))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend/tests"))
from fixtures import fixture_rows
from playwright.sync_api import sync_playwright
url=os.getenv('STRATUM_TEST_URL','http://127.0.0.1:8765')
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1000})
    errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    def nav(name):
        target=page.locator(f'nav button[data-page="{name}"]')
        if not target.is_visible():
            page.locator('#more').click()
        target.click()
    def settings():
        if not page.locator('#settings').is_visible():
            page.locator('#account').click()
    if os.getenv('STRATUM_DISPOSABLE_TEST')!='1':
        raise RuntimeError('Set STRATUM_DISPOSABLE_TEST=1 only for a disposable empty workspace.')
    assert not page.request.get(url+'/api/v1/overview').json()['monthly'], 'Refusing to modify a populated workspace'
    csv_text=io.StringIO(); writer=csv.writer(csv_text)
    writer.writerow(['date','product','quantity','revenue','cost','expense'])
    for d,p,q,r,c,e in fixture_rows(): writer.writerow([d,p,q,r/100,c/100,e/100])
    r=page.request.post(url+'/api/v1/import',data={'filename':'fixture.csv','content':base64.b64encode(csv_text.getvalue().encode()).decode(),'name':'Test fixture business','currency':'USD','confirm_replace':True})
    assert r.ok
    page.goto(url);page.locator('#business').filter(has_text='Test fixture business').wait_for()
    page.screenshot(path='/tmp/stratum-desktop.png',full_page=True)
    profit=page.locator('#metrics .metric').filter(has_text='Profit')
    expected=sum(row[3]-row[4]-row[5] for row in fixture_rows())/100
    profit.locator('strong').filter(has_text=f'${expected:,.2f}').wait_for()
    profit.click()
    page.locator('#drill-body summary').filter(has_text='Monthly amounts').click()
    page.locator('#drill-body').get_by_text('Jan 2026',exact=True).wait_for()
    page.locator('#drill-close').click()
    page.locator('#cost-shift').press('ArrowRight')
    page.locator('#shift-value').filter(has_text='1%').wait_for()
    page.locator('#cost-reset').click()
    page.locator('#ai-brief').click()
    page.locator('#drawer').get_by_text('Selected model').wait_for()
    page.locator('#close-drawer').click()
    page.locator('#quick').click()
    page.locator('#drawer-body .value').wait_for()
    page.locator('#drawer-body').get_by_role('button',name='Open in Decision Lab').wait_for()
    page.get_by_role('button',name='Open in Decision Lab').click()
    page.locator('#comparison-table').get_by_text('Quick scenario',exact=True).wait_for()
    nav('twin-page');page.locator('#twin-month').filter(has_text='2026-12').wait_for()
    page.locator('#timeline').press('Home');page.locator('#twin-month').filter(has_text='2026-01').wait_for()
    page.get_by_role('button',name='Pricing',exact=False).click()
    nav('forecast');page.locator('#run-forecast').click();page.locator('#forecast-model').get_by_text('Selected model').wait_for()
    nav('simulation');page.locator('#preset').select_option('demand');page.locator('#run-simulation').click()
    page.locator('#comparison-table').get_by_text('Demand shock',exact=True).wait_for()
    page.locator('#save-simulation').click();page.get_by_text('Scenario saved.').wait_for()
    nav('history');page.locator('#history-list').get_by_text('Demand shock',exact=True).wait_for()
    nav('council');page.locator('#run-council').click();page.get_by_role('heading',name='ORION').wait_for()
    nav('copilot');page.locator('#question').fill('What are the risks?');page.locator('#ask').click()
    page.locator('#conversation').get_by_text('Calculated evidence',exact=False).first.wait_for()
    nav('data');page.locator('#file').set_input_files('backend/tests/upload-fixture.csv')
    page.locator('#preview').click();page.locator('#import:enabled').wait_for()
    nav('overview')
    settings()
    with page.expect_download() as download:page.locator('#export').click()
    assert download.value.suggested_filename=='stratum-report.json'
    settings()
    page.locator('#theme').click();assert page.locator('body').evaluate("(el)=>el.classList.contains('light')")
    page.locator('#theme').click()
    nav('overview')
    page.set_viewport_size({'width':390,'height':844});page.screenshot(path='/tmp/stratum-mobile.png',full_page=True)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'mobile horizontal overflow'
    assert not errors, errors
    print('PASS: overview, twin, forecast, simulation, history, council, copilot, import preview, report download, themes, mobile layout; no page errors')
    browser.close()

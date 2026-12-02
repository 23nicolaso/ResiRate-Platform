const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { chromium } = require(path.join(process.env.RESIRATE_NODE_MODULES || '', 'playwright'));
const base = process.argv[2];
const output = path.resolve('docs/verification');
const fixtures = JSON.parse(fs.readFileSync(path.join(output, 'browser-fixtures.json')));

(async () => {
  const browser = await chromium.launch({headless:true, executablePath:process.env.RESIRATE_BROWSER || undefined});
  const results = [];
  let activePage;
  try {
    for (const [index, viewport] of [{width:1280,height:900},{width:390,height:844}].entries()) {
      const context = await browser.newContext({viewport, isMobile:index === 1, hasTouch:index === 1});
      const page = await context.newPage();
      page.setDefaultTimeout(10000);
      activePage = page;
      const errors = [];
      page.on('pageerror', e => errors.push(e.message));
      const fixture = fixtures.buildings[index];
      let pagesChecked = 0;
      async function check(name) {
        await page.waitForLoadState('networkidle');
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false, name + ' horizontal overflow');
        const unnamed = await page.locator('main input:not([type=hidden]):not([type=submit]), main select, main textarea').evaluateAll(els => els.filter(el => !el.labels?.length && !el.getAttribute('aria-label') && !el.getAttribute('aria-labelledby')).map(el => el.name));
        assert.deepEqual(unnamed, [], name + ' controls need labels');
        fs.mkdirSync(path.join(output,'screenshots'),{recursive:true});
        await page.screenshot({path:path.join(output,'screenshots',`${index}-${name}.png`),fullPage:true});
        pagesChecked++;
      }
      async function go(url) { await page.goto(base + url); }
      async function activate(locator) {
        await locator.focus();
        await Promise.all([page.waitForNavigation({waitUntil:'domcontentloaded'}), page.keyboard.press('Enter')]);
      }
      async function login(username) {
        await go('/accounts/login/');
        await page.getByLabel('Username').fill(username);
        await page.getByLabel('Password').first().fill('Cobalt-River-4827!');
        await activate(page.getByRole('button',{name:'Log in',exact:true}));
        await page.waitForURL('**/accounts/');
      }
      async function logout() {
        const form = page.locator('form[action="/accounts/logout/"]');
        await Promise.all([page.waitForNavigation({waitUntil:'domcontentloaded'}), form.evaluate(f => f.requestSubmit())]);
        await page.waitForURL(base + '/');
      }
      await go('/');
      await page.keyboard.press('Tab');
      assert.match(await page.locator(':focus').innerText(), /Skip to main content/);
      await page.keyboard.press('Enter');
      if (index === 1) {
        const toggle = page.getByRole('button',{name:'Toggle navigation'});
        await toggle.focus();
        await page.keyboard.press('Enter');
        await page.locator('#main-nav.show').waitFor();
        await page.keyboard.press('Tab');
        assert.match(await page.locator(':focus').innerText(), /Search buildings/);
        await page.keyboard.press('Enter');
        await page.waitForURL(base + '/');
      }
      await page.getByRole('combobox').fill('Browser Test');
      await page.getByRole('combobox').press('Enter');
      await page.waitForURL('**/?q=*');
      assert.match(await page.locator('main').innerText(), /Overall: 4.0\/5/);
      await check('search');
      // Resolve the chosen result even when a fresh lookup would fail.
      await page.route('**/api/addresses/suggestions/?*', route => route.abort());
      const result = page.locator('[data-open-address]').nth(index);
      await activate(result);
      assert.doesNotMatch(await page.locator('main').innerText(), /fixture-author/);
      await page.waitForURL(`**/buildings/${fixture.building}/`);
      await page.unroute('**/api/addresses/suggestions/?*');
      // Exercise autocomplete selection with arrow keys and Enter.
      await go('/');
      const search = page.getByRole('combobox');
      await search.fill(fixture.address);
      await page.locator('[role=option]').first().waitFor();
      for (let i=0;i<=index;i++) await search.press('ArrowDown');
      await search.press('Enter');
      await page.waitForURL(`**/buildings/${fixture.building}/`);
      await check('profile-guest');
      await go(`/buildings/${fixtures.empty}/`);
      assert.match(await page.locator('main').innerText(), /Insufficient rating information/);
      await go(`/buildings/${fixture.building}/reviews/new/`);
      await page.waitForURL('**/accounts/login/**');
      await go('/accounts/register/');
      await page.getByLabel('Username').fill(`browser-resident-${index}`);
      await page.getByLabel('Password').first().fill('Cobalt-River-4827!');
      await page.getByLabel('Password confirmation').fill('Cobalt-River-4827!');
      await activate(page.getByRole('button',{name:'Sign up',exact:true}));
      await page.waitForURL('**/accounts/');
      await go(`/buildings/${fixture.building}/reviews/new/`);
      await check('review-form');
      const scorePickers = page.locator('.score-picker');
      assert.ok(await scorePickers.count() > 0);
      for (const picker of await scorePickers.all()) {
        const notApplicable = picker.getByRole('radio', {name: 'Not applicable / no experience'});
        const score = await notApplicable.count() ? notApplicable : picker.getByRole('radio', {name: '4', exact: true});
        await score.focus();
        await page.keyboard.press('Space');
        assert.ok(await score.isChecked());
      }
      await page.getByLabel('Body').fill('Browser acceptance review');
      await page.getByLabel('Floor band').selectOption('middle');
      await page.getByLabel('Orientation').selectOption('courtyard');
      await activate(page.getByRole('button',{name:'Submit review',exact:true}));
      await page.waitForURL(`**/buildings/${fixture.building}/`);
      assert.match(await page.locator('main').innerText(), /Browser acceptance review/);
      await activate(page.getByRole('link',{name:'Edit',exact:true}).first());
      await page.getByLabel('Body').fill('Edited browser acceptance review');
      await activate(page.getByRole('button',{name:'Save changes',exact:true}));
      await page.waitForURL(`**/buildings/${fixture.building}/`);
      await activate(page.getByRole('link',{name:'Report an issue',exact:true}));
      await page.getByLabel('Title').fill('Browser elevator outage');
      await page.getByLabel('Category').selectOption('elevator');
      await page.getByLabel('Description').fill('Elevator unavailable this week');
      await check('issue-form');
      await activate(page.getByRole('button',{name:'Submit report',exact:true}));
      await page.waitForURL(`**/buildings/${fixture.building}/`);
      assert.match(await page.locator('main').innerText(), /Elevators/);
      await check('profile-contributions');
      await activate(page.getByRole('link',{name:'Report this review',exact:true}).first());
      await page.getByLabel('Reason').selectOption('spam');
      await check('report-form');
      await activate(page.getByRole('button',{name:'Send report',exact:true}));
      await page.waitForURL(`**/buildings/${fixture.building}/`);
      // The other seeded review is dismissed later.
      await activate(page.getByRole('link',{name:'Report this review',exact:true}).last());
      await page.getByLabel('Reason').selectOption('misleading');
      await activate(page.getByRole('button',{name:'Send report',exact:true}));
      await page.waitForURL(`**/buildings/${fixture.building}/`);
      const forbidden = await page.goto(base + '/moderation/');
      assert.equal(forbidden.status(),403);
      await go(`/buildings/${fixture.building}/`);
      await logout();
      await login('fixture-admin');
      await go('/moderation/');
      await check('moderation-queue');
      await activate(page.locator('main article a').first());
      await check('moderation-detail');
      await page.getByLabel('Decision').selectOption('removed');
      await activate(page.getByRole('button',{name:'Save decision',exact:true}));
      await page.waitForURL('**/moderation/');
      await activate(page.locator('main article a').first());
      await page.getByLabel('Decision').selectOption('dismissed');
      await activate(page.getByRole('button',{name:'Save decision',exact:true}));
      await page.waitForURL('**/moderation/');
      assert.match(await page.locator('main').innerText(), /No flagged content/);
      await go(`/buildings/${fixture.building}/`);
      assert.doesNotMatch(await page.locator('main').innerText(), /Edited browser acceptance review/);
      assert.match(await page.locator('main').innerText(), /Seeded resident experience/);
      assert.match(await page.locator('main').innerText(), /4.0/);
      await logout();
      await login(`browser-resident-${index}`);
      await go('/accounts/reviews/');
      await check('my-reviews');
      await activate(page.getByRole('link',{name:'Delete',exact:true}).first());
      await activate(page.getByRole('button',{name:/Delete/}).last());
      await page.waitForURL(`**/buildings/${fixture.building}/`);
      await go('/accounts/issues/');
      await check('my-issues');
      await activate(page.getByRole('link',{name:'Edit',exact:true}).first());
      await page.getByLabel('Category').selectOption('maintenance');
      await activate(page.getByRole('button',{name:'Save changes',exact:true}));
      await page.waitForURL(`**/buildings/${fixture.building}/`);
      await go('/accounts/issues/');
      await activate(page.getByRole('link',{name:'Delete',exact:true}).first());
      await activate(page.getByRole('button',{name:/Delete/}).last());
      await page.waitForURL(`**/buildings/${fixture.building}/`);
      assert.doesNotMatch(await page.locator('main').innerText(), /Browser elevator outage/);
      for(const url of ['/terms/','/guidelines/']) { await go(url); await check(url.includes('terms')?'terms':'guidelines'); }
      assert.deepEqual(errors,[]);
      results.push({engine:'Chromium',viewport,pages_checked:pagesChecked,keyboard_actions:true,horizontal_overflow:false,unlabelled_controls:0,javascript_errors:errors,flows:['guest search','direct address selection with autocomplete blocked','public author privacy','keyboard autocomplete','registration','login/logout','create/edit/delete review','create/edit/delete issue','report content','deny nonmoderator','remove/dismiss content','empty ratings','terms/guidelines']});
      await context.close();
    }
    fs.writeFileSync(path.join(output,'browser.json'),JSON.stringify({date:new Date().toISOString().slice(0,10),provider:'simulated NYC addresses',results},null,2)+'\n');
    console.log(JSON.stringify(results,null,2));
  } catch (error) {
    if (activePage && !activePage.isClosed()) {
      console.error('Failed page:', activePage.url(), await activePage.locator('body').innerText());
      await activePage.screenshot({path:path.join(output,'browser-failure.png'),fullPage:true});
    }
    throw error;
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode=1; });

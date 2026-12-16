import {chromium} from 'playwright';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';

const require = createRequire(import.meta.url);
const title = 'Browser-tested report ' + Date.now();
async function checkAccessibility(page) {
  await page.addScriptTag({path: require.resolve('axe-core')});
  const failures = await page.evaluate(async () => {
    const results = await globalThis.axe.run({runOnly: {type:'tag', values:['wcag2a','wcag2aa','wcag21aa','wcag22aa']}});
    return results.violations.filter(item => ['critical','serious'].includes(item.impact))
      .map(item=>({id:item.id, elements:item.nodes.map(node=>node.target)}));
  });
  assert.deepEqual(failures, [], 'Serious or critical accessibility violations');
}

const base = process.env.SMOKE_URL || 'http://127.0.0.1:3000';
const browser = await chromium.launch({channel: process.env.SMOKE_BROWSER || 'chrome'});
try {
  const owner = await browser.newPage({viewport: {width:360, height:844}});
  const reviewer = await browser.newPage();
  for (const [page, user] of [[owner,'contributor'],[reviewer,'reviewer']]) {
    page.on('requestfailed', request => console.error(request.method(), request.url(), request.failure()?.errorText));
    page.on('response', response => {
      if (response.url().includes('/api/') || response.url().includes('/_allauth/')) {
        console.log(response.status(), response.url(), response.headers().location || '');
      }
    });
    await page.goto(base+'/login');
    await page.getByLabel('Username').fill(user);
    await page.getByLabel('Password',{exact:true}).fill('smoke-only-pass-95');
    await page.getByRole('button',{name:'Sign in',exact:true}).click();
    try {
      await page.waitForURL('**/account', {timeout: 10000});
    } catch (error) {
      const message = await page.locator('p[role=alert]').textContent();
      throw new Error('Sign-in failed for disposable fixture: ' + (message || error.message));
    }
  }
  await owner.goto(base);
  await owner.keyboard.press('Tab');
  assert.equal(await owner.locator(':focus').textContent(), 'Skip to content');
  assert.ok(await owner.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth), 'Catalog overflows at 360px');
  await checkAccessibility(owner);
  await owner.getByRole('link',{name:'Smoke Test T14',exact:true}).click();
  await owner.getByRole('link',{name:'Add a report'}).click();
  await owner.getByLabel('Report title').fill(title);
  await owner.getByLabel('Distribution release').fill('Fedora 43');
  await owner.getByLabel('Tested kernel').fill('6.17.1');
  await owner.getByLabel('Test date').fill('2026-01-01');
  await owner.getByRole('button',{name:'Add feature'}).click();
  await owner.getByLabel('Feature',{exact:true}).fill('Wi-Fi');
  await owner.getByLabel('Outcome').selectOption('works');
  await owner.getByRole('button',{name:'Save and preview'}).click();
  await owner.getByRole('heading',{name:'Saved preview',exact:true}).waitFor();
  await owner.getByLabel('Upload evidence').setInputFiles({
    name:'test-log.txt', mimeType:'text/plain', buffer:Buffer.from('Disposable log'),
  });
  await owner.getByText('Evidence file saved',{exact:true}).waitFor();
  await owner.getByRole('button',{name:'Save and preview'}).click();
  await owner.getByRole('button',{name:'Submit for review'}).click();
  await owner.getByText(/is awaiting review/).waitFor();
  await reviewer.goto(base+'/moderation');
  await reviewer.getByRole('heading',{name:title,exact:true}).waitFor();
  await reviewer.getByLabel('Decision reason').fill('Verified browser smoke fixture');
  await reviewer.getByRole('button',{name:'Approve',exact:true}).click();
  await reviewer.getByText('Decision recorded.').waitFor();
  await owner.goto(base+'/account');
  const contribution = owner.getByRole('listitem').filter({hasText:title});
  await contribution.getByRole('link',{name:'Public report'}).click();
  await owner.getByRole('heading',{name:title,exact:true}).waitFor();
  assert.equal(await owner.getByText('Wi-Fi',{exact:true}).count(),1);
  assert.equal(await owner.getByRole('link',{name:'test-log.txt',exact:true}).count(),1);
  await owner.getByText('100 / 100',{exact:true}).waitFor();
  const publicUrl = owner.url();
  await owner.getByLabel('Comment',{exact:true}).fill('Browser test discussion.');
  await owner.getByRole('button',{name:'Post comment'}).click();
  await owner.getByText('Comment posted.',{exact:true}).waitFor();
  await checkAccessibility(owner);
  await owner.goto(base+'/account');
  await owner.getByRole('listitem').filter({hasText:title}).getByRole('button',{name:'Retract report'}).click();
  await owner.getByLabel('Reason',{exact:true}).fill('Dispose browser test report');
  await owner.getByRole('button',{name:'Confirm retraction'}).click();
  await owner.getByRole('listitem').filter({hasText:title}).getByText('Retracted',{exact:true}).first().waitFor();
  const response = await owner.goto(publicUrl);
  assert.equal(response.status(),404);
  await owner.goto(base+'/contributors');
  await owner.getByRole('link',{name:'contributor',exact:true}).click();
  await owner.getByRole('heading',{name:'contributor',exact:true}).waitFor();
  await owner.getByText('1 earned',{exact:false}).waitFor();

  const groupTitle = 'Smoke adapter reconnect ' + Date.now();
  await owner.goto(base+'/groups/new');
  await owner.getByLabel('Find a component').fill('Smoke adapter');
  await owner.getByRole('button',{name:'Look up components'}).click();
  await owner.getByLabel('Component',{exact:true}).selectOption({label:'Smoke adapter'});
  await owner.getByLabel('Distribution release').selectOption({label:'Smoke Linux 1'});
  await owner.getByLabel('Group title').fill(groupTitle);
  await owner.getByLabel('What is the issue?').fill('The fixture adapter drops its connection after suspend.');
  await owner.getByRole('button',{name:'Send proposal'}).click();
  await owner.getByText('Your proposal is awaiting moderator review.').waitFor();

  await reviewer.goto(base+'/moderation/groups');
  const group = reviewer.getByRole('article').filter({hasText:groupTitle});
  await group.getByLabel('Decision reason').fill('Reproducible fixture issue.');
  await group.getByRole('button',{name:'Open group'}).click();
  await reviewer.getByText('Group opened.',{exact:true}).waitFor();
  await owner.goto(base+'/groups');
  await owner.getByRole('link',{name:groupTitle,exact:true}).click();
  await owner.getByRole('button',{name:'Join group'}).click();
  await owner.getByLabel('Public message').fill('The fixture reconnects after disabling power save.');
  await owner.getByRole('button',{name:'Post message'}).click();
  await owner.getByText('Message posted.',{exact:true}).waitFor();
  await checkAccessibility(owner);
  console.log('Browser workflow passed through report scores, reputation, support group approval, membership and messaging. Automated accessibility checks passed.');
} finally {
  await browser.close();
}

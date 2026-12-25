import { open, sleep } from './lib.mjs'; const t = await open(), p = await t.page();
await p.waitForSelector('#auth form'); await sleep(600); await t.shot(p, '1-account');
await p.type('[name=email]', 'Test.Person@gmail.com'); await p.click('#auth .main'); await p.waitForFunction(() => document.body.dataset.view === 'home', { timeout: 15000 });
await p.waitForFunction(() => window.__app.S.map, { timeout: 20000 }); await sleep(1500); await t.idle(p); await sleep(1200); await t.shot(p, '2-home');
await p.click('#openSearch'); await p.type('#q', 'lambasingi'); await sleep(500); await t.shot(p, '3-search'); await p.click('#results button'); await sleep(1200); await t.idle(p); await t.shot(p, '4-place');
await p.click('[data-a=go]'); await p.waitForFunction(() => window.__app.S.routes.length && Object.keys(window.__app.S.times).length === 4, { timeout: 20000 }); await sleep(1200); await t.idle(p); await sleep(400); await t.shot(p, '5-plan');
console.log(await p.evaluate(() => ({ times: window.__app.S.times, n: window.__app.S.routes.length, text: document.querySelector('#routes').innerText })));
await p.click('#stepsBtn'); await sleep(300); await t.shot(p, '6-steps'); console.log('errors', t.errors); await t.close();

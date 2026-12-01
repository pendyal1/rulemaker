const {test,expect}=require('@playwright/test');
async function interpret(page){await page.getByRole('button',{name:'Interpret my rule'}).click();await expect(page.locator('#interpretation')).toBeVisible();}
async function run(page){await page.getByRole('button',{name:'Approve rule & run teams'}).click();await expect(page.locator('#results')).toBeVisible({timeout:150000});await expect(page.locator('#run-state')).toHaveText('SEARCH COMPLETE');}
async function approveRevision(page){await page.getByRole('button',{name:'Approve revision & compare'}).click();await expect(page.locator('#comparison-panel')).toBeVisible({timeout:150000});await expect(page.locator('#run-state')).toHaveText('COMPARISON COMPLETE');}
test('full design cycle: interpretation, original approval, live chart, revision approval, comparison',async({page})=>{
 const errors=[];page.on('pageerror',e=>errors.push(e.message));await page.goto('/');
 await expect(page.getByRole('heading',{name:'Write the rule. Find the edge.'})).toBeVisible();
 await page.screenshot({path:'docs/workshop.png',fullPage:false});
 await expect(page.locator('#approve-button')).toBeHidden();await interpret(page);
 await expect(page.locator('#rule-summary')).toContainText('≥ 2');await expect(page.locator('#results')).toBeHidden();await run(page);
 await expect(page.locator('#team-cards .team-card')).toHaveCount(3);
 await expect(page.locator('#findings')).toContainText('did not increase');
 await expect(page.locator('#revision-state')).toHaveText('YOUR APPROVAL NEEDED');await expect(page.locator('#comparison-panel')).toBeHidden();
 await page.locator('#lap-slider').press('Home');for(let i=0;i<20;i++)await page.locator('#lap-slider').press('ArrowRight');await expect(page.locator('#lap-value')).toHaveText('21');await expect(page.locator('#lap-inspector')).toContainText('PIT');
 await page.getByRole('button',{name:'Hypothetical baseline',exact:true}).click();await expect(page.locator('#findings')).toContainText('Hypothetical reference rule');
 await page.getByRole('button',{name:'Your rule',exact:true}).click();await approveRevision(page);
 await expect(page.locator('#active-rule')).toContainText('APPROVED REVISION');await expect(page.locator('#active-rule')).toContainText('stint ≥10');await expect(page.locator('#comparison')).toContainText('Compound disagreement');await expect(page.locator('#comparison-verdict')).toContainText('six perturbed models');
 await page.locator('#team-cards').scrollIntoViewIfNeeded();await page.screenshot({path:'docs/strategy-search.png',fullPage:false});
 await page.locator('#comparison-panel').scrollIntoViewIfNeeded();await page.screenshot({path:'docs/comparison.png',fullPage:false});
 const download=page.waitForEvent('download');await page.getByRole('button',{name:'Download evidence JSON'}).click();expect((await download).suggestedFilename()).toBe('rulemaker-evidence.json');
 expect(errors).toEqual([]);
});
test('all compounds scenario improves the minimum-stint proxy under approved revision',async({page})=>{
 await page.goto('/');await page.locator('[data-scenario="1"]').click();await interpret(page);await run(page);
 await expect(page.locator('#metrics')).toContainText('13');await expect(page.locator('#revision-title')).toContainText('15');await approveRevision(page);
 await expect(page.locator('#metrics')).toContainText('15');await expect(page.locator('#comparison')).toContainText('Shortest selected stint');
});
test('pit window scenario and contradictory rule rejection',async({page})=>{
 await page.goto('/');await page.locator('[data-scenario="2"]').click();await interpret(page);await expect(page.locator('#rule-summary')).toContainText('L20–40');await run(page);
 await expect(page.locator('#team-cards')).toContainText('31 / 26');
 await page.locator('#rule-text').fill('Require two stops between laps 20 and 25 with a minimum stint of 10 laps.');
 await expect(page.locator('#interpretation')).toBeHidden();await page.getByRole('button',{name:'Interpret my rule'}).click();await expect(page.locator('#error')).toBeVisible();await expect(page.locator('#approve-button')).toBeHidden();
});
test('mobile layout, labels, keyboard focus and no horizontal page overflow',async({page})=>{
 await page.setViewportSize({width:390,height:844});await page.goto('/');
 await expect(page.getByLabel('Propose a sporting rule')).toBeVisible();await expect(page.locator('.editor h2')).toContainText('want to');await expect(page.locator('.method-intro h2')).toContainText('model. Explicit');
 const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth);expect(overflow).toBe(false);
 await page.screenshot({path:'docs/mobile.png',fullPage:true});
 await page.keyboard.press('Tab');await expect(page.getByRole('link',{name:'Skip to the rule workshop'})).toBeFocused();
});
test('unsupported clauses and script-like input remain text',async({page})=>{
 await page.goto('/');await page.locator('#rule-text').fill('Require two stops and enable DRS <script>alert(1)</script>');
 await page.getByRole('button',{name:'Interpret my rule'}).click();await expect(page.locator('#error')).toBeVisible();
 await expect(page.locator('#approve-button')).toBeHidden();
});

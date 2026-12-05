import {test, expect} from '@playwright/test';

test('lost committed add response survives reload and retry without duplicate quantity', async ({page}) => {
  await page.goto('/');
  await expect(page.getByRole('status')).toContainText('Found');
  let original;
  await page.route('**/cart/add', async route => {
    original = route.request().postDataJSON();
    // The real server commits before we simulate the lost browser response.
    const response = await route.fetch();
    expect(response.ok()).toBeTruthy();
    await route.abort();
  });
  await page.locator('.card').first().getByRole('button', {name: 'Add to local cart'}).click();
  await expect(page.locator('#pending')).toBeVisible();
  await expect(page.locator('#error')).toContainText('Keep original request');
  await expect(page.locator('.card').first().getByRole('button', {name: 'Add to local cart'})).toBeDisabled();
  await page.reload();
  await expect(page.locator('#pending-id')).toHaveText(original.operation_id);
  await page.unroute('**/cart/add');
  await page.getByRole('button', {name: 'Retry same operation'}).click();
  await expect(page.locator('#pending')).toBeHidden();
  await page.getByRole('button', {name: /Your cart/}).click();
  await expect(page.getByRole('spinbutton', {name: /Quantity for/})).toHaveValue('1');
});

test('lost assistant response replays registered request without another add', async ({page}) => {
  await page.goto('/');
  await expect(page.getByRole('status')).toContainText('Found');
  await page.getByRole('button', {name: 'Use VoiceCart'}).click();
  await page.getByLabel('Type a request').fill('cheapest black backpack under 2000 and add');
  let original;
  await page.route('**/query', async route => {
    original = route.request().postDataJSON();
    const response = await route.fetch();
    expect((await response.json()).code).toBe('added');
    await route.abort();
  });
  await page.getByRole('button', {name: 'Send request'}).click();
  await expect(page.locator('#assistant-status')).toContainText('Keep original request');
  await page.reload();
  await expect(page.locator('#pending-id')).toHaveText(original.request_id);
  await page.unroute('**/query');
  await page.getByRole('button', {name: 'Retry same operation'}).click();
  await expect(page.getByRole('status')).toContainText('Added 1');
  await expect(page.locator('#pending')).toBeHidden();
  await page.getByRole('button', {name: /Your cart/}).click();
  await expect(page.getByRole('spinbutton', {name: /Quantity for/})).toHaveValue('1');
});

test('a response in progress stays distinct from an unresolved add, which can be checked in VoiceCart', async ({page}) => {
  await page.goto('/');
  await expect(page.getByRole('status')).toContainText('Found');
  await page.getByRole('button', {name:'Use VoiceCart'}).click();
  const voice = page.getByRole('dialog', {name:'Ask VoiceCart'});
  await voice.getByLabel('Type a request').fill('cheapest black backpack under 2000 and add');
  let disconnect;
  const hold = new Promise(resolve => { disconnect = resolve; });
  let original;
  await page.route('**/query', async route => {
    original = route.request().postDataJSON().request_id;
    const response = await route.fetch();
    expect((await response.json()).code).toBe('added');
    await hold;
    await route.abort();
  });
  await voice.getByRole('button', {name:'Send request'}).click();
  await expect(voice.locator('#assistant-status')).toContainText('Processing your request');
  await expect(voice.getByRole('button', {name:'Stop and check request'})).toBeHidden();
  disconnect();
  const recover = voice.getByRole('button', {name:'Stop and check request'});
  await expect(recover).toBeVisible();
  const statusRequest = page.waitForRequest(request=>request.url().endsWith('/query/status'));
  await recover.click();
  expect((await statusRequest).postDataJSON()).toEqual({request_id:original, turn_id:expect.any(String), cancel:true});
  await expect(voice.locator('#assistant-status')).toContainText('Added 1');
  await expect(voice.getByRole('button', {name:'Send request'})).toBeEnabled();
  await expect(page.locator('#cart-count')).toHaveText('1');
});

test('desktop and narrow layouts retain readable controls and visible result area', async ({page}) => {
  await page.setViewportSize({width:1440, height:1000});
  await page.goto('/');
  await expect(page.getByRole('status')).toContainText('Found');
  await page.screenshot({path:'.local/ui-desktop.png', fullPage:true});
  const results = await page.locator('#results').boundingBox();
  expect(results.y).toBeLessThan(700);
  await page.setViewportSize({width:390,height:844});
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await page.screenshot({path:'.local/ui-mobile.png', fullPage:true});
});

test('cart history and quantity controls wrap without colliding', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('status')).toContainText('Found');
  await page.locator('.card').first().getByRole('button', { name: 'Add to local cart' }).click();
  await expect(page.getByRole('status')).toContainText('Added 1');
  await page.getByRole('button', { name: /Your cart/ }).click();
  const cart = page.getByRole('dialog', { name: 'Your local cart' });
  const quantity = cart.getByRole('spinbutton', { name: /Quantity for/ });
  await quantity.fill('');
  await cart.getByRole('button', { name: 'Update quantity' }).click();
  expect(await quantity.evaluate(input => input.validity.valueMissing)).toBe(true);
  expect((await (await page.request.get('/api/local/cart')).json()).items[0].quantity).toBe(1);
  for (const width of [1440, 390, 320]) {
    await page.setViewportSize({ width, height: 850 });
    const row = cart.locator('.operation-row').first();
    const boxes = await row.evaluate(node => {
      const metadata = node.querySelector('.operation-meta').getBoundingClientRect();
      const action = node.querySelector('button').getBoundingClientRect();
      return { separate: metadata.right < action.left || metadata.bottom < action.top,
        fits: node.scrollWidth <= node.clientWidth && node.closest('dialog').scrollWidth <= node.closest('dialog').clientWidth };
    });
    expect(boxes).toEqual({ separate: true, fits: true });
  }
  await cart.getByRole('button', { name: 'Verify this operation' }).first().click();
  await expect(cart.locator('#cart-status')).toContainText('committed and verified');
  await expect(quantity).toHaveValue('1');
});

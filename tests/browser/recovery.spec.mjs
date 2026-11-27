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
  await page.getByLabel(/Shopping assistant/).check();
  await page.getByLabel('Product, category or purpose').fill('cheapest black backpack under 2000 and add');
  let original;
  await page.route('**/query', async route => {
    original = route.request().postDataJSON();
    const response = await route.fetch();
    expect((await response.json()).code).toBe('added');
    await route.abort();
  });
  await page.getByRole('button', {name: 'Find products'}).click();
  await expect(page.locator('#error')).toContainText('Keep original request');
  await page.reload();
  await expect(page.locator('#pending-id')).toHaveText(original.request_id);
  await page.unroute('**/query');
  await page.getByRole('button', {name: 'Retry same operation'}).click();
  await expect(page.getByRole('status')).toContainText('Added 1');
  await expect(page.locator('#pending')).toBeHidden();
  await page.getByRole('button', {name: /Your cart/}).click();
  await expect(page.getByRole('spinbutton', {name: /Quantity for/})).toHaveValue('1');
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

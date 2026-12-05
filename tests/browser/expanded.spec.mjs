import {test, expect} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

test('expanded fixture presents local photos and a confirmed ordinal receipt', async ({page}) => {
    await page.setViewportSize({width:390,height:850});
    await page.goto('/');
    const photo = page.locator('#results img').first();
    await photo.scrollIntoViewIfNeeded();
    await photo.evaluate(image => image.decode());
    await expect(page.getByRole('status')).toContainText('Found');
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);

    await page.getByRole('button', {name:'Use VoiceCart'}).click();
    const assistant = page.getByRole('dialog',{name:'Ask VoiceCart'});
    await assistant.getByLabel('Type a request').fill('find backpack');
    await assistant.getByRole('button',{name:'Send request'}).click();
    await page.getByRole('button',{name:'Confirm list'}).click();
    await page.getByRole('button',{name:'Continue with VoiceCart'}).click();
    await assistant.getByLabel('Type a request').fill('Add the second item');
    await assistant.getByRole('button',{name:'Send request'}).click();
    await expect(page.locator('#assistant-status')).toContainText('Added 1');
    const report = await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa']).analyze();
    expect(report.violations).toEqual([]);
});

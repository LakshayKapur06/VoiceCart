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

test('expanded fixture keeps the eyewear budget across typed, spoken and button replies', async ({page}) => {
    let draft = '';
    await page.route('**/capabilities', async route => {
        const response = await route.fetch();
        await route.fulfill({response, json:{...await response.json(), speech_input:true}});
    });
    await page.route('**/transcribe', route => route.fulfill({
        json:{text:draft, requires_review:true, cart_mutated:false}
    }));
    await page.addInitScript(() => {
        navigator.mediaDevices.getUserMedia = async () => ({getTracks:() => [{stop(){}}]});
        window.AudioContext = class {
            sampleRate = 16000;
            destination = {};
            createMediaStreamSource() { return {connect(){}, disconnect(){}}; }
            createScriptProcessor() {
                return {
                    connect() {
                        queueMicrotask(() => this.onaudioprocess?.({
                            inputBuffer:{getChannelData:() => new Float32Array(4096)}
                        }));
                    },
                    disconnect() {}
                };
            }
            async close() {}
        };
    });
    await page.goto('/');
    const assistant = page.getByRole('dialog', {name:'Ask VoiceCart'});
    const input = assistant.getByLabel('Type a request');
    const send = assistant.getByRole('button', {name:'Send request'});
    async function submitSpoken(text) {
        draft = text;
        await assistant.getByRole('button', {name:'Start voice input', exact:true}).click();
        await assistant.getByRole('button', {name:'End voice input', exact:true}).click();
        await expect(assistant.getByLabel('Correct the words before submitting')).toHaveValue(text);
        await page.keyboard.press('Control+Enter');
    }
    for (const answer of ['typed', 'button', 'voice']) {
        await page.getByRole('button', {name:'Use VoiceCart'}).click();
        const request = 'Goggles for summer under ₹2,500';
        if (answer === 'voice') {
            await submitSpoken(request);
        } else {
            await input.fill(request);
            await send.click();
        }
        const choices = assistant.getByRole('group', {name:'Choose a product type'});
        await expect(choices).toBeVisible();
        await expect(assistant.locator('#assistant-status')).toContainText('Which type of eyewear');
        await expect(page.getByRole('button', {name:'Confirm list'})).toBeHidden();
        if (answer === 'typed') {
            await input.fill('Sunglasses');
            await input.press('Control+Enter');
        } else if (answer === 'button') {
            await choices.getByRole('button', {name:'Sunglasses'}).click();
        } else {
            await submitSpoken('Sunglasses');
        }
        await expect(assistant).toBeHidden();
        await expect(page.locator('#results')).toContainText('Summer sunglasses');
        await expect(page.locator('#results')).not.toContainText('Deluxe summer sunglasses');
        await expect(page.locator('#results')).not.toContainText('Summer swim goggles');
        await expect(page.locator('#cart-count')).toHaveText('0');
    }
});
